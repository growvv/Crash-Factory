# CrashBench 研究构想重组报告 v2（2026-07-06，决策后修订）

> v1 基于五路输入（3 版草稿、3 份讨论记录、batch3 资产盘点、2 路文献核查）完成研究构想重组；
> v2 增量：① 用户拍板 D1–D5；② 新增 batch_1/batch_2 两批样本的完整盘点（资产规模 4 → **20**）；③ FSE 2027 截稿倒排计划。

---

## 0. 决策记录（2026-07-06 拍板）

| 决策点 | 结论 | 派生影响 |
|---|---|---|
| **D1 支点转移** | ✅ 接受：从"全自动构建系统"转向"密封差分基准为主 + 执行门控构建为辅" | drift_paper_2 的 Build/Repro agent 设计降级为贡献 2 与 RQ3 |
| **D2 规模** | 管道产能自述 **1000 条/天**（此前慢是实验期出错重试）→ 规模野心上调 | 产能不再是瓶颈，**候选池与验证口径成为新瓶颈**（见 §2.3）：现有漏斗 413 候选→10 样本 ≈ 2.4%，要出 100+ 验证样本需要 4000+ 候选，挖掘面必须扩出 GitHub |
| **D3 设备** | ✅ 真机 + 模拟器都会有 | 解锁 blocked 候选三大类（arm64-only HAP、ReaderKit HSP 缺失、API13 旧运行时）≈ 20 个存量候选；同时解决 hard/very-hard 难度空缺 |
| **D4 Android 切片** | ❌ 不做 | 用"低污染 + 首个 + 协议平台无关论证"替代；Discussion 给移植路线图 |
| **D5 Venue** | **FSE 2027**（深圳，2027-07-12~16） | **截稿 2026-10-02 AoE**（另一源记 10-09，按 10-02 规划）；双盲；正文 ≤18 页 + 4 页参考文献；通知 2027-03-31。**距今 ~12.5 周，计划按 12 周倒排**（§6） |

---

## 1. 一页纸结论（v2 更新）

**资产现实（三批合并）**：20 个 buggy/fixed 双向验证样本（batch3 4 + batch_1 6 + batch_2 10）+ 2 WIP。崩溃类型 jscrash 17（TypeError 14）+ cppcrash 3（SIGSEGV 2 / SIGABRT 1，含一个真竞态悬空指针）；对象 app 级 10（8 个 app）+ 库级 10（7 个库，RNOH 生态占 6）。方法论（faultlogger 差分 + 签名子串全命中 + 正反双向）三批一致，**但验收口径、metadata schema、样本效度分层存在系统性分叉，必须先固化再扩产**（§2.2）。

**文献格局（2026-07 核实，不变）**："移动端 GUI 级崩溃复现基准 + buggy/fixed 差分自动 oracle + HarmonyOS"三点叠加空白，novelty 成立；三面近邻（ArkEval 2602.08866、MobileDev-Bench 2603.24946、SWE-Bench Mobile 2602.09540）均为 2026 年 2–3 月工作，窗口收窄，**9 月中旬先挂 arXiv 占位**。

**路线（D1 已锁定）**：论文 = ① 密封差分基准（主）+ ② 高吞吐执行门控构建管道（辅，如实报告吞吐与转化率）+ ③ 新兴生态构建阻力实证（漏斗 + 假修复案例）。目标 FSE 2027（2026-10-02 截稿）。

---

## 2. 资产真实规模与口径问题（三批合并）

### 2.1 关键数字

- **验证样本 20**：全部有 buggy.hap + fixed.hap + crash_stack + script/check/check_fixed + metadata + README + 正反向 faultlogger 证据；
- **崩溃分布**：jscrash 85%（TypeError 占 70%——同质化是最大偏科）、cppcrash 15%、appfreeze 0；
- **效度分层**：高可信 16（真实 app 或上游 demo/tester 真实挂载）+ **synthetic harness 4**（batch_2 的 lottie/blob/webview×2：把出错代码路径逐行复制进最小 app，无真实 RN 运行时——论文中必须单列一档或降级）；
- **输入溯源**：12/20 有真实 issue（batch_2 10/10、batch_1 2/6、batch3 0/4）；其余 8 个从 fix commit/release note 反推——**影响任务输入设计**（见 §4 I9）；
- **mock 依赖**：5/20 需本地确定性 mock（均内嵌自启动 + 健康检查）；
- **环境**：三批统一 HarmonyOS 6.0.0.48 / API 20 / x86_64 模拟器。

### 2.2 冲刺前必须修的口径分叉（P0）

1. **验收轮次不一致**：batch3 buggy 侧 3/3 轮，batch_1/2 工具实际只跑 **1 轮**（batch_2 甚至只查最新一条 fault）；fixed 侧 batch3/batch_1 3 轮、batch_2 6 轮（libpag 25 轮）。→ 统一为 buggy 3/3 + fixed ≥3，**16 个旧样本全部复跑**；
2. **metadata schema 四种变体**（batch3 40–45 键 / batch_1 32–37 / batch_2 28–34 / manifest 16 键索引）→ 以 batch3 为基座，合并 batch_2 的 `fixed_package`/`fixed_negative_signatures`，补齐 quality/trigger_difficulty/validation_rounds；
3. **目录与 dataset 命名错位**（`batch_1/` 目录装的是 "batch2" 数据集，无后缀目录是 "batch3"，`batch_2/` 是 "themis-extension"）→ 统一顶层 manifest 重编号；
4. **弱证据链 2 例**（HPRichText-#44、libpag-#2418 无 fix_commit/fix_pr，仅版本 diff 佐证）→ 补溯源或标记证据等级；
5. **两件资产未随交付**：Windows 机上的 worklog（含跳过候选记录，漏斗统计需要它）与 `repos/HarmonyOS-Haps` 清单库 → 同步归档。

### 2.3 D2 之后的真瓶颈：候选池

管道产能 1000 条/天 ≠ 1000 验证样本/天：现有漏斗 **413 候选 → 10 验收 ≈ 2.4%**，且挖掘面目前 **GitHub-only**（脚本 grep 证实无 Gitee/ohpm 接口）。要 100+ 样本需要 ~4000+ 候选，路径：
- **挖掘面扩展**：Gitee / AtomGit / OpenHarmony TPC 三方库 / ohpm 包 issue / 华为开发者论坛崩溃帖——鸿蒙应用真实聚集地，候选池可扩数倍；
- **真机解锁（D3）**：存量 20 个 blocked 候选中 ABI/HSP/旧运行时三类直接解锁；
- **RNOH 组织纵深**：batch_2 证明 react-native-oh-library 是高产矿脉（33 条候选出 4 样本），同类还有 flutter-ohos、Taro-harmony 等移植生态；
- **release note 挖掘法**（batch_1 验证有效：6 样本中 4 个无 issue、靠 release/commit 反推）规模化。

---

## 3. 关键 Motivations（M1–M5，证据齐备）

- **M1 复现是杠杆能力，移动端无现代基准**：reproduce-before-fix 已内化进主流 scaffold（Agentless/AutoCodeRover/Confucius/InfCode）；Google BRT Agent（FSE 2025）证明复现测试使 APR 多修 30% bug。SWT-Bench 谱系只覆盖 Python 单测形态。
- **M2 现有移动崩溃数据集系统性腐烂且不可自动判分**：TreeMind 实测 AndroR2 90 个 APK 只有 5 个能装；ReCDroid 要 Ubuntu 16.04 + Android 5.x；ReBL 靠人工复检；老数据集大概率已进训练语料。2024–2026 所有新方法仍在这批 2021 年数据集的排列组合上评测。
- **M3 ground truth 必须来自执行差分**：OpenAI 弃用 SWE-bench Verified（不稳定实例 59.4% 有实质缺陷）；UTBoost 再补 345 个误判；judge 不可靠是内生的（JudgeBench/RAND）。**本证**：我们的差分门控抓到 harmshelf-single-file 假修复（fixed 版同路径 3/3 仍崩，上游不知情）。
- **M4 HarmonyOS = 高价值 + 零基准 + 低污染三重窗口**：HarmonyOS 6 终端 7000 万+、应用市场 40 万+（HDC 2026-06）；学术侧零复现工作零崩溃基准（CSUR 路线图："almost no contribution"）；样本足够新天然抗污染。
- **M5 构建叙事 = 高吞吐 + 执行门控 + 如实转化率**：产能 1000 条/天（D2）说明"agent 执行"环节已不是瓶颈；诚实呈现为"执行门控的管道：agent 做挖掘/构建/mock/验证，差分门控裁决，人做仲裁"，报告分阶段自动化率与 2.4% → 提升后的候选转化率，这比"全自动"更可信也更难被攻击。

## 4. 核心 Insights（I1–I6 承 v1，新增 I7–I9）

- **I1 差分 oracle 是唯一硬通货**：`Crash(v1,s)^3 ∧ ¬Crash(v2,s)^3 ∧ SignatureMatch` 同时给出 ground truth 确定性、自动判分、可再验证性。全文围绕这一个原语。
- **I2 基准实例 = 密封可复现世界**：双 HAP + seed + 确定性 mock（崩溃条件编码在 payload、固定时间戳）+ 签名 oracle + 分档任务卡。是对 M2 的结构性解法。
- **I3 三档输入退化，一鱼三吃**：full issue / stack-only / one-line；60 实例 → 180 评测点。
- **I4 漏斗即实证贡献**：候选→阻塞→验收的分类数据是首份新兴移动生态基准构建阻力实证。
- **I5 规模锚定价值密度**：领域历史规模 50–102；我们单实例资产密度数倍于 AndroR2。
- **I6 "构建即评测"保留为 RQ 不做头牌**。
- **I7（新）RNOH 移植缺陷是独有 bug 类**：库级 10 样本中 6 个来自 React Native→HarmonyOS 移植层（含 2 个 native SIGSEGV、1 个异步竞态悬空指针）。"跨生态移植缺陷"在 Android 基准中**不可能存在**，是分布差异化的实料——比草稿里虚构的"分布式 IPC / 原子服务"分类学诚实得多，且已有数据支撑。
- **I8（新）效度分层制**：real-app（10）/ upstream-demo-mount（6）/ synthetic-harness（4）三档明示。harness 档要么降级为附录，要么作为"受控最小复现"单独立类——审稿人一定会问，先自己分层比被挑出来强。
- **I9（新）stack-only 是唯一全覆盖输入档**：8/20 样本无真实 issue，但 20/20 都有 crash_stack.txt。因此评测的**通用主档 = crash stack**（客观、全覆盖、且正好对齐 CrashTranslator 的"仅栈复现"设定）；full-issue 档只在 12 个有 issue 的样本上评；one-line 档可从两者派生。输入异质性反而被三档设计自然吸收。

## 5. 论文骨架（D1 锁定后）

**工作名**：CrashBench（学术命名已核实未占用）。
**标题方向**：*CrashBench: A Hermetic, Differentially-Verified Benchmark for GUI-Level Crash Reproduction on HarmonyOS*。

**贡献三件套**：
1. **基准与协议**：N（目标 ≥60，冻结线 50）个密封差分验证实例，三档输入、三档效度、jscrash/cppcrash/appfreeze 覆盖，机器判分 harness；
2. **构建管道**：高吞吐执行门控管道（挖掘→构建→触发→差分验证），报告吞吐、分阶段自动化率、候选转化率；
3. **实证发现**：生态阻力漏斗分类 + 假修复案例 + 数据集衰变对照（AndroR2 5/90 vs 我们的重验存活率）。

**RQ**：
- RQ1 主评测：SOTA agent 从 crash stack（主档）复现验证崩溃的成功率/迭代数/成本；
- RQ2 输入退化：full-issue vs stack-only vs one-line 的成功率差；
- RQ3 构建：管道分阶段自动化率、吞吐、转化率（对比无门控/无迭代消融——复用 drift_paper_2 的 RQ 设计）;
- RQ4 生态实证：漏斗阻塞分类 + 假修复案例研究；
- RQ5 抗衰变：SDK/模拟器升级后的重验存活率。

**竞品切割表**（related work 三线作战）：

| | ArkEval | MobileDev-Bench | SWT-Bench 系 | Themis/AndroR2 | CrashBench |
|---|---|---|---|---|---|
| 任务 | issue→patch | issue→patch | issue→单测 | （数据集） | **报告→GUI 复现** |
| oracle | LLM 测试投票 | F2P 单测 | F2P 单测 | 人工/仅 buggy | **差分崩溃签名** |
| 环境 | 官方示例仓库 | 代码级 | 代码级 | 裸 APK+活服务器 | **密封（双HAP+mock+seed）** |
| 平台 | HarmonyOS | Android/RN/Flutter | Python→Java | Android | **HarmonyOS（含 RNOH 移植层）** |

## 6. FSE 2027 冲刺计划（12 周倒排，截稿 2026-10-02）

**W1–2（7/6–7/19）· P0 资产固化**
- §2.2 五项口径修复：统一 schema（batch3 基座）、16 旧样本按 buggy 3/3 复跑、目录/manifest 重编号、弱证据链补溯源、Windows 资产（worklog + HarmonyOS-Haps 清单）归档；
- 效度三档标注（I8）；坐标点击 → dumpLayout 定位改造；
- 第三方一条命令重验现有 20 样本的复现说明。

**W2–8（7/13–8/30）· 扩产冲刺（管道 + 真机）**
- 挖掘面扩展（Gitee/AtomGit/ohpm/论坛/RNOH 纵深）→ 候选池 ≥2000；
- 真机到位解锁 blocked 三类；
- 多样性定向：appfreeze（faultlogger 同样可判）、非 TypeError jscrash、更多 cppcrash、降低 RNOH 集中度；
- **8/30 冻结基准 v1.0**：≥60 验收（最低 50），冻结后新样本进 v1.1 不入论文主表。

**W4–10（7/27–9/13）· 评测 harness + 基线（与扩产并行）**
- Gym 接口：`reset()`（装 HAP+起 mock+seed）/ `step(uitest 原语)` / `oracle()`（faultlogger 差分+签名）；
- 基线：① 一次性生成（AdbGPT 风格）② 执行反馈迭代 agent（drift_paper_2 Repro Agent 评测化）③ hmdriver2+VLM 现成框架适配；
- 人类上界（抽 15–20 实例）。

**W9–12（8/31–10/2）· 实验 + 写作 + 占位**
- 冻结集上跑 RQ1–5，失败归因分类；
- **9/15 前挂 arXiv 占位**（ArkEval/MobileDev-Bench 都是 2–3 月刚出现，方向正被填充）；
- 双盲合规检查（HAP 签名、GitHub 链接匿名化）、内审两轮，10/2 提交。

**并行度依据**：扩产（Windows 机 + 管道 + 真机）与 harness 开发（Mac/评测机）人力与设备解耦；冻结机制保证评测不被扩产拖尾。

## 7. 风险与预案（v2 更新）

| 风险 | 预案 |
|---|---|
| 12 周太紧，扩产与评测互相挤压 | 冻结线 50 保底（仍是 Android 前辈同量级 + 密度更高）；三档输入放大评测点；RQ5 重验实验成本极低可后置 |
| 16 个旧样本 3/3 复跑不过 | 复跑失败的样本降档为 flaky 类或剔除——这本身是"稳定性门控有效"的证据，写进 RQ4 |
| synthetic harness 4 样本被审稿人质疑 | I8 分层明示 + 主表只计高可信 16 + harness 单列；来得及就用上游 demo 重做 |
| 1000/天产能宣称与 2.4% 转化率的落差 | 论文只报告实测吞吐与转化率曲线，产能作为系统属性不作为 claim |
| "为什么只有 HarmonyOS" | 低污染卖点 + 协议平台无关论证 + RNOH 移植缺陷类（Android 上不存在的分布）|
| "与 CrashTranslator/TreeMind 何异" | 它们是复现工具 = 我们的被评测对象；stack-only 主档正好对齐其设定，可直接对比 |
| "与 ArkEval 何异" | 修复 vs 复现、投票 oracle vs 差分 oracle、示例仓库 vs 真实生产应用；正面对比一节 |
| FSE 双盲下的数据集发布 | 匿名化 Zenodo/匿名 GitHub org；HAP 内包名脱敏检查 |
| 2026 竞品 arXiv 号待复核 | 引用前逐一读原文（URL 已备）；本周精读三近邻 |

## 8. 本周行动清单

1. **启动 P0 资产固化**（§2.2 五项，不依赖任何外部输入）；
2. **同步 Windows 资产**：worklog（漏斗统计依赖它）+ HarmonyOS-Haps 清单库 + batch 产物；
3. **精读三近邻原文**：ArkEval（2602.08866）、MobileDev-Bench（2603.24946，统计其 crash 类 issue 占比）、SWE-Bench Mobile（2602.09540）；
4. **挖掘面扩展第一步**：跑通 Gitee API 版 wide_issue_search（现脚本 gh CLI 逻辑可平移）；
5. **真机采购/借用落实**（W3 前到位，否则 blocked 解锁顺延）。
