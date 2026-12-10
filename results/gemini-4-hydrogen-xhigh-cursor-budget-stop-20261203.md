# Gemini 4 Hydrogen Extra High — Cursor embedded-code benchmark

Budget-stopped matched subset: 328/614 cases scored. No full-round score.

Result on these same cases: **307/328 = 93.60%**, 21 failed.

One fresh Cursor CLI ask-mode session per case; first answer only. No candidate tools or grading feedback.

| Model / harness | Passed | Rule score |
|---|---:|---:|
| Gemini 4 Hydrogen Extra High / Cursor CLI | 307/328 | 93.60 |
| GPT-6.1 Sol Max / Codex CLI | 305/328 | 92.99 |
| GPT-6.2 Sol Max (2026-12-02 retest) / Codex CLI | 303/328 | 92.38 |

## Results by SDK

| SDK | Passed | Rule score |
|---|---:|---:|
| embedded-linux | 298/318 | 93.71 |
| zephyr | 9/10 | 90.00 |

## Scope and audit

- 仅官方 L0 静态检查 + L3 规则检查；未编译、未仿真、未实机验证
- 328 unique sessions and saved first outputs; all outputs regraded offline with the original frozen checker.
- Baselines use exactly the same case keys as the Hydrogen subset, not their 614-case aggregate scores.
- The first session's model label included 300K. Its saved answer was graded without another model invocation.
- 2 socket failures before init/prompt dispatch were recovered; no generated answer was retried.
- 1 successful empty first outputs were preserved and scored zero by the unchanged checks.
- Different harnesses and serving dates apply; this is not a pure model-only comparison.
- No actual Cursor charge was established. Token fields are retained as returned by the CLI.

Pinned upstream: `fdbcb9b93476149cce2d395532bf5164811fe053`.
