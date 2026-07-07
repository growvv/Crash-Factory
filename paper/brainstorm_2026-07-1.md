# CrashBench 研究构想重组报告（2026-07-06）

> 输入：crashbench_paper_1 / drift_paper / drift_paper_2 三版草稿、discuss_1/2/3 全量讨论记录、harmony_crash_work_batch 实验资产盘点、2026-07 时点的两路独立文献核查（SWE-bench 生态 + 移动崩溃复现/GUI agent/鸿蒙学术版图）。

---

## 0. 一页纸结论

**现状**：三版草稿是同一 idea（AutoCrash：多 agent 全自动构建鸿蒙崩溃基准）的三次迭代，方法论已收敛，但全部实验数字是占位符；真实资产是 4 个（+6 个 batch2）方法论上非常扎实的"密封复现环境"样本，漏斗 43→4，主要阻塞是生态级的（模拟器缺 HSP、ABI 不匹配、需真机）。

**文献格局（2026-07 核实）**：
- "移动端 GUI 级崩溃复现基准 + buggy/fixed 双版本差分自动 oracle + HarmonyOS" 三点叠加**完全空白，novelty 成立**；
- 但三面受敌且窗口收窄：鸿蒙面 **ArkEval**（2602.08866，502 个 ArkTS APR 实例）、移动面 **MobileDev-Bench**（2603.24946）与 **SWE-Bench Mobile**（2602.09540）、复现面 **SWT-Bench 谱系**（复现任务定义权）——全是 2025-11 至 2026-03 的新工作；
- "agent 自动搭环境+自动构建基准"的方法论 novelty 已被 RepoLaunch / SWE-rebench / SWE-Factory / SWE-Bench++ 大量占据——**继续把"全自动构建"当头牌是往拥挤赛道里挤**。

**核心建议**：把论文支点从"全自动构建系统"（drift_paper_2 的叙事）**转移到"密封的、差分验证的、复现即任务的基准"**（资产真实支撑的叙事），构建管道降级为贡献 2 并诚实呈现为"执行门控的人机协同构建"，生态阻塞漏斗升级为贡献 3（实证发现）。目标：先 arXiv 占位，再投 ISSTA/FSE 2027。

---

## 1. 三方对齐：草稿宣称 × 资产现实 × 文献空间

| 维度 | 草稿宣称（drift_paper_2） | 资产现实（batch3 盘点） | 文献空间（2026-07） |
|---|---|---|---|
| 规模 | ~300 verified bugs | 4 verified（+6 batch2），目标 100，漏斗 43→4 | 移动复现基准历史规模就是 50–100（AndroR2 90/ReCDroid 68/CrashTranslator 75）；**AndroR2 的 90 个 APK 今天只有 5 个能装**（TreeMind 实测） |
| 自动化 | 六 agent 全自动，78% build 自修复 | 人 + coding agent 协同，执行门控；阻塞多为生态级（agent 修不了） | RepoLaunch/SWE-rebench 已占"agent 自动构建"叙事；但**移动设备级环境**（模拟器/HAP/GUI/faultlogger）无人做 |
| 验证 | v1 crash ∧ v2 no-crash + 3-run 门控 | **真实做到了**：签名子串全命中 + 3/3 正向 + 3/3 负向；还天然抓到一个上游假修复（harmshelf-single-file） | 移动端 GUI 级差分 oracle **零先例**；最近的 MobileDev-Bench 是代码级 F2P |
| 环境 | Docker + 模拟器 | **密封环境**：seed patch + 确定性 mock 后端（崩溃条件编码在 payload 里）+ 固定时间戳 | Android 数据集全部裸 APK 指向已死的真实服务器——这是它们烂掉的根因，我们的 mock 方案是对症解药 |
| 平台 | HarmonyOS 首个 | HarmonyOS 6 / API20 模拟器，真实鸿蒙 NEXT 应用 | 鸿蒙 SE 学术真空（CSUR 路线图原话 "almost no contribution"）；ArkEval 刚占了 APR 位，**复现位还空着** |

**判词**：草稿把最弱的部分（全自动、规模）当卖点，把最强的部分（密封环境、差分 oracle、真实假修复案例）当实现细节。重组的本质是把这个倒过来。

---

## 2. 关键 Motivations（每条都有可引用的证据）

**M1. 复现是杠杆能力，但移动端没有现代基准。**
- 需求侧：reproduce-before-fix 已内化进主流 scaffold（Agentless 用复现测试重排补丁、AutoCodeRover 门控自纠错、Confucius/InfCode 2026）；Google BRT Agent（FSE 2025）证明复现测试使 APR 多修 30% 的 bug、补丁选择 top-1 命中 70%。
- 供给侧：SWT-Bench 谱系只覆盖 Python 单元测试形态；移动端 GUI 级复现任务**没有任何 execution-based 基准**。

**M2. 现有移动崩溃数据集已系统性腐烂，且不可自动判分。**
- TreeMind（2509.22431）原文：AndroR2 90 个 APK 中 81 个装不上；ReCDroid 官方环境要求 Ubuntu 16.04 + Android 5.x；ReBL 靠人工复检判成功；老数据集大概率进了 LLM 训练语料（TreeMind 自认）。
- 2024–2026 **所有**新方法（AdbGPT/ReBL/TreeMind/BugRepro/LTGDroid）都在这批 2021 年数据集的排列组合上评测——领域在用坏尺子量新工具。

**M3. Ground truth 必须来自执行差分，而不是判官或人工。**
- OpenAI 官方弃用 SWE-bench Verified（2026-02）：不稳定实例中 59.4% 有实质缺陷——93 名工程师人工审核也拦不住；UTBoost（ACL 2025）再补 345 个误判；JudgeBench/RAND Judge Reliability Harness 证明 judge 不可靠是内生的。
- **我们自己的数据就有本证**：差分门控抓到 harmshelf-single-file 的 fix commit 实际没修目标路径（fixed 版同路径 3/3 仍崩）——上游开发者自己都不知道。这一个真实案例比十段论证都值钱。

**M4. HarmonyOS 是"高价值 + 零基准 + 低污染"的三重窗口。**
- 生态：HarmonyOS 6 终端 7000 万+、应用市场 40 万+ 应用（HDC 2026-06）；HarmonyOS 7 开放 Agent Framework 2.0。
- 学术：零复现工作、零崩溃基准；已有 ArkAnalyzer(ICSE'25)/HmTest(JCST'25)/HapTest(FSE'25) 为 hdc/hvigor 工具链可行性背书。
- 污染优势：应用和 issue 都足够新，天然规避 M2 的污染问题——这是把"平台小众"劣势翻转成卖点的支点。

**M5. 构建成本是真瓶颈，但诚实的叙事是"执行门控的协同构建"。**
- 真实漏斗 43→4 证明纯自动化在新兴生态不成立（阻塞是缺 HSP、ABI、真机依赖——agent 修不了）；
- 但真实工作流里 coding agent 确实承担了挖掘/构建/mock 编写/验证的大部分执行——**可测量的分阶段自动化率**是诚实且仍然新颖的贡献（移动端无人做过）。

---

## 3. 核心 Insights

**I1. 差分 oracle 是唯一的"硬通货"。** `Crash(v1,s)^3 ∧ ¬Crash(v2,s)^3 ∧ SignatureMatch` 同时解决三件事：ground truth 确定性（M3）、自动判分（agent 提交的任何复现脚本可机器裁决，无需人工/judge）、可再验证性（SDK 更新后重跑即知实例是否存活）。整篇论文应该围绕这一个原语展开，其他都是支撑。

**I2. 基准实例的正确抽象是"密封可复现世界"，不是"一个 bug"。** 每个实例 = 双 HAP + seeded 状态 + 确定性 mock 后端（崩溃条件编码在 payload）+ 签名 oracle + 分档任务卡。Android 前辈们发 裸 APK + 活服务器，五年后 90% 死亡；密封环境是对 M2 的结构性解法，也是工程含金量最高的部分——**草稿几乎没写它，应该升为一等贡献**。

**I3. 每个实例可以一鱼三吃：report-tier 退化评测。** 同一实例配三档输入：完整 issue / 仅 crash stack（CrashTranslator 设定）/ 一句话概述（ReActDroid 设定）。40 个实例 → 120 个评测点，且直接复活了 discuss_1 被丢弃的 "Adversarial Bug Report Benchmark" idea，成本几乎为零。这也顺带回答了"规模小"的质疑。

**I4. 漏斗本身是实证贡献。** 43 个候选、20 个 blocked、淘汰原因分类（缺 HSP/ABI/真机/启动崩/复现不出/假修复）是第一份"新兴移动生态基准构建阻力"的实证数据——对后来者（iOS/车机/穿戴）有独立引用价值。

**I5. 规模锚定在"价值密度"而非数量。** 领域基准历史规模 50–100；我们每个实例带的资产（双构建 + mock + oracle + 分档任务卡）是 AndroR2 单实例的数倍。目标定 40–60 个高密度实例，比虚报 300 个更可信也更可达。

**I6. "构建过程即 agent 评测"保留为一个 RQ，不做头牌。** discuss_2 的 Insight C 有趣但作为主 claim 太弱（PaperBench 已占"过程即评测"心智）；作为 RQ（各阶段 agent 自动化率 + 失败归因）既诚实又保住这个洞察。

---

## 4. 候选 Idea 清单

**Idea A — CrashRepro-Bench：复现即任务的密封差分基准（基准论文）**
> 首个移动端 GUI 级崩溃复现基准：N 个密封实例，任务是"给定 issue（分三档），产出在 buggy 上稳定触发目标签名崩溃、在 fixed 上不触发的复现脚本"，全程机器判分。评测 2–3 个基线 agent + 人类上界，给出失败归因。
- 支柱：I1 差分 oracle + I2 密封环境 + I3 三档输入
- 已有支撑：4 个样本即协议全量验证；假修复案例；oracle 代码已能跑
- 增量工作：扩样到 40–60、评测 harness、移植基线
- 风险：扩样速度、基线移植工作量

**Idea B — AutoCrash 全自动构建系统（现路线，drift_paper_2）**
> 六 agent 全自动流水线，RQ1-7 已设计。
- 风险：①"全自动"与真实漏斗矛盾（43→4，阻塞多为 agent 不可修复的生态问题）；②方法论赛道已拥挤（RepoLaunch/SWE-rebench/SWE-Factory）；③需要管道端到端真跑出 100+ 实例才可信，周期最长；④ CrashTranslator/TreeMind 在"反馈迭代复现"上贴身。
- 保留价值：Build/Repro agent 的执行反馈循环设计、RQ 框架可部分复用。

**Idea C — 推荐合体：密封基准（A 为主）+ 执行门控协同构建（B 降级）+ 生态阻力实证（I4）**
> 一篇论文三个贡献：① 基准与差分 oracle 协议；② 构建方法：agent 执行、执行门控裁决、人做仲裁——报告真实分阶段自动化率；③ 新兴生态构建阻力的漏斗实证 + 假修复案例研究。
- 这是资产真实形状的论文化，每个 claim 都有已存在的证据兜底。

**Idea D — 抗衰变/可再验证（"living benchmark"）**
> 密封实例可在新 SDK/新模拟器上一键重验；对照实验：拿 AndroR2 今天的 5/90 存活率 vs 我们实例的重验存活率。
- 单独成文太薄；作为 C 的一节（RQ5）+ Discussion 卖点非常锋利——它正面回应了整个领域的腐烂问题（M2），也呼应了 drift 这个被浪费的文件名。

**Idea E — 跨平台切片（+10–15 个 Android 实例）**
> 用同一协议做少量 Android 实例，证明协议平台无关，化解"小众平台"攻击。
- 成本：整套 adb/gradle 工具链适配。备选方案：不做，把 HarmonyOS-only 翻转为"低污染 + 首个"卖点（M4），在 Discussion 给出协议移植路线图即可。

**Idea F — 构建能力评测（benchmark-of-builders，discuss_1 遗产）**
> 把管道各阶段作为 agent 能力探针，比较不同 backbone 的构建成功率。
- 作为 C 的一个 RQ 保留（换 backbone 跑构建阶段），不做头牌。

**Idea G — 因果见证复活（discuss_1 的 Causal Crash Certificate）**
> 每实例附 near-miss trace / 最小触发条件。
- 学术上最性感但工程成本最高；放 future work，或挑 5 个实例做 showcase。

---

## 5. 比较矩阵

| | novelty 持久度 | 证据在手程度 | 增量工作量 | 主要风险 | venue 匹配 |
|---|---|---|---|---|---|
| A 密封基准 | ★★★★（三面切割后仍空白） | ★★★★（协议已全量验证） | 中（扩样+harness+基线） | 扩样速度 | ISSTA/FSE/ICSE、NeurIPS D&B |
| B 全自动系统 | ★★（赛道拥挤且与事实矛盾） | ★（数字全是占位） | 大（管道端到端+100实例） | 可信度+周期 | ICSE/FSE，但审稿攻击面大 |
| **C 合体** | **★★★★** | **★★★★** | **中** | **扩样速度** | **ISSTA/FSE 主赛道** |
| D 抗衰变 | ★★★（作为节）| ★★★ | 小 | 单独成文太薄 | 并入 C |
| E Android 切片 | ★★ | ★ | 大 | 摊薄精力 | 可选 |
| F 构建能力 RQ | ★★ | ★★ | 小 | 弱化焦点 | 并入 C |
| G 因果见证 | ★★★★ | ★ | 很大 | 工期爆炸 | future work |

**推荐：C 为骨架（A 核心 + D/F 为 RQ + I3 三档输入为评测放大器），E 视时间可选，G 放 future work。**

---

## 6. 推荐路线的实现方案

### 6.1 论文骨架（工作名：CrashBench，学术命名已核实未被占用）

**标题方向**：*CrashBench: A Hermetic, Differentially-Verified Benchmark for GUI-Level Crash Reproduction on HarmonyOS*（"hermetic + differentially-verified + reproduction"三个词各切割一路竞品）

**RQ 设计**：
- RQ1（主评测）：SOTA agent 能否从 issue 复现已验证的鸿蒙崩溃？（差分判分的成功率、迭代数、耗时）
- RQ2（三档输入）：报告质量退化（full/stack-only/one-line）如何影响成功率？
- RQ3（协同构建）：执行门控下，agent 能自动化构建流程的哪些阶段、到什么程度？（真实日志测量：build 自修复率、mock 编写成功率、oracle 编写成功率）
- RQ4（生态实证）：什么阻塞新兴生态的基准构建？（43→4 漏斗 + 阻塞分类 + 假修复案例）
- RQ5（抗衰变）：实例在 SDK/模拟器更新后的重验存活率？（对照 AndroR2 的 5/90）

**与竞品的切割表**（related work 核心弹药）：

| | ArkEval | MobileDev-Bench | SWT-Bench 系 | SWE-Bench Mobile | Themis/AndroR2 | CrashBench |
|---|---|---|---|---|---|---|
| 任务 | issue→patch | issue→patch | issue→单元测试 | PRD→功能 | （数据集） | **issue→GUI 复现** |
| oracle | LLM 测试+投票 | F2P 单测 | F2P 单测 | diff 静检 | 人工/仅 buggy | **差分崩溃签名** |
| 环境 | 官方示例仓库 | 代码级 | 代码级 | 代码级 | 裸 APK+活服务器 | **密封（双HAP+mock+seed）** |
| 平台 | HarmonyOS | Android/RN/Flutter | Python→Java | iOS | Android | **HarmonyOS** |

### 6.2 分阶段计划（约 4 个月到可投稿）

**Phase 0 · 资产固化（2 周）**
- 统一 metadata schema（消除 24 字段变体）、合并 batch2 六样本、顶层 manifest；
- 隔离 WIP/反例样本（single-file 作为 boxed case study 保留）；
- 坐标点击 → dumpLayout 文本/ID 定位（材料已在每个样本里）；
- 复现环境文档化：模拟器镜像获取、hdc 版本、`10.0.2.2` 约定，目标是第三方一条命令重验现有 4 样本。

**Phase 1 · 扩样至 40–60（6–8 周，与 Phase 2 并行）**
- **挖掘面扩展（最大杠杆）**：目前只搜了 GitHub；鸿蒙应用的真实聚集地是 **Gitee / AtomGit / OpenHarmony TPC 三方库**，还有华为开发者论坛的崩溃帖——候选池可能扩大数倍；release note 挖掘法已被验证有效，优先复用；
- **解锁 blocked 候选**：一台 arm64 真机（自签调试证书装 HAP）+ API13 旧镜像，可解锁 20 个 blocked 里的 ABI/HSP/旧运行时三类；这同时解决 hard/very-hard 难度空缺；
- **崩溃类型多样化**：appfreeze（ANR，faultlogger 同样可判）、cppcrash（带 native 模块的 app）、跨库状态类——摆脱"全是 TypeError"的单一性；
- 维持验收口径不变（签名全命中 + 3/3 正负双向）。

**Phase 2 · 评测 harness + 基线（4–6 周）**
- Gym 风格接口：`reset()`（装 HAP + 起 mock + seed）、`step(uitest 原语)`、`oracle()`（faultlogger 差分 + 签名）；观测 = 截图 + dumpLayout + 任务卡（三档）；
- 基线三件套：① 一次性脚本生成（AdbGPT 风格 prompt）；② 执行反馈迭代 agent（自研，即 drift_paper_2 Repro Agent 的评测化身——**原路线的核心代码在这里复用**）；③ 现成 GUI agent 框架适配（hmdriver2 + VLM）；
- 人类专家上界（抽样 15–20 实例）。

**Phase 3 · 实验与写作（3–4 周）**
- 全量跑 RQ1-5；失败归因分类（导航失败/oracle 误判/环境问题）；
- 立即 arXiv 占位（ArkEval/MobileDev-Bench 都是 2026 年 2–3 月出现的，这个方向正在被填充）；
- 投稿目标：FSE 2027（截稿通常 9 月前后，紧）或 ISSTA 2027（通常 12 月前后，从容）——具体日期需核实。

### 6.3 风险与预案

| 风险 | 预案 |
|---|---|
| 扩样不达 40 | 三档输入使 30 实例 = 90 评测点；引用领域历史规模（75–102）；价值密度论证 |
| "为什么只有 HarmonyOS" | 低污染卖点 + 协议平台无关论证 + （可选）Android 切片 |
| "与 CrashTranslator/TreeMind 何异" | 它们是复现**工具**，是我们的**被评测对象**；差分 oracle 与密封环境它们都没有 |
| "与 ArkEval 何异" | 修复 vs 复现、代码级投票 oracle vs GUI 级差分 oracle、官方示例仓库 vs 真实生产应用；正面对比一节 |
| 审稿人质疑坐标点击脆弱 | Phase 0 已换 layout 定位；重验协议证明鲁棒性 |
| 三个 2026 竞品的 arXiv 号需复核 | 引用前逐一读原文（子代理已给出全部 URL） |

---

## 7. 立即行动清单（本周可做）

1. **精读三个近邻竞品原文**：ArkEval (2602.08866)、MobileDev-Bench (2603.24946)、SWE-Bench Mobile (2602.09540)——确认其任务定义细节，特别是 MobileDev-Bench 的 407 个 issue 里 crash 类占比；
2. **决策三个岔路**（见下节）；
3. Phase 0 资产固化可立刻开始（不依赖任何决策）；
4. 把 Windows 工作机上的 batch2 样本、builds/downloads 产物同步归档（当前 Mac 目录的指针全部悬空）。

## 8. 需要你拍板的决策点

- **D1 支点转移**：接受"从全自动系统转向密封基准 + 协同构建"吗？（本报告的核心建议）
- **D2 规模野心**：40–60 实例（4 个月）vs 坚持 100（周期翻倍）？
- **D3 真机投入**：是否购置/借用一台 arm64 鸿蒙真机解锁 blocked 候选与 hard 难度？
- **D4 Android 切片**：做不做？（我的倾向：不做，用低污染叙事替代）
- **D5 venue**：FSE 2027（紧）vs ISSTA 2027（从容）vs 先 NeurIPS D&B 2027？
