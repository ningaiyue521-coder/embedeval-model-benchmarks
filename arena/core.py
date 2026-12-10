from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import threading
import time
import uuid

import bench

VERSION = "0.1.0"
TERMINAL = ("graded", "invalid_answer", "generation_error", "grading_error")
CONTEXTS = {"fresh": "每题独立上下文（助手声明）", "shared": "同一上下文连续答题"}
CANDIDATE_INSTRUCTIONS = (
    "You are solving one frozen, single-attempt embedded-code repair question. "
    "Return only the complete corrected source file as your first final answer. "
    "Do not use tools, files, external resources, previous answers, or grading feedback. "
    "Do not ask for clarification, retry, or revise your answer."
)


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def sha(value):
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


class ArenaError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def field(value, name, maximum=160, optional=False):
    if not isinstance(value, str) or (not value.strip() and not optional):
        raise ArenaError(f"{name}不能为空")
    value = value.strip()
    if len(value) > maximum:
        raise ArenaError(f"{name}超过长度限制")
    return value


class Arena:
    def __init__(self, directory, manifest=None, grader=None):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / "arena.sqlite3"
        self.manifest = manifest or bench.catalog()
        self.cases = {c["key"]: c for c in self.manifest["cases"]}
        self.catalog_hash = sha(json.dumps(self.manifest, sort_keys=True, ensure_ascii=False))
        self.grader = grader or self._grade
        self.grade_lock = threading.Lock()
        self.owner_key = self._owner_key()
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, token_hash TEXT NOT NULL UNIQUE,
                    invite_token TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL,
                    started TEXT, finished TEXT, preset TEXT NOT NULL, context_policy TEXT NOT NULL,
                    status TEXT NOT NULL, model TEXT NOT NULL DEFAULT '', provider TEXT NOT NULL DEFAULT '',
                    effort TEXT NOT NULL DEFAULT '', revision TEXT NOT NULL, catalog_hash TEXT NOT NULL,
                    protocol_hash TEXT NOT NULL, case_keys TEXT NOT NULL, max_inflight INTEGER NOT NULL,
                    note TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS attempts (
                    run_id TEXT NOT NULL REFERENCES runs(id), case_key TEXT NOT NULL,
                    ordinal INTEGER NOT NULL, claim_id TEXT NOT NULL UNIQUE,
                    worker_id TEXT NOT NULL, context_id TEXT NOT NULL, issued TEXT NOT NULL,
                    state TEXT NOT NULL, raw_answer TEXT, answer_hash TEXT, submitted TEXT,
                    finished TEXT, points INTEGER, outcome TEXT, usage TEXT, generation_seconds REAL,
                    PRIMARY KEY(run_id, case_key)
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL,
                    created TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS attempts_run ON attempts(run_id, ordinal);
                CREATE INDEX IF NOT EXISTS events_run ON events(run_id, id);
            """)
        self.recover_saved_answers()

    def _owner_key(self):
        path = self.directory / "owner.key"
        if path.exists():
            return path.read_text(encoding="utf-8").strip()
        key = secrets.token_urlsafe(32)
        try:
            with path.open("x", encoding="utf-8") as f:
                f.write(key)
            try:
                path.chmod(0o600)
            except OSError:
                pass
        except FileExistsError:
            return path.read_text(encoding="utf-8").strip()
        return key

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def _event(self, db, run_id, kind, **payload):
        db.execute("INSERT INTO events(run_id,created,kind,payload) VALUES(?,?,?,?)",
                   (run_id, utcnow(), kind, json.dumps(payload, ensure_ascii=False)))

    def _run(self, db, run_id=None, token=None):
        if token is not None:
            row = db.execute("SELECT * FROM runs WHERE token_hash=?", (sha(token),)).fetchone()
            if not row:
                raise ArenaError("评测入口无效", 401)
        else:
            row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            if not row:
                raise ArenaError("评测不存在", 404)
        if row["catalog_hash"] != self.catalog_hash:
            raise ArenaError("题库与本轮快照不一致，已停止接收答卷", 409)
        return row

    def create(self, title="", preset="full", context_policy="fresh", max_inflight=4):
        if preset not in ("full", "starter") or context_policy not in CONTEXTS:
            raise ArenaError("题目范围或上下文模式不合法")
        if isinstance(max_inflight, bool) or not isinstance(max_inflight, int) or not 1 <= max_inflight <= 32:
            raise ArenaError("同时进行的题数必须为1～32")
        title = field(title, "名称", optional=True) or "新的嵌入式评测"
        selected = [c for c in self.manifest["cases"] if preset == "full" or c.get("starter")]
        keys = [c["key"] for c in selected]
        if not keys:
            raise ArenaError("没有可用题目")
        run_id = uuid.uuid4().hex[:16]
        token = secrets.token_urlsafe(32)
        created = utcnow()
        protocol = sha(json.dumps({"revision": self.manifest["revision"], "catalog": self.catalog_hash,
                                 "keys": keys, "context": context_policy, "instructions": CANDIDATE_INSTRUCTIONS,
                                 "attempts": 1, "scoring": "frozen-L0-L3", "agent_protocol": "self-service-v1",
                                 "infrastructure_errors": "unranked-not-model-failures"}, sort_keys=True))
        with self.connect() as db:
            db.execute("""INSERT INTO runs(id,title,token_hash,invite_token,created,updated,preset,
                       context_policy,status,revision,catalog_hash,protocol_hash,case_keys,max_inflight)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                       (run_id, title, sha(token), token, created, created, preset, context_policy, "waiting",
                        self.manifest["revision"], self.catalog_hash, protocol, json.dumps(keys), max_inflight))
            self._event(db, run_id, "created", total=len(keys))
        return {"id": run_id, "token": token, "total": len(keys), "protocolHash": protocol}

    def register(self, token, model, provider="", effort=""):
        model = field(model, "模型名称")
        provider = field(provider, "模型提供方", optional=True)
        effort = field(effort, "思考档位", maximum=40, optional=True)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            run = self._run(db, token=token)
            if run["model"]:
                if (run["model"], run["provider"], run["effort"]) != (model, provider, effort):
                    raise ArenaError("本轮模型与档位已锁定；重新连接请使用相同身份", 409)
            else:
                if run["status"] not in ("waiting", "paused"):
                    raise ArenaError("本轮不接受注册", 409)
                status = "paused" if run["status"] == "paused" else "running"
                db.execute("UPDATE runs SET model=?,provider=?,effort=?,started=?,updated=?,status=? WHERE id=?",
                           (model, provider, effort, utcnow(), utcnow(), status, run["id"]))
                self._event(db, run["id"], "registered", model=model, effort=effort)
        return self.agent_info(token)

    def agent_info(self, token):
        with self.connect() as db:
            run = self._run(db, token=token)
            view = self._view(db, run)
            active = db.execute("SELECT claim_id,worker_id,context_id,ordinal,state FROM attempts WHERE run_id=? AND state IN ('issued','submitted') ORDER BY ordinal", (run["id"],)).fetchall()
        allowed = ("id", "title", "model", "provider", "effort", "status", "total", "attempted", "settled",
                   "remaining", "inflight", "progress", "contextPolicy", "protocolHash", "revision", "complete")
        value = {k: view[k] for k in allowed}
        value["activeClaims"] = [dict(x) for x in active]
        value["instructions"] = CANDIDATE_INSTRUCTIONS
        value["identityVerification"] = "self-reported"
        value["contextVerification"] = "agent-declared; not independently verified"
        value["roundFinished"] = view["settled"] == view["total"] or view["status"] == "stopped"
        if value["roundFinished"] and view["errors"]:
            value["completionMessage"] = "答卷流程已经结束，但存在基础设施异常；保留记录，不产生正式排名。"
        if view["complete"]:
            value.update(score=view["score"], passed=view["passed"], failed=view["failed"], errors=view["errors"])
        return value

    def claim(self, token, worker_id, context_id):
        worker_id = field(worker_id, "执行器标识", maximum=120)
        context_id = field(context_id, "本题独立会话标识", maximum=180)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            run = self._run(db, token=token)
            if not run["model"]:
                raise ArenaError("先登记模型名称与思考档位", 409)
            if run["status"] != "running":
                raise ArenaError("评测当前未运行；请查看进度或联系管理者", 409)
            old = db.execute("SELECT * FROM attempts WHERE run_id=? AND worker_id=? AND state='issued'", (run["id"], worker_id)).fetchone()
            if old:
                if old["context_id"] != context_id:
                    raise ArenaError("执行器已有未交卷题目，不得换会话重答；恢复原会话或记录中断", 409)
                return self._claim_payload(run, old)
            if run["context_policy"] == "fresh" and db.execute("SELECT 1 FROM attempts WHERE run_id=? AND context_id=?", (run["id"], context_id)).fetchone():
                raise ArenaError("每次领题必须使用新的题目会话标识", 409)
            inflight = db.execute("SELECT COUNT(*) FROM attempts WHERE run_id=? AND state IN ('issued','submitted')", (run["id"],)).fetchone()[0]
            if inflight >= run["max_inflight"]:
                raise ArenaError("已达到本轮同时进行题数，请先交卷", 409)
            keys = json.loads(run["case_keys"])
            issued = {r[0] for r in db.execute("SELECT case_key FROM attempts WHERE run_id=?", (run["id"],))}
            key = next((k for k in keys if k not in issued), None)
            if key is None:
                return {"done": True, "message": "全部题目已经领取；尚未交卷的题目仍保持锁定"}
            ordinal = keys.index(key) + 1
            claim_id = secrets.token_urlsafe(24)
            db.execute("INSERT INTO attempts(run_id,case_key,ordinal,claim_id,worker_id,context_id,issued,state) VALUES(?,?,?,?,?,?,?,'issued')",
                       (run["id"], key, ordinal, claim_id, worker_id, context_id, utcnow()))
            db.execute("UPDATE runs SET updated=? WHERE id=?", (utcnow(), run["id"]))
            self._event(db, run["id"], "claimed", ordinal=ordinal)
            row = db.execute("SELECT * FROM attempts WHERE claim_id=?", (claim_id,)).fetchone()
            return self._claim_payload(run, row)

    def _claim_payload(self, run, row):
        item = self.cases[row["case_key"]]
        return {"claimId": row["claim_id"], "ordinal": row["ordinal"], "total": len(json.loads(run["case_keys"])),
                "caseKey": item["key"], "title": item.get("displayTitle") or item["title"],
                "sdk": item["sdk"], "category": item["category"], "difficulty": item["difficulty"],
                "prompt": item["prompt"], "promptHash": item["promptHash"],
                "candidateInstructions": CANDIDATE_INSTRUCTIONS, "contextPolicy": run["context_policy"]}

    def submit(self, token, claim_id, answer, usage=None, seconds=None):
        if not isinstance(answer, str) or len(answer.encode("utf-8")) > 1_000_000:
            raise ArenaError("首次答案必须是最多1 MB的文字")
        claim_id = field(claim_id, "领取编号")
        usage = self._usage(usage)
        if seconds is not None and (isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not 0 <= seconds <= 86400):
            raise ArenaError("耗时不合法")
        answer_hash = sha(answer)
        created = False
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            run = self._run(db, token=token)
            row = db.execute("SELECT * FROM attempts WHERE run_id=? AND claim_id=?", (run["id"], claim_id)).fetchone()
            if not row:
                raise ArenaError("领取编号不属于本轮", 404)
            if row["raw_answer"] is not None:
                if row["answer_hash"] != answer_hash:
                    raise ArenaError("首次答案已经锁定，不能提交修改稿", 409)
            elif row["state"] != "issued":
                raise ArenaError("本题已记录中断，不能再重答", 409)
            else:
                db.execute("UPDATE attempts SET raw_answer=?,answer_hash=?,submitted=?,state='submitted',usage=?,generation_seconds=? WHERE claim_id=?",
                           (answer, answer_hash, utcnow(), json.dumps(usage), seconds, claim_id))
                self._event(db, run["id"], "answer_saved", ordinal=row["ordinal"])
                created = True
        # The original raw answer is durable before extraction or scoring, even for malformed answers.
        self._finish_grade(claim_id)
        return {"accepted": True, "firstAnswerLocked": True, "duplicate": not created,
                "claimId": claim_id, "answerHash": answer_hash,
                "message": "首次答卷已保存。评分细节不会反馈给答题助手。"}

    def _usage(self, usage):
        if usage is None:
            return {}
        if not isinstance(usage, dict):
            raise ArenaError("用量必须是对象")
        safe = {}
        for key in ("inputTokens", "cachedInputTokens", "outputTokens", "thinkingTokens"):
            if key in usage:
                value = usage[key]
                if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 10**10:
                    raise ArenaError("token用量不合法")
                safe[key] = value
        return safe

    def _grade(self, item, code):
        directory = (bench.UPSTREAM / item["caseDir"]).resolve()
        if not directory.is_relative_to((bench.UPSTREAM / "cases").resolve()):
            raise RuntimeError("Invalid checker directory")
        if bench.rule_hash(directory) != item["rulesHash"]:
            raise RuntimeError("冻结判题器发生变化")
        return bench.run_checks(directory, code)

    def _finish_grade(self, claim_id):
        with self.grade_lock:
            with self.connect() as db:
                row = db.execute("SELECT * FROM attempts WHERE claim_id=?", (claim_id,)).fetchone()
                if not row or row["state"] != "submitted":
                    return
            try:
                code = bench.extract_code(row["raw_answer"])
            except ValueError as exc:
                outcome = {"passed": False, "error": str(exc), "kind": "answer_format"}
                state, points = "invalid_answer", 0
            else:
                try:
                    outcome = self.grader(self.cases[row["case_key"]], code)
                    if not isinstance(outcome.get("passed"), bool):
                        raise RuntimeError("判题器没有返回明确结果")
                    state, points = "graded", 10 if outcome["passed"] else 0
                except Exception as exc:
                    outcome = {"passed": None, "error": str(exc), "kind": "grader"}
                    state, points = "grading_error", None
            with self.connect() as db:
                changed = db.execute("UPDATE attempts SET state=?,points=?,outcome=?,finished=? WHERE claim_id=? AND state='submitted'",
                                     (state, points, json.dumps(outcome, ensure_ascii=False), utcnow(), claim_id)).rowcount
                if not changed:
                    return
                self._event(db, row["run_id"], state, ordinal=row["ordinal"])
                self._settle(db, row["run_id"])

    def recover_saved_answers(self):
        # Only repeat local grading of already saved answers; never release an issued question.
        with self.connect() as db:
            pending = [r[0] for r in db.execute("SELECT claim_id FROM attempts WHERE state='submitted'")]
        for claim_id in pending:
            self._finish_grade(claim_id)

    def fail(self, token, claim_id, reason):
        reason = field(reason, "中断原因", maximum=1000)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            run = self._run(db, token=token)
            row = db.execute("SELECT * FROM attempts WHERE run_id=? AND claim_id=?", (run["id"], claim_id)).fetchone()
            if not row:
                raise ArenaError("领取编号不存在", 404)
            if row["state"] == "generation_error":
                return {"recorded": True, "firstAttemptLocked": True}
            if row["state"] != "issued":
                raise ArenaError("本题已交卷，不能改成中断", 409)
            db.execute("UPDATE attempts SET state='generation_error',points=NULL,finished=?,outcome=? WHERE claim_id=?",
                       (utcnow(), json.dumps({"passed": None, "error": reason, "kind": "generation"}, ensure_ascii=False), claim_id))
            self._event(db, run["id"], "generation_error", ordinal=row["ordinal"])
            self._settle(db, run["id"])
        return {"recorded": True, "firstAttemptLocked": True}

    def _settle(self, db, run_id):
        run = self._run(db, run_id=run_id)
        total = len(json.loads(run["case_keys"]))
        settled = db.execute("SELECT COUNT(*) FROM attempts WHERE run_id=? AND state IN (?,?,?,?)", (run_id, *TERMINAL)).fetchone()[0]
        if settled == total and run["status"] != "stopped":
            db.execute("UPDATE runs SET status='completed',finished=?,updated=? WHERE id=?", (utcnow(), utcnow(), run_id))
            self._event(db, run_id, "completed", total=total)
        else:
            db.execute("UPDATE runs SET updated=? WHERE id=?", (utcnow(), run_id))

    def control(self, run_id, action):
        if action not in ("pause", "resume", "stop"):
            raise ArenaError("未知操作")
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            run = self._run(db, run_id=run_id)
            if run["status"] in ("completed", "stopped"):
                raise ArenaError("本轮已经结束", 409)
            status = {"pause": "paused", "resume": "running" if run["model"] else "waiting", "stop": "stopped"}[action]
            db.execute("UPDATE runs SET status=?,updated=? WHERE id=?", (status, utcnow(), run_id))
            self._event(db, run_id, action)
        return self.get(run_id, owner=True)

    def regrade_errors(self, run_id):
        """Owner-only local recovery of the identical saved answer, never generation."""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            self._run(db, run_id=run_id)
            claims = [r[0] for r in db.execute("SELECT claim_id FROM attempts WHERE run_id=? AND state='grading_error' AND raw_answer IS NOT NULL", (run_id,))]
            db.execute("UPDATE attempts SET state='submitted' WHERE run_id=? AND state='grading_error' AND raw_answer IS NOT NULL", (run_id,))
            if claims:
                self._event(db, run_id, "grading_retry", count=len(claims))
        for claim_id in claims:
            self._finish_grade(claim_id)
        return {"retriedLocalGrading": len(claims), "modelCalls": 0, "answersChanged": False}

    def _view(self, db, run):
        attempts = db.execute("SELECT state,points,usage FROM attempts WHERE run_id=? ORDER BY ordinal", (run["id"],)).fetchall()
        counts = {}
        for row in attempts:
            counts[row["state"]] = counts.get(row["state"], 0) + 1
        total = len(json.loads(run["case_keys"]))
        settled = sum(counts.get(s, 0) for s in TERMINAL)
        passed = sum(row["state"] == "graded" and row["points"] == 10 for row in attempts)
        failed = sum(row["state"] in ("graded", "invalid_answer") and row["points"] == 0 for row in attempts)
        errors = counts.get("grading_error", 0) + counts.get("generation_error", 0)
        complete = settled == total and errors == 0 and run["status"] != "stopped"
        elapsed = 0
        if run["started"]:
            end = datetime.fromisoformat(run["finished"]) if run["finished"] else datetime.now(timezone.utc)
            elapsed = max(0, (end - datetime.fromisoformat(run["started"])).total_seconds())
        usage = {}
        for row in attempts:
            for key, value in json.loads(row["usage"] or "{}").items():
                usage[key] = usage.get(key, 0) + value
        return {"id": run["id"], "title": run["title"], "model": run["model"], "provider": run["provider"],
                "effort": run["effort"], "status": run["status"], "created": run["created"],
                "started": run["started"], "updated": run["updated"], "finished": run["finished"],
                "preset": run["preset"], "contextPolicy": run["context_policy"], "contextLabel": CONTEXTS[run["context_policy"]],
                "total": total, "attempted": len(attempts), "settled": settled, "remaining": total - len(attempts),
                "inflight": counts.get("issued", 0) + counts.get("submitted", 0), "passed": passed,
                "failed": failed, "errors": errors, "gradingErrors": counts.get("grading_error", 0),
                "generationErrors": counts.get("generation_error", 0), "score": round(passed * 100 / total, 2),
                "progress": round(settled * 100 / total, 2), "complete": complete,
                "eligibleForRanking": complete, "revision": run["revision"], "protocolHash": run["protocol_hash"],
                "elapsedSeconds": round(elapsed, 1), "usage": usage, "scope": bench.SCOPE,
                "identityVerification": "self-reported", "usageVerification": "self-reported"}

    def get(self, run_id, owner=False):
        with self.connect() as db:
            run = self._run(db, run_id=run_id)
            result = self._view(db, run)
            if owner:
                result["token"] = run["invite_token"]
                result["cases"] = [self._case_view(r) for r in db.execute("SELECT * FROM attempts WHERE run_id=? ORDER BY ordinal", (run_id,))]
                result["events"] = [dict(r) for r in db.execute("SELECT id,created,kind,payload FROM events WHERE run_id=? ORDER BY id DESC LIMIT 35", (run_id,))]
            return result

    def _case_view(self, row):
        item = self.cases[row["case_key"]]
        outcome = json.loads(row["outcome"]) if row["outcome"] else {}
        return {"ordinal": row["ordinal"], "caseKey": row["case_key"], "title": item.get("displayTitle") or item["title"],
                "sdk": item["sdk"], "category": item["category"], "difficulty": item["difficulty"],
                "state": row["state"], "points": row["points"], "issued": row["issued"],
                "submitted": row["submitted"], "finished": row["finished"], "answerHash": row["answer_hash"],
                "error": outcome.get("error")}

    def answer(self, run_id, ordinal):
        with self.connect() as db:
            self._run(db, run_id=run_id)
            row = db.execute("SELECT * FROM attempts WHERE run_id=? AND ordinal=?", (run_id, ordinal)).fetchone()
            if not row:
                raise ArenaError("答卷不存在", 404)
            return {**self._case_view(row), "firstAnswer": row["raw_answer"],
                    "checks": json.loads(row["outcome"]) if row["outcome"] else None}

    def export(self, run_id):
        value = self.get(run_id, owner=True)
        value.pop("token", None)
        with self.connect() as db:
            all_events = [dict(r) for r in db.execute("SELECT id,created,kind,payload FROM events WHERE run_id=? ORDER BY id", (run_id,))]
        value["events"] = [{**e, "payload": json.loads(e["payload"])} for e in all_events]
        value["answers"] = [self.answer(run_id, row["ordinal"]) for row in value.pop("cases")]
        return value

    def overview(self, owner=False):
        with self.connect() as db:
            runs = [self._view(db, r) for r in db.execute("SELECT * FROM runs ORDER BY created DESC")]
        groups = {}
        for run in runs:
            if run["eligibleForRanking"]:
                groups.setdefault(run["protocolHash"], []).append(run)
        rankings = []
        for protocol, rows in groups.items():
            ordered = sorted(rows, key=lambda x: (-x["score"], x["finished"] or ""))
            prior = None
            for i, row in enumerate(ordered, 1):
                rank = prior[1] if prior and prior[0] == row["score"] else i
                rankings.append({**row, "rank": rank})
                prior = (row["score"], rank)
        return {"version": VERSION, "catalogCount": len(self.cases),
                "baseCaseCount": len({c["caseDir"] for c in self.cases.values()}),
                "sdks": sorted({c["sdk"] for c in self.cases.values()}), "revision": self.manifest["revision"],
                "scope": bench.SCOPE, "runs": runs, "rankings": rankings,
                "identityNotice": "模型与会话隔离由参测助手声明；不作为官方模型身份认证。",
                "presets": {"full": len(self.cases), "starter": sum(bool(c.get("starter")) for c in self.cases.values())}}
