# Gemini 4 Hydrogen 续跑与合并结果（Q329–Q614 由 Antigravity High 补全）

说明：原文件 `20261203-gemini-4-hydrogen-xhigh-cursor-partial.jsonl`（Q1–Q328，Cursor CLI `xhigh`）保持原样未改动；本次由 Antigravity（Gemini 4 Hydrogen High）独立完成剩余 Q329–Q614，并另存续跑存档与合并存档。

| 区间 | 模型 / 档位 / 运行器 | 通过 / 题数 | 规则分 |
|---|---|---:|---:|
| Q1–Q328（原暂停记录） | Gemini 4 Hydrogen / xhigh / Cursor CLI | 307/328 | 93.60 |
| Q329–Q614（本次续跑） | Gemini 4 Hydrogen / high / Antigravity | 271/286 | 94.76 |
| **Q1–Q614（合并总计）** | 混合档位与运行器（xhigh Cursor + high Antigravity） | **578/614** | **94.14** |

## 续跑部分按 SDK 分布（Q329–Q614）

| SDK | 通过 / 题数 | 规则分 |
|---|---:|---:|
| embedded-linux | 237/251 | 94.42 |
| esp-idf | 2/2 | 100.00 |
| zephyr | 32/33 | 96.97 |

## 合并总计按 SDK 分布（Q1–Q614）

| SDK | 通过 / 题数 | 规则分 |
|---|---:|---:|
| embedded-linux | 535/569 | 94.02 |
| esp-idf | 2/2 | 100.00 |
| zephyr | 41/43 | 95.35 |

- 评分范围：仅官方 L0 静态检查 + L3 规则检查；未编译、未仿真、未实机验证
- 固定上游提交：`fdbcb9b93476149cce2d395532bf5164811fe053`
