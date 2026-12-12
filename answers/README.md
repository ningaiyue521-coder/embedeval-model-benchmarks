# 首次答案

52 份 JSONL 合计 **30,315 条记录**（含历史样本、暂停轮次及 Hydrogen 分段与合并的重复存档，不能作为主表计分题次）。其中七模型完整 Low / 极高总榜采用 8,596 份首答，后续三组 Max 采用 1,842 份首答；GPT-6.1 Terra 四档新增 2,456 份首答。新增 Grok 停止轮次包含 611 份首答和 3 条无最终答案的异常记录；其前 6 份答卷与历史样本重复，不作为新增模型答案计数。其他历史试跑、小样本或暂停记录不计入全量排名。

`firstAnswer` 为首次最终答案，`checks` 为原始逐项规则结果。Grok 的 3 条异常记录中 `firstAnswer`、`answerHash` 和 `passed` 均为 `null`，不会冒充已评分失败答卷。

汇总计分时，这 3 次无有效最终答案的尝试计 0 分，分母仍为 614；Grok 4.7 High 的 **87.95 分**纳入首页主表。原始状态为 null 表示没有答卷和检查结果，不能据此从计分分母中移除。

| 文件 | 记录数 |
|---|---:|
| [20261027-gpt-6.1-terra-low.jsonl](20261027-gpt-6.1-terra-low.jsonl) | 614 |
| [20261027-gpt-6.1-terra-high.jsonl](20261027-gpt-6.1-terra-high.jsonl) | 614 |
| [20261027-gpt-6.1-terra-xhigh.jsonl](20261027-gpt-6.1-terra-xhigh.jsonl) | 614 |
| [20261027-gpt-6.1-terra-max.jsonl](20261027-gpt-6.1-terra-max.jsonl) | 614 |
| [20261014-grok-4.7-high-stopped.jsonl](20261014-grok-4.7-high-stopped.jsonl) | 614（611 首答 + 3 异常） |
| [20261009-gpt-6.1-sol-max.jsonl](20261009-gpt-6.1-sol-max.jsonl) | 614 |
| [20261009-gpt-6-sol-max.jsonl](20261009-gpt-6-sol-max.jsonl) | 614 |
| [20261009-gpt-6-luna-max.jsonl](20261009-gpt-6-luna-max.jsonl) | 614 |
| [20260928-claude-opus-5-5-high-sample.jsonl](20260928-claude-opus-5-5-high-sample.jsonl) | 30 |
| [20260928-grok-4.7-high-sample.jsonl](20260928-grok-4.7-high-sample.jsonl) | 6 |
| [20260928-gpt-5.5-xhigh.jsonl](20260928-gpt-5.5-xhigh.jsonl) | 614 |
| [20260928-gpt-5.6-luna-low.jsonl](20260928-gpt-5.6-luna-low.jsonl) | 614 |
| [20260928-gpt-5.6-luna-xhigh.jsonl](20260928-gpt-5.6-luna-xhigh.jsonl) | 614 |
| [20260928-gpt-5.6-sol-xhigh.jsonl](20260928-gpt-5.6-sol-xhigh.jsonl) | 614 |
| [20260928-gpt-5.6-terra-low-partial.jsonl](20260928-gpt-5.6-terra-low-partial.jsonl) | 127 |
| [20260928-gpt-6-astra-xhigh.jsonl](20260928-gpt-6-astra-xhigh.jsonl) | 614 |
| [20260928-gpt-6-luna-xhigh.jsonl](20260928-gpt-6-luna-xhigh.jsonl) | 614 |
| [20260928-gpt-6-sol-xhigh.jsonl](20260928-gpt-6-sol-xhigh.jsonl) | 614 |
| [20261008-gpt-6.1-sol-low.jsonl](20261008-gpt-6.1-sol-low.jsonl) | 614 |
| [20261008-gpt-6.1-sol-xhigh.jsonl](20261008-gpt-6.1-sol-xhigh.jsonl) | 614 |
| [56sol-low-614.jsonl](56sol-low-614.jsonl) | 614 |
| [luna-low-614.jsonl](luna-low-614.jsonl) | 614 |
| [paused-xhigh-614.jsonl](paused-xhigh-614.jsonl) | 300 |
| [sol55astra-low-614.jsonl](sol55astra-low-614.jsonl) | 1,842 |
| [starter-10.jsonl](starter-10.jsonl) | 380 |

从仓库根目录运行 `python verify_all_models.py` 核验七模型总榜，运行 `python verify_gpt61.py` 核验 GPT-6.1 Sol 答卷，运行 `python verify_results.py` 核验原有历史轮次，运行 `python verify_additional_results.py` 核验后续 Max 与 Cursor 样本，运行 `python verify_grok_stopped.py` 核验本轮 Grok 记录。运行 `python verify_terra_results.py` 核验 Terra 四档及新总表。均不调用模型。

## 2026-11-06 新增九档

新增 5,526 份首答，全部逐题核验并以冻结规则复评分一致。

- [20261106-gpt-5.6-luna-high.jsonl](20261106-gpt-5.6-luna-high.jsonl)：614 份。
- [20261106-gpt-5.6-sol-high.jsonl](20261106-gpt-5.6-sol-high.jsonl)：614 份。
- [20261106-gpt-6-luna-high.jsonl](20261106-gpt-6-luna-high.jsonl)：614 份。
- [20261106-gpt-5.6-luna-max.jsonl](20261106-gpt-5.6-luna-max.jsonl)：614 份。
- [20261106-gpt-5.6-sol-max.jsonl](20261106-gpt-5.6-sol-max.jsonl)：614 份。
- [20261106-gpt-6-astra-high.jsonl](20261106-gpt-6-astra-high.jsonl)：614 份。
- [20261106-gpt-6-sol-high.jsonl](20261106-gpt-6-sol-high.jsonl)：614 份。
- [20261106-gpt-6.1-sol-high.jsonl](20261106-gpt-6.1-sol-high.jsonl)：614 份。
- [20261106-gpt-6-astra-max.jsonl](20261106-gpt-6-astra-max.jsonl)：614 份。

## 2026-11-18 GPT-6.2 成绩

Sol 和 Astra 共 4,912 份首答，覆盖两款模型各四档。运行 `python verify_gpt62_results.py` 核验存档与主榜。

- [20261118-gpt-6.2-sol-low.jsonl](20261118-gpt-6.2-sol-low.jsonl) · 614 份。
- [20261118-gpt-6.2-sol-high.jsonl](20261118-gpt-6.2-sol-high.jsonl) · 614 份。
- [20261118-gpt-6.2-sol-xhigh.jsonl](20261118-gpt-6.2-sol-xhigh.jsonl) · 614 份。
- [20261118-gpt-6.2-sol-max.jsonl](20261118-gpt-6.2-sol-max.jsonl) · 614 份。
- [20261118-gpt-6.2-astra-low.jsonl](20261118-gpt-6.2-astra-low.jsonl) · 614 份。
- [20261118-gpt-6.2-astra-high.jsonl](20261118-gpt-6.2-astra-high.jsonl) · 614 份。
- [20261118-gpt-6.2-astra-xhigh.jsonl](20261118-gpt-6.2-astra-xhigh.jsonl) · 614 份。
- [20261118-gpt-6.2-astra-max.jsonl](20261118-gpt-6.2-astra-max.jsonl) · 614 份。

## 2026-12-03 / 2026-12-10 Gemini 4 Hydrogen（Cursor 暂停 + Antigravity 续跑合并）

- [20261203-gemini-4-hydrogen-xhigh-cursor-partial.jsonl](20261203-gemini-4-hydrogen-xhigh-cursor-partial.jsonl) · 328 份（Q1–Q328，Cursor CLI `xhigh`，因预算暂停，通过 307/328）。
- [20261207-gemini-4-hydrogen-high-antigravity-329-614.jsonl](20261207-gemini-4-hydrogen-high-antigravity-329-614.jsonl) · 286 份（Q329–Q614，Antigravity `high` 续跑补全，通过 271/286）。
- [20261207-gemini-4-hydrogen-merged-614.jsonl](20261207-gemini-4-hydrogen-merged-614.jsonl) · 614 份（上述两段按题序合并，合计通过 578/614 = 94.14 分；各自保留原始 `effort` 与 `harness` 字段）。

## 2026-12-10 Gemini 4 Neon (Medium)

- [20261210-gemini-4-neon-medium-antigravity.jsonl](20261210-gemini-4-neon-medium-antigravity.jsonl) · 614 份（Antigravity 纯 `medium` 完整 614 题单次首答，通过 **581/614 = 94.63 分**，运行 `python verify_neon_results.py` 核验）。

## 2026-12-12 GPT-6.3 Astra / Max

- [20261212-gpt-6.3-astra-max.jsonl](20261212-gpt-6.3-astra-max.jsonl) · 614 份首答，通过 **577/614 = 93.97 分**。
- Codex CLI 0.177.3，纯 Max；`python verify_gpt63_results.py` 核验，安装固定检查器后加 `--regrade` 可逐项离线复评。

## 2026-12-12 Gemini 4 Hydrogen (High)

- [20261212-gemini-4-hydrogen-high-antigravity.jsonl](20261212-gemini-4-hydrogen-high-antigravity.jsonl) · 614 份（Antigravity 纯 `high` 完整 614 题单次首答，通过 **581/614 = 94.63 分**，运行 `python verify_hydrogen_high_results.py` 核验）。

## 2026-12-12 Gemini 4 Hydrogen (Low)

- [20261212-gemini-4-hydrogen-low-antigravity.jsonl](20261212-gemini-4-hydrogen-low-antigravity.jsonl) · 614 份（Antigravity 纯 `low` 完整 614 题单次首答，通过 **576/614 = 93.81 分**，运行 `python verify_hydrogen_low_results.py` 核验）。

## 2026-12-12 GPT-6.3 Astra / Low、Medium、High、Xhigh

新增四档各 614 份首答，保留上述 Max，五档共 3,070 份。运行 `python verify_gpt63_four_efforts_results.py` 核验新增四档及最新总表，加 `--regrade` 可逐项离线复评，不调用模型。

- [20261212-gpt-6.3-astra-low.jsonl](20261212-gpt-6.3-astra-low.jsonl) · 614 份，通过 **571/614 = 93.00 分**。
- [20261212-gpt-6.3-astra-medium.jsonl](20261212-gpt-6.3-astra-medium.jsonl) · 614 份，通过 **576/614 = 93.81 分**。
- [20261212-gpt-6.3-astra-high.jsonl](20261212-gpt-6.3-astra-high.jsonl) · 614 份，通过 **574/614 = 93.49 分**。
- [20261212-gpt-6.3-astra-xhigh.jsonl](20261212-gpt-6.3-astra-xhigh.jsonl) · 614 份，通过 **577/614 = 93.97 分**。

[五档完整报告](../results/gpt-6.3-astra-five-efforts-20261212.md) · [新增四档机器可读汇总](../results/gpt-6.3-astra-four-efforts-20261212.json)
