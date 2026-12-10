# 同题 328 题模型对比

仅汇总既有首答；没有调用模型。GPT 使用已有 Max 档，未测 Max 的 GPT-5.5 使用 Xhigh；Hydrogen 使用 Extra High。

| 模型 | 档位 | 通过 / 同题328 | 规则分 |
|---|---|---:|---:|
| Gemini 4 Hydrogen | xhigh | 307/328 | 93.60 |
| gpt-6.1-sol | max | 305/328 | 92.99 |
| gpt-6-astra | max | 304/328 | 92.68 |
| gpt-6.2-astra | max | 304/328 | 92.68 |
| gpt-6-sol | max | 303/328 | 92.38 |
| gpt-6.2-sol | max | 303/328 | 92.38 |
| gpt-5.5 | xhigh | 301/328 | 91.77 |
| gpt-6.1-terra | max | 300/328 | 91.46 |
| gpt-5.6-sol | max | 295/328 | 89.94 |
| gpt-6-luna | max | 287/328 | 87.50 |
| gpt-5.6-luna | max | 273/328 | 83.23 |

Hydrogen 来自 Cursor CLI，GPT 来自 Codex CLI；批次日期不同。仅 L0 静态与 L3 规则检查，未编译、仿真或实机验证。未完成614题，不应当作全量排名。

完整来源与题目集合见 matched-328-model-comparison-20261203.json。
