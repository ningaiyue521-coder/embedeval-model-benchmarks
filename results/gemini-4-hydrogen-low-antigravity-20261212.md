# Gemini 4 Hydrogen (Low) — Antigravity 全量嵌入式代码修复实测

完整 614 题单一档位（Antigravity `low`）实测完成。通过 **576/614 = 93.81%**，失败 38 题，0 异常，0 空答卷。

| 模型 | 档位 | 运行器 | 通过 / 题数 | 规则分 |
|---|---|---|---:|---:|
| Gemini 4 Hydrogen | low | Antigravity | 576/614 | **93.81** |

## 按 SDK 分布

| SDK | 通过 / 题数 | 规则分 |
|---|---:|---:|
| embedded-linux | 532/569 | 93.50 |
| esp-idf | 2/2 | 100.00 |
| zephyr | 42/43 | 97.67 |

- 原始答卷：[20261212-gemini-4-hydrogen-low-antigravity.jsonl](../answers/20261212-gemini-4-hydrogen-low-antigravity.jsonl)
- 评分范围：仅官方 L0 静态检查 + L3 规则检查；未编译、未仿真、未实机验证
- 固定上游提交：`fdbcb9b93476149cce2d395532bf5164811fe053`
