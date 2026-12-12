"""Verify Gemini 4 Hydrogen (High) full 614-case answers and updated 14-model rankings. No model calls."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import verify_gpt63_results

ROOT = Path(__file__).resolve().parent
PREVIOUS_SUMMARY = "results/all-models-summary-20261212-max.json"
SUMMARY = "results/all-models-summary-20261212-hydrogen-high.json"
HYDRO_SUMMARY = "results/gemini-4-hydrogen-high-antigravity-20261212.json"
HYDRO_JSONL = "answers/20261212-gemini-4-hydrogen-high-antigravity.jsonl"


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
    verify_gpt63_results.verify(regrade=False)
    catalog = read("data/catalog.json")
    cases = catalog["cases"]
    need(len(cases) == 614, "Expected 614 catalog cases")

    rows = read_jsonl(HYDRO_JSONL)
    need(len(rows) == 614, "Expected 614 Hydrogen High rows")

    if regrade:
        import bench

    passed = 0
    for idx, (row, case) in enumerate(zip(rows, cases), start=1):
        need(row["ordinal"] == idx, f"Ordinal mismatch at {idx}")
        need(row["model"] == "Gemini 4 Hydrogen" and row["effort"] == "high", f"Model/effort mismatch at Q{idx}")
        need(row["caseKey"] == case["key"] and row["caseId"] == case["id"], f"Case mismatch at Q{idx}")
        need(row["promptHash"] == case["promptHash"] and row["rulesHash"] == case["rulesHash"], f"Hash mismatch at Q{idx}")
        need(row["revision"] == catalog["revision"], f"Revision mismatch at Q{idx}")
        need(digest(row["firstAnswer"]) == row["answerHash"], f"Answer hash mismatch at Q{idx}")
        if regrade:
            code = "" if not row["firstAnswer"].strip() else bench.extract_code(row["firstAnswer"])
            checked = bench.run_checks(bench.UPSTREAM / case["caseDir"], code)
            need(checked["passed"] == row["passed"], f"Regrade mismatch at Q{idx}")
        passed += int(bool(row["passed"]))

    hydro_json = read(HYDRO_SUMMARY)
    need(hydro_json["complete"] is True and hydro_json["total"] == 614, "Hydrogen High summary incomplete")
    need(hydro_json["passed"] == passed == 581, "Hydrogen High passed mismatch")
    need(hydro_json["score100"] == round(100 * passed / 614, 2) == 94.63, "Hydrogen High score mismatch")

    prev = read(PREVIOUS_SUMMARY)
    combined = read(SUMMARY)
    need(
        combined["sourceSummaries"]
        == [*prev["sourceSummaries"], {"path": HYDRO_SUMMARY, "sha256": digest((ROOT / HYDRO_SUMMARY).read_bytes())}],
        "Source summaries mismatch",
    )
    need(combined["modelsCount"] == len(combined["models"]) == 14, "Models count mismatch")
    need(combined["combinations"] == prev["combinations"] + 1 == 43, "Combinations count mismatch")
    need(combined["scoredAttempts"] == 43 * 614 == 26402, "Scored attempts mismatch")
    need(combined["models"] == sorted(combined["models"], key=lambda m: (-m["best"]["passed"], m["displayName"])), "Ranking order mismatch")
    top_names = {m["model"] for m in combined["models"][:2]}
    need(top_names == {"gemini-4-hydrogen", "gemini-4-neon"}, "Top models mismatch")
    need(all(m["best"]["passed"] == 581 for m in combined["models"][:2]), "Top score mismatch")

    return {
        "ok": True,
        "models": combined["modelsCount"],
        "combinations": combined["combinations"],
        "scoredAttempts": combined["scoredAttempts"],
        "hydrogenHighPassed": passed,
        "hydrogenHighScore": 94.63,
        "regraded": regrade,
        "modelCalls": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regrade", action="store_true")
    print(json.dumps(verify(parser.parse_args().regrade), ensure_ascii=False, indent=2))
