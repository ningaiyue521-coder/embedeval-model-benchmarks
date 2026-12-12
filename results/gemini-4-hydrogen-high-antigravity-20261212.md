# Gemini 4 Hydrogen (High) — Antigravity 全量嵌入式代码修复实测

完整 614 题单一档位（Antigravity `high`）实测完成（EmbedEval Arena 轮次 `7eb9dbfbd5cc4184`）。通过 **581/614 = 94.63%**，失败 33 题，0 异常。

| 模型 | 档位 | 运行器 | 通过 / 题数 | 规则分 |
|---|---|---|---:|---:|
| Gemini 4 Hydrogen | high | Antigravity | 581/614 | **94.63** |

## 按 SDK 分布

| SDK | 通过 / 题数 | 规则分 |
|---|---:|---:|
| embedded-linux | 537/569 | 94.38 |
| esp-idf | 2/2 | 100.00 |
| zephyr | 42/43 | 97.67 |

- 原始答卷：[20261212-gemini-4-hydrogen-high-antigravity.jsonl](../answers/20261212-gemini-4-hydrogen-high-antigravity.jsonl)
- 评分范围：仅官方 L0 静态检查 + L3 规则检查；未编译、未仿真、未实机验证
- 固定上游提交：`fdbcb9b93476149cce2d395532bf5164811fe053`
