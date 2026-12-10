"""Verify Gemini 4 Hydrogen continuation answers and updated 12-model rankings. No model calls."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import verify_gpt62_results

ROOT = Path(__file__).resolve().parent
PREVIOUS_SUMMARY = "results/all-models-summary-20261118.json"
SUMMARY = "results/all-models-summary-20261210.json"
CONT_SUMMARY = "results/gemini-4-hydrogen-antigravity-continuation-20261207.json"
PARTIAL_JSONL = "answers/20261203-gemini-4-hydrogen-xhigh-cursor-partial.jsonl"
CONT_JSONL = "answers/20261207-gemini-4-hydrogen-high-antigravity-329-614.jsonl"
MERGED_JSONL = "answers/20261207-gemini-4-hydrogen-merged-614.jsonl"


def read(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def read_jsonl(rel: str):
    return [
        json.loads(line)
        for line in (ROOT / rel).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def digest(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def need(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def verify(regrade: bool = False) -> dict:
    verify_gpt62_results.verify(regrade=False)
    catalog = read("data/catalog.json")
    cases = catalog["cases"]
    need(len(cases) == 614, "Expected 614 catalog cases")

    partial = read_jsonl(PARTIAL_JSONL)
    cont = read_jsonl(CONT_JSONL)
    merged = read_jsonl(MERGED_JSONL)
    need(len(partial) == 328 and len(cont) == 286 and len(merged) == 614, "Row count mismatch")
    need(merged == partial + cont, "Merged JSONL does not equal partial + continuation")

    if regrade:
        import bench

    passed = 0
    for idx, (row, case) in enumerate(zip(merged, cases), start=1):
        need(row["ordinal"] == idx, f"Ordinal mismatch at {idx}")
        need(row["caseKey"] == case["key"] and row["caseId"] == case["id"], f"Case mismatch at {idx}")
        need(row["promptHash"] == case["promptHash"] and row["rulesHash"] == case["rulesHash"], f"Hash mismatch at {idx}")
        need(row["revision"] == catalog["revision"], f"Revision mismatch at {idx}")
        need(digest(row["firstAnswer"]) == row["answerHash"], f"Answer hash mismatch at Q{idx}")
        if regrade:
            code = "" if not row["firstAnswer"].strip() else bench.extract_code(row["firstAnswer"])
            checked = bench.run_checks(bench.UPSTREAM / case["caseDir"], code)
            need(checked["passed"] == row["passed"], f"Regrade mismatch at Q{idx}")
        passed += int(bool(row["passed"]))

    cont_json = read(CONT_SUMMARY)
    need(cont_json["previousPartial"]["passed"] == sum(1 for r in partial if r["passed"]) == 307, "Partial passed mismatch")
    need(cont_json["continuation"]["passed"] == sum(1 for r in cont if r["passed"]) == 271, "Continuation passed mismatch")
    need(cont_json["merged"]["passed"] == passed == 578, "Merged passed mismatch")
    need(cont_json["merged"]["score100"] == round(100 * passed / 614, 2) == 94.14, "Merged score mismatch")

    prev = read(PREVIOUS_SUMMARY)
    combined = read(SUMMARY)
    need(
        combined["sourceSummaries"]
        == [*prev["sourceSummaries"], {"path": CONT_SUMMARY, "sha256": digest((ROOT / CONT_SUMMARY).read_bytes())}],
        "Source summaries mismatch",
    )
    need(combined["modelsCount"] == len(combined["models"]) == 12, "Models count mismatch")
    need(combined["combinations"] == prev["combinations"] + 1 == 40, "Combinations count mismatch")
    need(combined["scoredAttempts"] == 40 * 614 == 24560, "Scored attempts mismatch")
    need(combined["models"] == sorted(combined["models"], key=lambda m: -m["best"]["passed"]), "Ranking order mismatch")
    need(combined["models"][0]["model"] == "gemini-4-hydrogen" and combined["models"][0]["best"]["passed"] == 578, "Top model mismatch")

    return {
        "ok": True,
        "models": combined["modelsCount"],
        "combinations": combined["combinations"],
        "scoredAttempts": combined["scoredAttempts"],
        "hydrogenPassed": passed,
        "hydrogenScore": 94.14,
        "regraded": regrade,
        "modelCalls": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regrade", action="store_true")
    print(json.dumps(verify(parser.parse_args().regrade), ensure_ascii=False, indent=2))
