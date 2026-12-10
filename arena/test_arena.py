from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import bench
from arena.core import Arena, ArenaError, sha
from arena.server import make_server


def fixture():
    manifest = deepcopy(bench.catalog())
    manifest["cases"] = manifest["cases"][:3]
    for i, case in enumerate(manifest["cases"]):
        case["starter"] = i == 0
    return manifest


def fake_grade(item, code):
    return {"passed": code.strip() == "good", "layers": [], "scope": bench.SCOPE}


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="embedeval-arena-test-")
        self.arena = Arena(self.temp.name, fixture(), fake_grade)

    def tearDown(self):
        self.temp.cleanup()

    def run_token(self, **settings):
        run = self.arena.create(**settings)
        self.arena.register(run["token"], "TEST-ONLY", "fixture", "medium")
        return run

    def finish(self, run, answer="good"):
        for i in range(run["total"]):
            case = self.arena.claim(run["token"], "worker", "ctx-" + str(i))
            self.arena.submit(run["token"], case["claimId"], answer)

    def test_raw_first_answer_survives_restart_and_conflicting_race(self):
        run = self.run_token()
        case = self.arena.claim(run["token"], "worker", "ctx")
        gate = threading.Barrier(2)
        def send(answer):
            gate.wait(timeout=5)
            try:
                return self.arena.submit(run["token"], case["claimId"], answer)
            except ArenaError as exc:
                return exc.status
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(send, ["good", "bad"]))
        self.assertEqual(sum(x == 409 for x in results), 1)
        first = self.arena.answer(run["id"], 1)["firstAnswer"]
        reopened = Arena(self.temp.name, fixture(), fake_grade)
        self.assertEqual(reopened.answer(run["id"], 1)["firstAnswer"], first)
        duplicate = reopened.submit(run["token"], case["claimId"], first)
        self.assertTrue(duplicate["duplicate"])
        with self.assertRaises(ArenaError):
            reopened.submit(run["token"], case["claimId"], "replacement")

    def test_invalid_and_empty_answers_are_first_answers_not_unlocked(self):
        for answer in ["", "```c\nint a;\n```\n```c\nint b;\n```"]:
            run = self.run_token(preset="starter")
            case = self.arena.claim(run["token"], "worker", "ctx")
            self.arena.submit(run["token"], case["claimId"], answer)
            record = self.arena.answer(run["id"], 1)
            self.assertEqual(record["firstAnswer"], answer)
            self.assertEqual(record["state"], "invalid_answer")
            self.assertEqual(record["points"], 0)
            with self.assertRaises(ArenaError):
                self.arena.submit(run["token"], case["claimId"], "good")

    def test_parallel_claims_are_unique_and_reconnect_is_idempotent(self):
        run = self.run_token(max_inflight=4)
        def claim(i):
            return self.arena.claim(run["token"], "worker-" + str(i), "ctx-" + str(i))
        with ThreadPoolExecutor(max_workers=3) as pool:
            claims = list(pool.map(claim, range(3)))
        self.assertEqual(len({x["claimId"] for x in claims}), 3)
        self.assertEqual(claim(0), claims[0])
        reopened = Arena(self.temp.name, fixture(), fake_grade)
        self.assertEqual(reopened.claim(run["token"], "worker-0", "ctx-0"), claims[0])
        with self.assertRaises(ArenaError):
            reopened.claim(run["token"], "worker-0", "another-context")

    def test_context_modes_are_explicit_and_ranked_separately(self):
        fresh = self.run_token(preset="starter")
        case = self.arena.claim(fresh["token"], "worker", "ctx")
        self.arena.submit(fresh["token"], case["claimId"], "good")
        with self.assertRaises(ArenaError):
            self.arena.claim(fresh["token"], "worker", "ctx")
        shared = self.run_token(context_policy="shared")
        for i in range(3):
            case = self.arena.claim(shared["token"], "worker", "same-chat")
            self.arena.submit(shared["token"], case["claimId"], "good")
        rows = self.arena.overview()["rankings"]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["rank"] == 1 for row in rows))
        self.assertNotEqual(rows[0]["protocolHash"], rows[1]["protocolHash"])

    def test_grading_error_retains_raw_answer_and_excludes_ranking(self):
        def broken(item, code):
            raise RuntimeError("fixture-checker-unavailable")
        self.arena.grader = broken
        run = self.run_token(preset="starter")
        case = self.arena.claim(run["token"], "worker", "ctx")
        self.arena.submit(run["token"], case["claimId"], "good")
        view = self.arena.get(run["id"])
        self.assertEqual(view["errors"], 1)
        self.assertFalse(view["eligibleForRanking"])
        self.assertEqual(self.arena.overview()["rankings"], [])
        self.assertEqual(self.arena.answer(run["id"], 1)["firstAnswer"], "good")
        first_hash = self.arena.answer(run["id"], 1)["answerHash"]
        self.arena.grader = fake_grade
        retried = self.arena.regrade_errors(run["id"])
        self.assertEqual(retried, {"retriedLocalGrading": 1, "modelCalls": 0, "answersChanged": False})
        self.assertEqual(self.arena.answer(run["id"], 1)["answerHash"], first_hash)
        self.assertEqual(self.arena.get(run["id"])["score"], 100)
        self.assertTrue(self.arena.get(run["id"])["eligibleForRanking"])

    def test_recover_only_saved_answer_never_reissues_started_question(self):
        run = self.run_token()
        first = self.arena.claim(run["token"], "one", "one")
        self.arena.claim(run["token"], "two", "two")
        with self.arena.connect() as db:
            db.execute("UPDATE attempts SET state='submitted',raw_answer=?,answer_hash=? WHERE claim_id=?", ("good", sha("good"), first["claimId"]))
        reopened = Arena(self.temp.name, fixture(), fake_grade)
        self.assertEqual(reopened.answer(run["id"], 1)["state"], "graded")
        self.assertEqual(reopened.answer(run["id"], 2)["state"], "issued")
        self.assertEqual(reopened.get(run["id"])["attempted"], 2)

    def test_pause_keeps_inflight_answer_and_resume_does_not_reset_it(self):
        run = self.run_token()
        case = self.arena.claim(run["token"], "worker", "ctx")
        self.arena.control(run["id"], "pause")
        with self.assertRaises(ArenaError):
            self.arena.claim(run["token"], "other", "other")
        self.arena.submit(run["token"], case["claimId"], "good")
        self.arena.control(run["id"], "resume")
        other = self.arena.claim(run["token"], "worker", "next")
        self.assertEqual(other["ordinal"], 2)

    def test_agent_no_feedback_until_complete_and_no_judging_files(self):
        run = self.run_token()
        case = self.arena.claim(run["token"], "worker", "ctx")
        self.assertFalse({"caseDir", "rulesHash", "referenceHash", "buggyHash", "reference"} & set(case))
        ack = self.arena.submit(run["token"], case["claimId"], "bad")
        self.assertFalse({"points", "score", "passed", "checks", "layers"} & set(ack))
        info = self.arena.agent_info(run["token"])
        self.assertNotIn("score", info)
        self.assertNotIn("failed", info)
        public = json.dumps(self.arena.overview())
        self.assertNotIn(run["token"], public)
        self.assertNotIn(self.arena.owner_key, public)

    def test_failure_locks_attempt_and_model_identity_is_immutable(self):
        run = self.run_token(preset="starter")
        with self.assertRaises(ArenaError):
            self.arena.register(run["token"], "another-model")
        case = self.arena.claim(run["token"], "worker", "ctx")
        self.arena.fail(run["token"], case["claimId"], "original context lost")
        with self.assertRaises(ArenaError):
            self.arena.submit(run["token"], case["claimId"], "good")
        result = self.arena.get(run["id"])
        self.assertFalse(result["complete"])
        self.assertEqual((result["errors"], result["generationErrors"]), (1, 1))
        self.assertEqual(self.arena.overview()["rankings"], [])

    def test_full_and_starter_partial_results_never_mix_in_rankings(self):
        partial = self.run_token()
        case = self.arena.claim(partial["token"], "worker", "ctx")
        self.arena.submit(partial["token"], case["claimId"], "good")
        full = self.run_token()
        self.finish(full)
        starter = self.run_token(preset="starter")
        self.finish(starter)
        rows = self.arena.overview()["rankings"]
        self.assertEqual({x["id"] for x in rows}, {full["id"], starter["id"]})
        self.assertNotEqual(rows[0]["protocolHash"], rows[1]["protocolHash"])
        report = self.arena.export(full["id"])
        self.assertNotIn("token", report)
        self.assertEqual(len(report["answers"]), 3)


class FrozenGraderTests(unittest.TestCase):
    def test_real_frozen_reference_passes_and_seeded_defect_fails(self):
        with tempfile.TemporaryDirectory(prefix="embedeval-arena-grader-") as folder:
            arena = Arena(folder, fixture())
            case = arena.manifest["cases"][0]
            directory = bench.UPSTREAM / case["caseDir"]
            reference = (directory / "reference/main.c").read_text(encoding="utf-8")
            negatives = bench.module_at(directory / "checks/negatives.py")
            defect = next(x for x in negatives.NEGATIVES if x["name"] == case["mutation"])["mutation"](reference)
            self.assertTrue(arena._grade(case, reference)["passed"])
            self.assertFalse(arena._grade(case, defect)["passed"])


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="embedeval-arena-http-")
        self.arena = Arena(self.temp.name, fixture(), fake_grade)
        self.httpd = make_server(self.temp.name, port=0, arena=self.arena)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = self.httpd.base_url

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(5)
        self.temp.cleanup()

    def request(self, path, data=None, owner=False, token=None, origin=None):
        headers = {"Content-Type": "application/json"}
        if owner:
            headers["X-Owner-Token"] = self.arena.owner_key
        if token:
            headers["Authorization"] = "Bearer " + token
        if origin:
            headers["Origin"] = origin
        req = Request(self.base + path, None if data is None else json.dumps(data).encode(), headers)
        try:
            response = urlopen(req, timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            raw = response.read()
            try:
                if response.headers.get("Content-Type", "").startswith("application/zip"):
                    return response.status, raw, response.headers
                value = json.loads(raw)
            except ValueError:
                value = raw.decode("utf-8")
            return response.status, value, response.headers

    def test_invitation_to_scoring_and_owner_separation(self):
        self.assertEqual(self.request("/api/owner/runs", {}, owner=False)[0], 403)
        status, created, _ = self.request("/api/owner/runs", {"preset": "starter"}, owner=True)
        self.assertEqual(status, 201)
        token = created["inviteUrl"].rsplit("/", 1)[-1]
        status, doc, _ = self.request("/agent/" + token)
        self.assertEqual(status, 200)
        self.assertIn("每题", doc)
        self.assertEqual(self.request("/api/agent/register", {"model": "FIXTURE"}, token=token)[0], 200)
        _, case, _ = self.request("/api/agent/claim", {"workerId": "w", "contextId": "c"}, token=token)
        _, ack, _ = self.request("/api/agent/submit", {"claimId": case["claimId"], "answer": "good"}, token=token)
        self.assertTrue(ack["firstAnswerLocked"])
        self.assertNotIn("score", ack)
        status, _, _ = self.request("/api/owner/runs/" + created["id"], token=token)
        self.assertEqual(status, 403)
        self.assertEqual(self.request("/api/agent/info", token=token)[1]["score"], 100)
        report = self.request("/api/owner/runs/" + created["id"] + "/report", owner=True)[1]
        self.assertNotIn(token, json.dumps(report))
        participant = self.request("/api/owner/runs/" + created["id"] + "/participant.zip", owner=True)[1]
        with zipfile.ZipFile(io.BytesIO(participant)) as package:
            self.assertEqual(set(package.namelist()), {"START_HERE.md", "invitation.txt", "agent_client.py"})
            self.assertIn(token, package.read("invitation.txt").decode())
            self.assertNotIn(self.arena.owner_key, package.read("START_HERE.md").decode())
        self.assertEqual(self.request("/api/owner/runs/" + created["id"] + "/participant.zip", token=token)[0], 403)

    def test_browser_origin_and_file_exposure(self):
        self.assertEqual(self.request("/api/owner/runs", {}, owner=True, origin="https://other.invalid")[0], 403)
        for path in ("/../bench.py", "/.upstream/embedeval/cases", "/arena/var/owner.key", "/data/catalog.json"):
            self.assertEqual(self.request(path)[0], 404)
        status, _, headers = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])

    def test_mcp_legacy_handshake_and_scoped_tool_call(self):
        run = self.arena.create(preset="starter")
        invitation = self.base + "/agent/" + run["token"]
        messages = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "exam_info", "arguments": {}}},
        ]
        process = subprocess.run([sys.executable, "-m", "arena", "mcp", "--invite", invitation],
                                 input="\n".join(json.dumps(m) for m in messages) + "\n", text=True,
                                 encoding="utf-8", capture_output=True, timeout=10,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(process.returncode, 0, process.stderr)
        responses = [json.loads(x) for x in process.stdout.splitlines()]
        self.assertEqual(len(responses), 3)
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(len(responses[1]["result"]["tools"]), 5)
        self.assertFalse(responses[2]["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
