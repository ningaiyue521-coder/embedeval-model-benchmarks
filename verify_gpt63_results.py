"""Verify GPT-6.3 Astra Max first answers and the 14-model rankings. No model calls."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import verify_neon_results
from verify_gpt62_results import FIELDS

ROOT = Path(__file__).resolve().parent
ANSWERS = 'answers/20261212-gpt-6.3-astra-max.jsonl'
RESULT = 'results/gpt-6.3-astra-max-20261212.json'
PREVIOUS = 'results/all-models-summary-20261210-neon.json'
COMBINED = 'results/all-models-summary-20261212-max.json'


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def digest(data):
    return hashlib.sha256(data.encode('utf-8') if isinstance(data, str) else data).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


def verify(regrade=False):
    verify_neon_results.verify(regrade=False)
    catalog, summary = read('data/catalog.json'), read(RESULT)
    cases = catalog['cases']
    archive = (ROOT / ANSWERS).read_bytes()
    rows = [json.loads(line) for line in archive.decode('utf-8').splitlines() if line.strip()]
    need(len(rows) == len(cases) == summary['total'] == 614, 'Full 614-case archive required')
    need(summary['answerFile'] == ANSWERS and summary['answerFileSha256'] == digest(archive), 'Archive file hash')
    need(summary['sourceRevision'] == catalog['revision'], 'Frozen revision')
    need(summary['catalogSha256'] == digest((ROOT / 'data/catalog.json').read_bytes()), 'Catalog file hash')
    need(summary['complete'] and summary['generationErrors'] == summary['formatErrorsCountedZero'] == 0, 'Complete valid answers')
    need(summary['verifiedFirstAnswers'] == summary['uniqueSessions'] == 614
         and summary['regradedWithFrozenL0L3'] and summary['modelCallsDuringAudit'] == summary['toolsUsed'] == 0,
         'Local audit counters')
    protocol = summary['protocol']
    need(digest(protocol['candidateInstructions']) == protocol['candidateInstructionsSha256'], 'Instruction hash')
    need(protocol['firstFinalAnswersPerQuestion'] == 1 and protocol['freshSessionPerQuestion']
         and protocol['gradingLayers'] == [0, 3]
         and all(protocol[key] is False for key in
                 ('toolsAllowed', 'feedbackToCandidate', 'compiled', 'simulated', 'hardwareVerified')), 'Protocol')
    if regrade:
        import bench

    tokens, sdk_total, sdk_passed, failed_checks = Counter(), Counter(), Counter(), Counter()
    for ordinal, (row, case) in enumerate(zip(rows, cases, strict=True), 1):
        label = f'Q{ordinal}'
        need(set(row) == FIELDS, f'Export whitelist {label}')
        need((row['ordinal'], row['caseKey'], row['caseId']) == (ordinal, case['key'], case['id']), f'Case order {label}')
        need(row['model'] == summary['model'] == 'gpt-6.3-astra' and row['effort'] == summary['effort'] == 'max', f'Model and effort {label}')
        need(row['round'] == row['sourceRun'] == summary['round'] and row['attempt'] == 1, f'First-attempt provenance {label}')
        need((row['promptHash'], row['rulesHash'], row['revision']) == (case['promptHash'], case['rulesHash'], catalog['revision']), f'Frozen hashes {label}')
        need(row['firstAnswer'].strip() and digest(row['firstAnswer']) == row['answerHash'], f'Answer hash {label}')
        need(row['status'] == 'graded' and type(row['passed']) is bool and type(row['transportWarning']) is bool
             and type(row['intermediateMessages']) is int and row['intermediateMessages'] >= 0, f'Grade fields {label}')
        checks = row['checks']
        layers = {check['layer'] for check in checks}
        need(checks and layers in ({0}, {0, 3}) and all(type(check['passed']) is bool for check in checks)
             and row['passed'] == (layers == {0, 3} and all(check['passed'] for check in checks)), f'Rule outcomes {label}')
        if regrade:
            path = bench.UPSTREAM / case['caseDir']
            need(bench.rule_hash(path) == case['rulesHash'], f'Checker hash {label}')
            grade = bench.run_checks(path, bench.extract_code(row['firstAnswer']))
            repeated = [{'layer': layer['layer'], 'name': check['check_name'], 'passed': check['passed'],
                         'expected': check['expected'], 'actual': check['actual']}
                        for layer in grade['layers'] for check in layer['details']]
            need(grade['passed'] == row['passed'] and repeated == checks, f'Exact offline regrade {label}')
        need(row['tokens'].keys() == summary['tokens'].keys(), f'Token fields {label}')
        tokens.update(row['tokens'])
        sdk_total[case['sdk']] += 1
        sdk_passed[case['sdk']] += row['passed']
        failed_checks.update(check['name'] for check in checks if not check['passed'])
    passed = sum(row['passed'] for row in rows)
    need(passed == summary['passed'] == 577 and summary['failed'] == 37, 'Pass/fail totals')
    need(round(100*passed/614, 2) == summary['score100'] == 93.97, 'Score')
    need(dict(tokens) == summary['tokens'], 'Token totals')
    need(summary['bySdk'] == {sdk: {'total': total, 'passed': sdk_passed[sdk]} for sdk, total in sdk_total.items()}, 'SDK totals')
    need(dict(failed_checks) == summary['failedChecks'], 'Failed-check totals')
    need(sum(row['transportWarning'] for row in rows) == summary['transportWarningCases'] == 0, 'Transport warning total')
    need(sum(row['intermediateMessages'] for row in rows) == summary['intermediateMessages'], 'Intermediate messages')
    need(summary['failedQuestions'] == [{'ordinal': row['ordinal'], 'caseKey': row['caseKey']} for row in rows if not row['passed']], 'Failed-question list')
    previous, combined = read(PREVIOUS), read(COMBINED)
    group = {'effort': 'max', 'passed': 577, 'score': 93.97, 'denominator': 614}
    model = {'model': 'gpt-6.3-astra', 'displayName': 'GPT-6.3 Astra', 'groups': {'max': group}, 'best': group}
    need(combined['models'] == sorted([*previous['models'], model], key=lambda item: -item['best']['passed']), 'Ranking and historical scores')
    need(combined['sourceSummaries'] == [*previous['sourceSummaries'], {'path': RESULT, 'sha256': digest((ROOT/RESULT).read_bytes())}], 'Summary source hashes')
    need(combined['modelsCount'] == len(combined['models']) == 14 and combined['combinations'] == 42
         and combined['scoredAttempts'] == 42*614 == 25788 and combined['denominatorPerCombination'] == 614, 'Leaderboard totals')
    need(combined['models'][2]['model'] == 'gpt-6.3-astra', 'Overall rank 3')
    max_models = sorted([item for item in combined['models'] if 'max' in item['groups']], key=lambda item: -item['groups']['max']['passed'])
    need(max_models[0]['model'] == 'gpt-6.3-astra', 'Max rank 1')
    return {'ok': True, 'model': 'gpt-6.3-astra', 'effort': 'max', 'passed': passed, 'total': 614,
            'score': 93.97, 'models': 14, 'combinations': 42, 'scoredAttempts': 25788,
            'exactRegrades': 614 if regrade else 0, 'modelCalls': 0}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--regrade', action='store_true')
    print(json.dumps(verify(parser.parse_args().regrade), ensure_ascii=False, indent=2))
