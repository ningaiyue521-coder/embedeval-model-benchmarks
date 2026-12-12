# EmbedEval · 嵌入式代码修复实测

**固定题库 · 每题独立会话 · 只计首次答案 · 原始答卷可核验**

[评测程序与下载](#评测程序与下载) · [反重力登录排障](docs/antigravity-login-recovery-windows.md) · [成绩总表](#模型成绩总表) · [报告导航](#报告导航) · [评分口径](#评分口径) · [本地核验](#本地核验)

| 题库 | 已测模型 | 已测档位组合 | 计分题次 |
|:---:|:---:|:---:|:---:|
| **614 题** | **14 款** | **48 组** | **29,472** |

> 冻结 **L0 静态检查 + L3 规则检查**；未编译、仿真或实机验证。规则分不等于真实修复率，本项目不是 EmbedEval 官方榜单。

## 评测程序与下载

**EmbedEval Arena 0.1.0**：让支持终端、HTTP 或 MCP 的模型助手自行接入，完成领题、提交首答、固定规则评分与进度记录。

- [Windows x64 免安装包](https://github.com/ningaiyue521-coder/embedeval-model-benchmarks/releases/download/arena-v0.1.0/EmbedEval-Arena-0.1.0-Windows-x64.zip)
- [完整 Release 与源码运行包](https://github.com/ningaiyue521-coder/embedeval-model-benchmarks/releases/tag/arena-v0.1.0)
- [使用、模型接入、MCP 与部署说明](arena/README.md) · [程序源代码](arena/) · [本地校验记录](arena/release/validation.json)

解压后运行 `EmbedEval-Server.exe`，打开程序输出的管理链接，为每个模型/档位分别创建一轮评测，再把邀请或“参测包”交给模型助手。支持614题全量、10题预检、首答锁定、暂停续跑、实时进度、分组排行榜及JSON导出。程序不提供模型，也不会自动调用付费模型；答题消耗参测平台自身额度。

![EmbedEval Arena 管理面板，示例入口尚未开始答题](arena/assets/dashboard.png)

默认仅监听本机。`127.0.0.1` 邀请只能交给同机助手；云端助手需要部署可访问的 HTTPS 评分服务。**GitHub 仓库和 Release 是代码/下载入口，不是已经部署好的公网跑分服务。** 管理链接只供管理者使用，发给模型的应是单轮邀请或精简参测包。

本地通过22项检查，并用614份参考答卷及614份对应缺陷答卷完成打包后评分校验；这些是软件自检，不是新模型成绩。新协议的助手自助评测榜单与下方历史实测表分开，不自动混排。分数仍仅为冻结L0/L3规则分。

## 运行环境排障

- [Windows 反重力更新后登录失败：定位、备份、处理与回滚](docs/antigravity-login-recovery-windows.md)。针对本例验证过的2.38.0 / 2.39.0精确构建，附默认只读、未知哈希拒绝修改的手动脚本；区分登录校验、本人验证、服务端地区和额度问题。

## 模型成绩总表

所有已测档位统一以 **614 题为分母**。表格显示「百分制规则分 / 通过题数」；`—` 表示未测。按各模型**最高已测档位**排序，高亮该档成绩；High、Xhigh、Max 分列，不视作相同推理设置。

| 模型 | Low | Medium | High | Xhigh（极高） | Max |
|:---|---:|---:|---:|---:|---:|
| Gemini 4 Hydrogen | 93.81 / 576 | — | **94.63 / 581**\* | — | — |
| Gemini 4 Neon | — | **94.63 / 581** | — | — | — |
| GPT-6.3 Astra | 93.00 / 571 | 93.81 / 576 | 93.49 / 574 | **93.97 / 577** | **93.97 / 577** |
| GPT-6.2 Astra | 90.23 / 554 | — | 91.69 / 563 | 92.51 / 568 | **93.32 / 573** |
| GPT-6.2 Sol | 86.32 / 530 | — | 90.39 / 555 | 90.88 / 558 | **92.02 / 565** |
| GPT-6 Astra | 91.04 / 559 | — | 91.21 / 560 | **91.86 / 564** | **91.86 / 564** |
| GPT-6.1 Sol | 90.72 / 557 | — | 91.04 / 559 | 91.37 / 561 | **91.86 / 564** |
| GPT-6 Sol | 86.81 / 533 | — | 88.76 / 545 | 88.27 / 542 | **89.74 / 551** |
| GPT-6.1 Terra | 85.02 / 522 | — | 85.83 / 527 | 86.97 / 534 | **88.44 / 543** |
| GPT-5.5 | 84.85 / 521 | — | — | **88.11 / 541** | — |
| Grok 4.7 | — | — | **87.95 / 540** | — | — |
| GPT-5.6 Sol | 83.88 / 515 | — | 85.18 / 523 | 86.81 / 533 | **87.62 / 538** |
| GPT-6 Luna | 80.29 / 493 | — | **81.92 / 503** | 81.11 / 498 | 81.76 / 502 |
| GPT-5.6 Luna | 78.18 / 480 | — | 77.20 / 474 | **79.15 / 486** | 78.83 / 484 |

\* **Gemini 4 Hydrogen** 本次新增 Antigravity 纯单一档位 `high` 全量 614 题实测（**581/614 = 94.63 分**，追平 Gemini 4 Neon `medium`）；此前混合续跑成绩为 Q1–Q328 Cursor CLI `xhigh`（307/328 = 93.60）+ Q329–Q614 Antigravity `high`（271/286 = 94.76），合并通过 **578/614（94.14 分）**。**Gemini 4 Neon** 为 Antigravity 下的纯单一档位 `medium` 完整 614 题实测（**581/614 = 94.63 分**）。

![各模型最高已测规则分，统一以 614 题为分母，档位分别标注](assets/best-complete-scores-20261212.svg)

**2026-12-12 更新（Hydrogen Low）：**新增 **Gemini 4 Hydrogen (Low)** Antigravity 纯单一档位全量 614 题单次实测（独立会话、0 异常、0 空答卷），通过 **576/614（93.81 分）**。[Hydrogen Low 详细报告](results/gemini-4-hydrogen-low-antigravity-20261212.md)

**2026-12-12 更新（Hydrogen High）：**新增 **Gemini 4 Hydrogen (High)** Antigravity 纯单一档位全量 614 题单次实测（EmbedEval Arena 独立会话、0 异常、0 空答卷），通过 **581/614（94.63 分）**，并列总榜第 1。[Hydrogen High 详细报告](results/gemini-4-hydrogen-high-antigravity-20261212.md)

**2026-12-12 更新：**补齐 **GPT-6.3 Astra / Low、Medium、High、Xhigh** 各 614 题，保留同日 Max，共 3,070 份首答。最高已测成绩 **577/614（93.97 分，xhigh / max）**，总榜第 3。新增 2,456 份首答全部逐项离线复评分一致，0 生成错误。[五档详细报告与答卷](results/gpt-6.3-astra-five-efforts-20261212.md)

**2026-12-10 更新（Neon）：**新增 **Gemini 4 Neon (Medium)** 完整 614 题单次实测（Antigravity 独立会话、0 错误、0 空答卷），通过 **581/614（94.63 分）**，位列总榜第 1。[Neon 详细报告](results/gemini-4-neon-medium-antigravity-20261210.md)

**2026-12-10 更新：**将 **Gemini 4 Hydrogen** 纳入主表与总排名第 1（**578/614 = 94.14 分**）。前 328 题来自 Cursor CLI `xhigh`（2026-12-03 预算暂停，307/328 = 93.60）；后 286 题（Q329–Q614）由 Antigravity `high` 独立单题会话续跑补全（271/286 = 94.76）。[续跑与合并详细报告](results/gemini-4-hydrogen-antigravity-continuation-20261207.md) · [前 328 题同题对比](results/matched-328-model-comparison-20261203.md)

**2026-11-19 更新**　补齐 GPT-6.2 Astra 的 High、Max，两款 GPT-6.2 模型共 8 组、4,912 份首答。[成绩与答卷](results/gpt-6.2-sol-astra-20261118.md)

**2026-11-06 更新：**补齐 9 个档位组合，新增 5,526 份首次答案，全部核验并按冻结 L0/L3 规则重评一致。[新增成绩与耗时](results/missing-nine-tiers-20261106.md)。

**2026-10-27 更新：**新增 GPT-6.1 Terra 的 Low、High、Xhigh 和 Max 四档各 614 题。每题保留首次最终答案；CLI 存在传输重连，不能证明每题只有一次网络请求。[Terra 详细报告](results/gpt-6.1-terra-four-efforts-20261027.md)

**2026-10-14 更新：**Grok 4.7 High 纳入总表，540 题通过，**87.95 分**。611 题有首答，3 次尝试无有效最终答案计 0 分，未重答。旧的 88.38 分只反映已答题比例，不作为本榜成绩。[Grok 详细报告](results/grok-4.7-high-stopped-20261014.md)

[总表机器可读数据](results/all-models-summary-20261212.json) · [最新总排名与档位排名](results/rankings-20261212.md) · [Low/XHigh 均分排名](results/rankings-20261212.md#low-与-xhigh-均分排名) · [Max 档排名](results/rankings-20261212.md#max-档排名) · [历史价格](results/seven-models-scores-prices-20261009.md) · [历史耗时](results/seven-models-speed-20261009.md)

## 报告导航

| 内容 | 报告 | 口径 |
|:---|:---|:---|
| 14 款模型成绩总表 | [汇总数据](results/all-models-summary-20261212.json) | 47 组全量 614 题成绩（含 Astra 6.3 五档、Hydrogen High、Neon Medium 与 Hydrogen 混合续跑） |
| 最新总排名与档位排名 | [当前排名](results/rankings-20261212.md) | 统一分母 614 |
| Gemini 4 Hydrogen (Low) | [614 题成绩](results/gemini-4-hydrogen-low-antigravity-20261212.md) | Antigravity 纯 `low` 全量 614 题（576/614 = 93.81） |
| Gemini 4 Hydrogen (High) | [614 题成绩](results/gemini-4-hydrogen-high-antigravity-20261212.md) | Antigravity 纯 `high` 全量 614 题（581/614 = 94.63） |
| GPT-6.3 Astra 五档 | [3,070 份首答成绩](results/gpt-6.3-astra-five-efforts-20261212.md) | Low、Medium、High、Xhigh、Max；Codex CLI 0.177.3，冻结规则逐项离线复评 |
| Gemini 4 Neon (Medium) | [614 题成绩](results/gemini-4-neon-medium-antigravity-20261210.md) | Antigravity 纯 `medium` 全量 614 题（581/614 = 94.63） |
| Gemini 4 Hydrogen 续跑合并 | [614 题成绩](results/gemini-4-hydrogen-antigravity-continuation-20261207.md) | Q1–Q328 Cursor `xhigh`（307/328）+ Q329–Q614 Antigravity `high`（271/286），合并 578/614（94.14） |
| Gemini 4 Hydrogen · 328 题预算暂停 | [暂停报告](results/gemini-4-hydrogen-xhigh-cursor-budget-stop-20261203.md) · [同题对比](results/matched-328-model-comparison-20261203.md) | 仅 Q1–Q328 局部子集（307/328 = 93.60） |
| 历史 11 款模型总表（2026-11-18） | [历史汇总](results/all-models-summary-20261118.json) · [历史排名](results/rankings-20261118.md) | 39 个纯 Codex CLI 档位组合 |
| GPT-6.2 Sol / Astra | [详细成绩](results/gpt-6.2-sol-astra-20261118.md) | 8 组 × 614 题，首次答案与逐题核验 |
| 2026-11-06 补齐九档 | [新增成绩](results/missing-nine-tiers-20261106.md) | 9 组 × 614 题，首次答案与逐题核验 |
| Grok 4.7 High | [614 题成绩](results/grok-4.7-high-stopped-20261014.md) | 540 题通过，3 次无有效答案计 0 |
| GPT-6.1 Terra 四档 | [详细成绩](results/gpt-6.1-terra-four-efforts-20261027.md) | 4 组 × 614 题，首次答案及重连记录 |
| 历史 Low / XHigh · 2026-10-08 | [详细对比](results/seven-models-low-xhigh-20261008.md) | 14 组 × 614 题 |
| 历史 Max · 2026-10-09 | [详细成绩](results/max-614-20261009.md) | 3 组 × 614 题 |
| Claude Opus High | [Cursor 小样本](results/cursor-samples-20260928.md) | 30 题通过 29 题，样本不进入主表 |
| GPT-5.6 Terra Low | [暂停记录](results/partial-terra-low-20260928.json) | 127 题局部样本，无全量成绩 |
| 早期试跑 | [10 题矩阵](results/starter-10.json) | 38 组、380 份首答 |
| 原始答卷 | [首答与逐项评分](answers/README.md) | JSONL、哈希、异常状态 |
| 实验说明 | [题库](data/README.md) · [方法](docs/methodology.md) · [判题器局限](docs/grader-limitations.md) | 固定题面与评分规则 |

## 评分口径

- 每题只计首次最终答案，不追问或根据得分修改答案。2026-11-06 与 2026-11-18 批次允许对未产出首答的传输失败补发。
- 有效首答通过全部冻结 L0/L3 检查得 10 分，否则 0 分；没有有效最终答案的尝试也计 0 分。
- 主表分数 = 通过题数 ÷ **614** × 100。没有答案的记录保留原始状态，不伪造评分检查结果。
- 图表取各模型最高已测档位，属于不同设置的成绩对比；并非相同算力档位下的模型排名。

Grok 的三条异常分别是配置文件改名失败、TLS 连接断开和长时间未返回后停止，原因在报告中保留。Low/Xhigh、Max 和 Grok 来自不同日期、平台及并发条件，耗时不能直接解释为模型本身速度差。价格及外部测速报告保留注明的 **2026-10-09 历史口径**。

原有暂停 Sol/Astra 的 300 份答卷、Grok 早期 6 题快照保留作审计，不重复计入主表题次。早期 SVG 动画与嵌入式问答综合题库不计入本仓库。

## 本地核验

Python 3.12+，不需要密钥，不调用模型，也不改答案或分数。

```bash
python verify_results.py
python verify_six_models.py
python verify_gpt61.py
python verify_all_models.py
python verify_additional_results.py
python verify_grok_stopped.py
python verify_combined_summary.py
python verify_missing_results.py
python verify_gpt62_results.py
python verify_hydrogen_results.py
python verify_neon_results.py
python verify_gpt63_results.py
python verify_gpt63_four_efforts_results.py
python verify_hydrogen_high_results.py
python verify_hydrogen_low_results.py
```

<details>
<summary><strong>继续跑新测试：安装与使用</strong></summary>

需要已登录的 Codex CLI 和固定版本上游检查器。Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python setup_upstream.py
python batch_runner.py doctor
python batch_runner.py prepare --run my-new-round --models gpt-6-luna --efforts low
python batch_runner.py run --run my-new-round --workers 4
python batch_runner.py status --run my-new-round
```

macOS/Linux 用 `source .venv/bin/activate` 激活。`run` 会消耗账户额度；结果保存至忽略上传的 `.runs/`。详见 [复现与运行方法](docs/reproduce.md)；也可以用 [网页评分器](server.py) 录入首答。

</details>

---

基于 [EmbedEval](https://github.com/Ecro/embedeval) 提交 [`fdbcb9b`](https://github.com/Ecro/embedeval/tree/fdbcb9b93476149cce2d395532bf5164811fe053)：219 个基础案例生成 614 个变体，并非 614 个独立工程任务。

Apache-2.0 · [LICENSE](LICENSE) · [NOTICE](NOTICE) · **2026-12-12**
