"""Verify four additional GPT-6.3 Astra efforts and the complete leaderboard, without model calls."""
from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
import json

import verify_gpt63_results as previous
import verify_hydrogen_high_results
from verify_gpt62_results import FIELDS

ROOT, read, digest, need = previous.ROOT, previous.read, previous.digest, previous.need
RESULT = 'results/gpt-6.3-astra-four-efforts-20261212.json'
PREVIOUS_COMBINED = 'results/all-models-summary-20261212-hydrogen-high.json'
COMBINED = 'results/all-models-summary-20261212.json'
EFFORTS = ['low', 'medium', 'high', 'xhigh']


def verify(regrade=False):
    verify_hydrogen_high_results.verify(regrade=False)
    catalog, summary = read('data/catalog.json'), read(RESULT)
    cases = catalog['cases']
    need(summary['model'] == 'gpt-6.3-astra' and summary['efforts'] == EFFORTS, 'Exact requested effort matrix')
    need(summary['sourceRevision'] == catalog['revision']
         and summary['catalogSha256'] == digest((ROOT/'data/catalog.json').read_bytes()), 'Frozen catalog')
    need(summary['questionsPerCombination'] == len(cases) == 614 and len(summary['groups']) == 4, 'Full matrix')
    need(summary['verifiedFirstAnswers'] == summary['uniqueSessions'] == 2456
         and summary['uniqueSessionsIncludingPreviousMax'] == 3070
         and summary['regradedWithFrozenL0L3'] and summary['modelCallsDuringAudit'] == summary['toolsUsed'] == 0
         and summary['maxAnswersRepeated'] is False, 'Local audit counters')
    protocol = summary['protocol']
    need(digest(protocol['candidateInstructions']) == protocol['candidateInstructionsSha256'], 'Instruction hash')
    need(protocol == read(previous.RESULT)['protocol'], 'Same frozen candidate protocol as Max')
    need(summary['concurrency'] == [{'caseOrdinals': [1, 149], 'workers': 16},
                                    {'caseOrdinals': [150, 614], 'workers': 32}], 'Recorded execution phases')
    if regrade:
        import bench

    results, starts, finishes = [], [], []
    for effort, group in zip(EFFORTS, summary['groups'], strict=True):
        answer_file = f'answers/20261212-gpt-6.3-astra-{effort}.jsonl'
        archive = (ROOT/answer_file).read_bytes()
        rows = [json.loads(line) for line in archive.decode('utf-8').splitlines() if line.strip()]
        need(group['answerFile'] == answer_file and digest(archive) == group['answerFileSha256'], f'{effort}: archive hash')
        need(len(rows) == group['count'] == 614 and group['generationErrors'] == group['formatErrorsCountedZero'] == 0,
             f'{effort}: complete valid first answers')
        tokens, sdk_total, sdk_passed, failed_checks = Counter(), Counter(), Counter(), Counter()
        for ordinal, (row, case) in enumerate(zip(rows, cases, strict=True), 1):
            label = f'{effort} Q{ordinal}'
            need(set(row) == FIELDS, f'Export whitelist {label}')
            need((row['ordinal'], row['caseKey'], row['caseId']) == (ordinal, case['key'], case['id']), f'Case order {label}')
            need(row['model'] == group['model'] == 'gpt-6.3-astra' and row['effort'] == group['effort'] == effort,
                 f'Model and effort {label}')
            need(row['round'] == row['sourceRun'] == group['sourceRun'] == summary['sourceRun'] and row['attempt'] == 1,
                 f'First-attempt provenance {label}')
            need((row['promptHash'], row['rulesHash'], row['revision']) ==
                 (case['promptHash'], case['rulesHash'], catalog['revision']), f'Frozen hashes {label}')
            need(row['firstAnswer'].strip() and digest(row['firstAnswer']) == row['answerHash'], f'Answer hash {label}')
            need(row['status'] == 'graded' and type(row['passed']) is bool and type(row['transportWarning']) is bool
                 and type(row['intermediateMessages']) is int and row['intermediateMessages'] >= 0, f'Grade fields {label}')
            checks = row['checks']
            layers = {check['layer'] for check in checks}
            need(checks and layers in ({0}, {0, 3}) and all(type(check['passed']) is bool for check in checks)
                 and row['passed'] == (layers == {0, 3} and all(check['passed'] for check in checks)), f'Rule outcomes {label}')
            if regrade:
                path = bench.UPSTREAM/case['caseDir']
                need(bench.rule_hash(path) == case['rulesHash'], f'Checker hash {label}')
                grade = bench.run_checks(path, bench.extract_code(row['firstAnswer']))
                repeated = [{'layer': layer['layer'], 'name': check['check_name'], 'passed': check['passed'],
                             'expected': check['expected'], 'actual': check['actual']}
                            for layer in grade['layers'] for check in layer['details']]
                need(grade['passed'] == row['passed'] and repeated == checks, f'Exact offline regrade {label}')
            need(row['tokens'].keys() == group['tokens'].keys(), f'Token fields {label}')
            tokens.update(row['tokens'])
            sdk_total[case['sdk']] += 1
            sdk_passed[case['sdk']] += row['passed']
            failed_checks.update(check['name'] for check in checks if not check['passed'])
        passed = sum(row['passed'] for row in rows)
        need(group['passed'] == passed and group['failed'] == 614-passed, f'{effort}: pass/fail totals')
        need(group['score'] == round(100*passed/614, 2), f'{effort}: score')
        need(group['tokens'] == dict(tokens), f'{effort}: token totals')
        need(group['bySdk'] == {sdk: {'total': total, 'passed': sdk_passed[sdk]} for sdk, total in sdk_total.items()},
             f'{effort}: SDK totals')
        need(group['failedChecks'] == dict(failed_checks), f'{effort}: failed-check totals')
        need(group['transportWarningCases'] == sum(row['transportWarning'] for row in rows)
             and group['intermediateMessages'] == sum(row['intermediateMessages'] for row in rows), f'{effort}: event totals')
        need(group['started'] == min(row['started'] for row in rows)
             and group['finished'] == max(row['finished'] for row in rows), f'{effort}: timestamps')
        need(group['secondsIncludingGrading'] == round(sum(row['secondsIncludingGrading'] for row in rows), 2),
             f'{effort}: accumulated time')
        starts.append(group['started'])
        finishes.append(group['finished'])
        results.append({'effort': effort, 'passed': passed, 'score': group['score']})
    need(summary['started'] == min(starts) and summary['finished'] == max(finishes), 'Round timestamps')

    expected = deepcopy(read(PREVIOUS_COMBINED))
    astra = next(model for model in expected['models'] if model['model'] == 'gpt-6.3-astra')
    new_groups = {group['effort']: {'effort': group['effort'], 'passed': group['passed'],
                                  'score': group['score'], 'denominator': 614} for group in summary['groups']}
    astra['groups'] = {**new_groups, **astra['groups']}
    astra['best'] = max(astra['groups'].values(), key=lambda group: group['passed'])
    expected['models'].sort(key=lambda model: -model['best']['passed'])
    expected['combinations'] += 4
    expected['scoredAttempts'] += 2456
    expected['sourceSummaries'].append({'path': RESULT, 'sha256': digest((ROOT/RESULT).read_bytes())})
    combined = read(COMBINED)
    need(combined == expected, 'Complete leaderboard and unchanged historical scores')
    need(combined['modelsCount'] == len(combined['models']) == 14 and combined['combinations'] == 47
         and combined['scoredAttempts'] == 28858 and combined['denominatorPerCombination'] == 614, 'Leaderboard totals')
    return {'ok': True, 'model': 'gpt-6.3-astra', 'groups': results, 'newFirstAnswers': 2456,
            'firstAnswersIncludingPreviousMax': 3070, 'models': 14, 'combinations': 47, 'scoredAttempts': 28858,
            'exactRegrades': 2456 if regrade else 0, 'modelCalls': 0}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--regrade', action='store_true')
    print(json.dumps(verify(parser.parse_args().regrade), ensure_ascii=False, indent=2))
