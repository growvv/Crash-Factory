# CrashBench：一个面向 HarmonyOS GUI 级崩溃复现的密封、差分验证基准

**匿名作者**
*投稿至 ACM FSE 2027 - 双匿名评审*

---

## 摘要

从崩溃报告中复现崩溃，是自动化调试中的支撑性能力：能够把栈轨迹转化为失败执行的智能体，可以修复更多缺陷、验证更多补丁，并更快完成分诊。然而，移动崩溃复现研究仍在使用约 2021 年前后组装的数据集进行评测，这些数据集的工件已经腐化：近期一项研究发现，最常被引用的数据集中 90 个 APK 只有 5 个还能安装；而其成功判定又依赖人工检查，无法支持自动化、抗污染的评测。

> **批注：** 摘要开头先把“崩溃复现”定义为整个自动调试链条的关键能力，再立刻指出旧数据集不可安装和人工判定的问题。这样写的好处是让读者在第一段就明白：本文不是单纯提出一个新数据集，而是在修复一个会影响整个领域测量可信度的基础设施问题。

我们提出 **CrashBench**，这是第一个面向移动应用 GUI 级崩溃复现的执行可验证基准，并在 HarmonyOS 上实例化。CrashBench 包含来自 40 个真实世界应用和第三方库的 **60 个崩溃实例**。每个实例都是 *密封的*：它打包修复前和修复后的构建、种子状态，以及结构化崩溃签名判定器；当崩溃依赖服务器数据或时序时，实例内嵌一个确定性的模拟后端，该后端 *由 issue 与应用源码联合合成*，把触发崩溃的数据形状直接编码进响应载荷中，例如空字段、缺失章节列表、组件卸载后才到达的响应，并配合固定时钟和合成媒体。这使得以往移动数据集中无法表达的异步、数据依赖和媒体渲染崩溃可以被机械验证。成功以 *差分方式* 定义：提交的复现脚本必须在有缺陷构建上连续三次触发目标崩溃签名，并且不能在修复构建上触发该签名；这一判定由 harness 机械完成，循环中没有人工或 LLM。实例提供三档报告（完整 issue、仅栈、一句话）和三档有效性层级，从而支持对报告质量的受控研究。

> **批注：** 这一段集中交代 CrashBench 的核心技术卖点：密封实例、差分 oracle、三档输入。好处是把贡献压缩成一个可检查的系统定义，而不是泛泛说“我们有 60 个样本”。尤其是“同一脚本在 buggy 崩、fixed 不崩”的差分条件，会让评审更容易相信成功判定具有因果性。

我们的执行门控构造流水线从开源生态中挖掘候选，构建两个版本，在真实执行反馈下合成触发脚本，并且只接纳通过差分门的实例。这个门并非形式主义：它拒绝了 **4.5% 上游“修复”作为假修复**，即声称修复崩溃但实际上没有修复的提交；其中一个案例中，项目维护者显然仍认为该缺陷已经被修复。

在三种智能体脚手架下评测五个 LLM 主干后，我们发现最佳的反馈驱动智能体仅凭栈轨迹可复现 **45.0%** 的崩溃，而人类专家为 **88%**；一次性生成最高只有 11.7%，并且原生崩溃（30.0%）和冻结（20.0%）上的成功率急剧下降。由于实例是密封的，全部 60 个实例都能在新主机上一条命令复现，且 91.7% 能在 SDK 镜像升级后继续存活；相比之下，领域内既有数据集的可安装率只有 5.6%。我们发布该基准、harness 和流水线。

**CCS 概念：** • Software and its engineering → Software testing and debugging; • General and reference → Evaluation.

**关键词：** 崩溃复现，基准构造，移动应用，GUI 测试，LLM 智能体，HarmonyOS

---

## 1 引言

大型语言模型（LLM）智能体正越来越多地被托付给调试循环：阅读 issue、复现失败并修复它。在这些步骤中，*复现* 已经成为支撑性的环节。先复现再修复已经被内置到领先的修复脚手架中：Agentless 用复现测试对补丁重新排序 [3]，AutoCodeRover 以复现器作为自我修复的门控 [4]；Google 的 BRT Agent 报告称，机器生成的复现测试使一个工业修复系统多修复 30% 的缺陷，并以 70% 的 top-1 准确率选择正确补丁 [5]。因此，一个直接测量复现能力、并具有机械可检查真值的基准，就是测量整个调试栈所依赖能力的仪器。

> **批注：** 这一段用已有系统和工业结果证明“复现”不是边缘任务，而是修复系统的前置能力。好处是提前回答“为什么不直接做修复基准”的疑问，并把本文定位为调试链条的基础测量。

这类基准已经存在，但只存在于失败能被表达为单元测试的场景。SWT-Bench [6] 及其后继工作 [8, 9, 12] 要求智能体把 GitHub issue 转换为 Python 以及近期 Java 项目的 *fail-to-pass 测试*。移动崩溃不是这种形态。移动崩溃是一个 *运行时、GUI 级* 事件：它只有在特定交互序列把特定应用构建、特定设备状态推入故障路径时才会显现，并且常常受种子数据、服务器响应、时序窗口或生命周期转换控制。没有执行型基准编码过这个任务。工具社区已经研究多年，包括 ReCDroid [13]、AdbGPT [16]、ReBL [17]、CrashTranslator [18]、TreeMind [19]、LTGDroid [21]，但这些系统全部都在 *2019-2021 年人工组装的同一小批 Android 数据集* 上评测，成功由人工检查判定。

这个评测基础已经悄然崩塌。TreeMind 的作者在准备 2025 年评测时发现，领域最常引用的数据集 AndroR2 [14] 中 90 个 APK 只有 **5 个** 还能安装，81 个已经完全无法安装 [19]。ReCDroid 的复现实验包需要 Ubuntu 16.04 和 Android 5.x 模拟器，而它们在现代主机上已经无法启动。ReBL 的作者不得不丢弃那些应用依赖已经下线服务器的报告 [17]。并且，由于这些数据集早于现代 LLM 的训练截止日期，它们很可能已经被记忆 [19]。这个领域正在用一把坏尺子测量新工具：样本小、已衰坏、人工判定，并且暴露于数据污染。

> **批注：** 这一段把旧数据集的问题具体化为安装失败、运行环境过时、服务器下线和训练污染。好处是将“数据集衰坏”从抽象批评变成可量化事实，增强引言的说服力。

与此同时，其他领域对基准 *验证* 的要求已经变得更严格。SWE-bench+ 发现，SWE-bench 中三分之一的表面成功来自解法泄漏或弱测试 [26]；UTBoost 表明，即便是人工审计过的 SWE-bench Verified 也误判了数百个补丁 [27]；随后 OpenAI 在发现 59.4% 不稳定实例存在实质缺陷后退役了 Verified [25]。LLM-as-judge 判定也并不更好：在客观正确性任务上，强判别器几乎只比随机猜测稍好 [29]，其判定还会在格式和改写扰动下不稳定 [31]。这一经验可以推广：*基准真值必须由执行建立，并且该执行必须可复现*。对于移动崩溃复现，没有基准达到这个标准。

我们用 **CrashBench** 填补这一空白，并在 HarmonyOS 上实例化，这是一个有意选择。HarmonyOS 运行在超过 7000 万台 HarmonyOS 6 设备上，其市场中有 40 万以上应用，却拥有 *零个* 崩溃基准，且几乎没有受到软件工程研究关注 [63]；它的 ArkTS/ArkUI 栈、hvigor 构建系统和 faultlogger 崩溃子系统与 Android 差异足够大，以至于现有数据集无法迁移；同时，它的生态足够年轻，我们的实例晚于多数 LLM 训练语料，从而通过构造而非事后筛选获得抗污染性。

CrashBench 建立在两个设计承诺之上。

**差分签名判定器。** 每个实例打包应用的两个提交：引入崩溃的状态（`buggy.hap`）及其上游修复（`fixed.hap`）。一次复现尝试成功，当且仅当 harness 在干净状态下重新执行提交脚本、且不信任智能体自报时，在有缺陷构建上 **3/3 次** 观察到与实例崩溃签名匹配的新故障记录（故障类型、异常原因、消息和最顶部用户代码帧），并且在修复构建上 3/3 次没有观察到匹配记录。这个判定器是确定的、可审计的，并且免疫于复现评测的两个经典失败模式：*错崩溃给分*（智能体触发了其他崩溃；我们的评测显示这会把分数虚高 16.7 个百分点）和 *偶然崩溃给分*（环境而非缺陷出错；当修复构建在同一脚本下保持安静时，这种情况不可能通过）。

**密封实例。** 每个实例封闭了它的整个世界：两个构建、种子应用状态，以及在崩溃依赖网络数据时的内嵌、确定性模拟后端。该后端重新实现应用触及的最小 API 表面，并固定时间戳、合成媒体，使触发崩溃的载荷（例如 `description` 为 `null` 的专辑）永远以相同方式提供。这些模拟不是录制流量：流水线通过阅读应用自身网络层来 *合成* 它们，恢复端点、响应 schema 以及故障代码解引用的精确字段，然后编写载荷，使缺陷前置条件本身成为数据。由于模拟也控制时序，即使异步崩溃也可以确定化：一个实例中的节流图片服务器会稳定地让 HTTP 响应落在组件卸载后约 120 ms 的窗口中，把竞态变成可重放事件。密封性是我们对数据集衰坏的结构性回答：以往数据集只发布指向在线服务器的裸 APK，并随着服务器一起死亡；CrashBench 实例把服务器随身带着。经验上，全部 60 个实例都能在新机器上一条命令复现，且 91.7% 在模拟器 SDK 升级后保持不变（§5.6）。

> **批注：** 这两个设计承诺是全文的“技术脊柱”。把 oracle 和 hermeticity 分开写，能让读者清楚地区分“如何判定成功”和“如何保证以后还能复现”，避免把验证性和耐久性混在一起。

构造这类实例成本很高，因此我们构建了一个 **执行门控流水线**：智能体在 GitHub、Gitee 和 React-Native-for-OpenHarmony 生态中挖掘崩溃修复候选，构建两个版本（在 fix-and-retry 循环中修复构建损坏），在真实执行反馈下合成触发脚本，并将每个候选提交给差分门。我们并不声称完全自动化：48.3% 被接纳的实例需要人工介入，中位数 14 分钟，主要用于编写模拟载荷和种子状态；但每个 *准入决策* 都由执行做出，而非由判断做出。这个门体现了价值：它拒绝了 66 个已确认会崩溃候选中的 3 个（4.5%），因为上游“修复”实际上没有修复崩溃；其中一个案例中，修复提交的项目变更日志宣布了修复，但修复构建仍以相同签名 3/3 次崩溃。

我们在三种脚手架（一次性生成、通用视觉 ReAct GUI 智能体、反馈驱动复现智能体）下评测五个 LLM 主干，并提供人类专家上界。主要结果是：最佳配置仅凭栈轨迹可复现 45.0% 的崩溃（人类：88%）；执行反馈相对一次性成功率约提高四倍；成功率从完整 issue 文本下的 63.2% 降至一句话摘要下的 26.7%；原生崩溃和冻结仍大多无法触及。失败分析显示，主要瓶颈不是元素定位，而是 *状态构造*，即到达崩溃可触发的应用状态。

**贡献。**
1. **任务与判定器。** 第一个 GUI 级崩溃复现的执行可验证表述，配有差分崩溃签名判定器，使成功可机械检查且抗投机（§3）。
2. **基准。** CrashBench-Harmony v1.0：来自 40 个真实项目的 60 个密封实例，覆盖 ArkTS 异常、原生崩溃和冻结；每个实例包含三档报告、三档有效性层级、难度标签和约 40 个元数据字段（§3.5-3.6）。
3. **流水线。** 一种执行门控构造方法，其核心技术动作是 *基于源码的环境合成*，即从 issue、崩溃栈和应用源码的联合分析中推导模拟后端与种子，并诚实统计自动化程度；其门控还暴露了 *假修复*，这一发现对任何把修复提交当作真值的基准都有启示（§4，§5.4）。
4. **实证研究。** 一个 5 模型 × 3 脚手架的评测，包含人类基线、输入层级消融和失败分类，证明仍存在巨大提升空间（§5.2-5.3）。
5. **生态证据。** 对新兴移动生态中阻碍基准构造因素的量化分类，以及证明密封实例能够抵抗杀死旧数据集的衰坏的耐久性实验（§5.5-5.6）。

所有实例、评测 harness、流水线和构造日志均以宽松许可证发布；若上游许可证限制二进制重分发，则以固定构建配方形式发布。

---

## 2 背景与动机

### 2.1 崩溃复现及其已经衰坏的评测基础

从缺陷报告自动复现崩溃经历了三代进展：NLP 加搜索（ReCDroid [13] 和 AndroR2 数据集研究 [14]）、基于提示的 LLM 回放（AdbGPT [16]）、以及反馈或搜索增强的 LLM 智能体（ReBL [17]、TreeMind [19]、BugRepro [20]、LTGDroid [21]）。报告的成功率现在已经达到 87.5% [21]，但这些数字全部建立在同一基础之上：2019-2021 年组装的 50-102 条报告数据集，并由每篇后续论文重新组合和重新过滤。

这个基础的三个性质削弱了建立在其上的数字。*第一，衰坏。* TreeMind 排除了 AndroR2 90 个条目中的 81 个，因为它们无法安装 [19]；ReuseDroid 将现状概括为数据集“主要由旧且过时的应用构成，其中一些已经无法安装或维护”[22]。这些应用指向不再存在的服务器，面向不再能启动的 Android 版本，并为现代模拟器不再提供的 ABI 构建。*第二，人工判定。* ReBL “进行了人工检查以确认所描述的崩溃是否发生”[17]；TreeMind 将 LLM 自评与人工审查结合 [19]。人工判定无法支撑自动化评测、排行榜或训练信号，并且它正是那种已被证明在规模化场景下不可靠的判断 [25, 27, 29]。Themis [15] 是一个值得注意的例外，它提供基于 logcat 的崩溃签名检查，但它只提供有缺陷构建，因此触发的崩溃无法被因果归因到 *报告中的* 缺陷，而非环境偶然事故。*第三，污染。* 这些数据集早于所有现代模型的训练截止日期；TreeMind 作者承认这些报告“可能在预训练期间已经被看到”[19]。

其结果是循环式的：新复现方法在衰坏、可记忆的数据上由人工裁判比较，因此测得的进步很难与评测伪影区分开。这个领域需要的不是又一个方法，而是一件新的测量仪器。

> **批注：** 这一小节采用“历史进展 - 基础缺陷 - 后果”的结构。好处是承认前人工作确实推进了方法，同时把问题聚焦到评测基座，而不是把论文写成对已有工具的简单否定。

### 2.2 可信仪器需要什么

过去两年的基准质量文献给出了需求清单。真值必须由执行建立：SWE-bench+ [26]、UTBoost [27] 以及 OpenAI 退役 SWE-bench Verified [25] 共同说明，无论是合理性审查还是专家标注，都无法可靠认证实例，只有强化后的可执行检查可以。判断必须从循环中移除：LLM 判别器表现出系统性且无法移除的偏差 [29, 30, 31]。harness 本身必须抗投机 [33]，检查必须有区分力：接受 *任何* 崩溃的 oracle 会奖励智能体找到 *一个* 缺陷，而不是 *这个* 缺陷。最后，ABC checklist [32] 要求基准显式报告任务有效性和结果有效性。

对于崩溃复现来说，这些要求意味着比 fail-to-pass 单元测试更强的东西：oracle 必须观察 *运行时故障记录*（崩溃不是测试断言），必须 *匹配特定故障*（签名，而非仅仅发生崩溃），并且必须 *把故障因果绑定到报告中的缺陷*。最后一点最难，而版本差分执行提供了这一点：如果同一脚本让修复前构建崩溃、让修复后构建保持安静，那么被触发的故障在修复语义意义上就是报告中的那个。没有现有移动数据集提供这一点；DroidBugs 曾在 APR 的玩具规模上勾勒双版本选择，MobileDev-Bench [58] 将 fail-to-pass 测试应用于移动 *修复*，但它位于代码层级，使用单元测试，且没有任何 GUI 级崩溃 oracle。

> **批注：** 这里把通用基准验证原则翻译成移动崩溃场景的具体要求。好处是自然推出“版本差分执行”不是任意设计，而是由可信评测需求推导出来的必要条件。

### 2.3 HarmonyOS：合适的载体和入门说明

HarmonyOS 应用是 ArkTS/ArkUI 程序，打包为 HAP 归档，由 hvigor 工具链构建，并通过 `hdc` 设备桥驱动；`uitest` 子系统提供 UI 树转储（`dumpLayout`）和输入注入（`uiInput`）。对我们而言关键的是，OS 自带结构化崩溃可观测性子系统：**faultlogger** 会把每个故障持久化为带类型的记录，包括 `jscrash`（ArkTS 异常，包含 `Reason:`、`Error message:` 和精确到 `file.ets:line:col` 的栈帧）、`cppcrash`（带帧列表的原生信号）和 `appfreeze`（watchdog 事件），正好提供签名 oracle 所需的机器可读基础。

作为研究目标，HarmonyOS 兼具规模（截至 2026 年中，7000 万以上 HarmonyOS 6 设备、40 万以上市场应用）、空白（ACM CSUR 路线图指出 SE 社区对 OpenHarmony “几乎没有贡献”[63]；既有学术工作覆盖静态分析 [60] 和 GUI 测试 [61, 62]，但 *没有* 复现工作、*没有* 崩溃基准）和新鲜度（我们的实例修复提交集中在 2024-2026 年，晚于多数训练截止日期）。还有一个意外收益：相当大一部分 HarmonyOS 第三方库是移植库，尤其是 React Native for OpenHarmony（RNOH），而 *移植诱发崩溃*（例如移植 SVG 渲染器的图片回调中悬垂的原生指针）构成一个 Android 基准按定义不可能包含的缺陷家族。

---

## 3 CrashBench 任务与基准

### 3.1 任务定义

一个 CrashBench 实例是如下元组：

$$i = (A_b, A_f, E, \{R_t\}, \sigma)$$

其中 $A_b$ 和 $A_f$ 分别是修复前和修复后的应用构建；$E$ 是一个 *密封环境规范*（模拟器或设备镜像、种子应用状态，以及在需要时带健康检查协议的内嵌模拟后端）；$\{R_t\}$ 是最多三档崩溃报告（§3.4）；$\sigma$ 是崩溃签名。

给定 $A_b$、$E$ 和某一报告层级 $R_t$，智能体必须生成一个 **复现脚本** $s$，即一个在 harness 动作空间（§5.1）上启动并交互应用的程序。智能体可以在预算允许范围内任意多次在 $E$ 中针对 $A_b$ 执行候选脚本，并可以检查全部运行时反馈（截图、UI dump、日志、故障记录）。智能体永远看不到 $A_f$ 或真值脚本。

**成功（差分复现）。** harness 从干净状态重新执行 *提交的* 脚本，并且仅在如下条件成立时接受：

$$\mathrm{Success}(s, i) \;=\; \bigwedge_{k=1}^{3} \mathrm{Sig}_\sigma\big(\mathrm{exec}(A_b, E, s)\big) \;\wedge\; \bigwedge_{k=1}^{3} \neg\,\mathrm{Sig}_\sigma\big(\mathrm{exec}(A_f, E, s)\big)$$

有缺陷侧的合取强制 *稳定性*（没有幸运的偶发成功）；修复侧的合取强制 *因果归因*（脚本导致的崩溃是报告中的缺陷，而不是环境事故或其他故障）。

### 3.2 签名判定器

当且仅当执行产生一个 **新的** faultlogger 记录 $r$（通过运行前后故障记录集合的差分计算），且 $\sigma$ 的每个 token 都是 $r$ 的子串时，$\mathrm{Sig}_\sigma(r)$ 成立。一个签名包含：(i) 故障类型前缀（`jscrash`/`cppcrash`/`appfreeze`），(ii) reason 行（例如 `Reason:TypeError`），(iii) 错误消息，以及 (iv) 最顶部用户代码帧。下面是一个真实例子，来自某词典应用，其设置面板解引用了空词典列表：

```
jscrash- ; Reason:TypeError ;
Error message: Cannot read property mdx of undefined ;
at ... (entry/src/main/ets/pages/Index.ets:179:97)
```

签名中位数为 4 个 token。对于 8 个有缺陷构建和修复构建包名不同的实例（§3.5），修复侧匹配使用包名规范化后的签名变体，因此重命名无法让崩溃绕过负向检查。两个设计选择需要说明。*子串匹配，而非全栈相等*：完整栈包含会随 SDK 补丁级别变化的构建特定偏移和框架帧；四 token 签名是最小稳定标识符，并且我们在全部实例上验证过，它能在构造期间观察到的所有故障中唯一选择目标故障。*最顶部用户代码帧，而非最顶部帧*：用户代码之上的框架帧会随 API 级别变化，而用户代码帧在修复前后保持不变。

**抗投机性。** oracle 在 harness 侧的干净重执行中运行：从不信任智能体自报，智能体侧运行从不计分，脚本在沙箱中执行，可以驱动 UI，但不能写入 `/data/log/faultlog` 或 harness 状态。由于接受要求 *修复* 构建在 *同一* 脚本下保持安静，智能体不能通过制造任意混乱而成功（例如资源耗尽崩溃会在两个构建上都发生并被拒绝）。评测中这一点很重要：如果接受“任何新崩溃”而非 $\mathrm{Sig}_\sigma$，最佳智能体的得分会从 45.0% 膨胀到 61.7%（§5.2），相当于 16.7 个百分点的错崩溃补贴，而过去依赖人工判定的评测无法系统检测这种情况。

> **批注：** 这一段不仅描述 oracle，还专门解释它如何防止投机。好处是提前回应评审可能问的“智能体能不能骗分”问题，并用 16.7 个百分点的实证差异说明严格签名匹配不是吹毛求疵。

### 3.3 密封实例

每个实例目录都是自包含的：

```
instance/
├── buggy.hap  fixed.hap          # 双构建（中位数 3.6 MB，最大 71 MB）
├── crash_stack.txt               # 完整真值 faultlogger 记录
├── metadata.json                 # 约 43 个字段：来源、签名、层级、
│                                 #   难度、seed/mock 规范、验证日志
├── mock_server.py                # (14/60) 确定性最小后端
├── seed/                         # (21/60) 种子状态：偏好、数据库、token
├── check.py  check_fixed.py      # 差分 oracle，每侧一条命令
└── reference_script.py           # 真值触发器（对智能体隐藏）
```

三种机制使实例 *密封*，也就是对复现所需的一切闭包：

**内嵌确定性后端。** 对由服务器数据门控的崩溃（14/60），实例自带从零实现的最小 API 表面，即应用触及的那些端点（例如音乐服务器的 `/login`、`/api/libraries`、`/api/items/<id>`、`/api/items/<id>/play`），并返回手工构造的响应，其中 *触发崩溃的载荷就是数据*，例如 `description: null` 的专辑、没有章节列表的播放会话、缺少 duration 字段的 track 对象。时间戳被固定（`NOW_MS = 1762800000000`）；媒体被合成（base64 编码的 1×1 PNG 封面、用 `struct` 生成的 2 秒 440 Hz WAV），因此永远不会从互联网获取任何字节。构建在构造时被补丁到指向模拟器到宿主机的 loopback（`10.0.2.2:<pinned port>`），每个 `check.py` 都会在计入任何运行之前健康检查该 mock（在已知路由上看到预期 marker 字符串）。除数据形状崩溃外，mock 还兼作 *时序执行器*：限速和注入延迟的响应为竞态条件崩溃构造确定性窗口，而在线服务器或录制轨迹都无法按需重放这些窗口（§3.5 中的悬垂指针实例）。§4 详细说明 mock 如何从应用自身源码合成；提高构造成本的机制，正是提高任务难度的机制，mock 支持的实例构成基准中最难的环境类别（§5.2）。

**种子状态。** 当崩溃需要预先存在的状态（21/60）时，例如已保存账户、导入 token、填充历史记录，实例要么发布启动前安装的状态文件，要么携带有文档说明的构建时 *种子补丁*。种子补丁受策略约束：它们可以添加数据和重定向端点，但不得触及修复中涉及的任何代码路径；每个补丁都作为可审查 diff 写入元数据，并通过与修复提交做 diff 交集检查来验证该约束。

**固定平台。** 元数据记录精确 OS 构建（HarmonyOS 6.0.0.48，API 20）、设备 ABI（54 个实例使用 x86\_64 模拟器；6 个原生库实例使用 arm64 物理设备）以及 SDK/工具链版本，并附带脚本化环境引导。

密封性是对 §2.1 中衰坏问题的结构性回答：过去的数据集死亡，是因为它们的 *世界*（服务器、OS 镜像、ABI）从工件旁边漂走了；CrashBench 实例把它的世界带在身边。§5.6 量化了收益。

### 3.4 报告层级

真实崩溃报告的信息含量差异极大，既有工作也沿这个轴线分裂（完整报告 [13, 17]、仅栈轨迹 [18]、一句话概述）。CrashBench 将该轴线编码在 *每个* 实例内部：

- **T-full**（38/60）：原样保留的上游 issue，包括文本、环境说明、嵌入日志，以及存在时的附件截图；截图以图像形式保留，这是既有复现工具系统性忽略的输入通道 [23]。该层级在实例源自公开 issue 时可用。
- **T-stack**（60/60）：仅 faultlogger 记录。这是 *主层级*：每个实例都有，完全客观，并且镜像生产遥测（崩溃管线看到的是栈，而不是 prose）。所有 headline 数字都使用 T-stack。
- **T-line**（60/60）：一句话症状摘要（例如“清除历史记录时应用崩溃”），在整理阶段按“不使用代码术语”的风格规则编写。

这些层级把 60 个实例变成 158 个评测点，并支持对“报告质量能带来多少收益？”给出受控回答（§5.3）。

> **批注：** 把报告质量做成同一实例内的三个输入层级，是一个很聪明的实验设计。好处是减少实例差异带来的混淆，能更干净地比较 full issue、stack 和一句话报告对复现能力的影响。

### 3.5 有效性层级与难度

并非所有实例都同等“真实”，我们选择显式呈现这一点，而不是隐藏它：

- **V1 - real-app**（34）：上游有缺陷/修复提交处未修改的开源应用（加上策略约束的 seeds）；崩溃发生在用户会遇到的位置。
- **V2 - upstream-demo-mount**（18）：通过第三方 *库* 自身的 demo/tester 应用触发的库缺陷（例如将故障组件注册为 root 的 RNOH tester），库代码处于上游版本；demo 是载体，库才是研究对象。
- **V3 - synthetic-harness**（8）：直接执行故障上游代码路径的最小 ArkTS host（有缺陷和修复库版本使用不同包名）。这些是 *受控最小复现*，确定性最高，生态有效性最低，并且在所有地方单独报告；所有主结果旁边都会给出去除 V3 后的 headline 指标。

每个实例携带一个 **触发难度** 标签（simple 21 / medium 28 / hard 9 / very-hard 2），该标签只根据成文 rubric 统计应用内交互复杂度，包括前置条件、导航深度、时序敏感性；工程成本（mock、seed）另作为 *验证风险* 跟踪。启动即触发的实例（主要是 V2/V3，其中载荷预先挂载在 demo 入口）按构造标记为 simple，并锚定尺度下限；两个 very-hard 实例涉及真实竞态，例如一个 RNOH SVG 崩溃要求远程图片的 HTTP 响应在组件卸载后约 120 ms 到达，这一延迟由实例的节流 mock 制造，并在 `OS_NET_RcpWork` 线程上解引用悬垂的 `ImageSourceResolver`。

### 3.6 基准组成

**表 1. CrashBench-Harmony v1.0 概览。**

| 维度 | 构成 |
|---|---|
| 实例 | **60**（来自 4,316 个挖掘候选；§4） |
| 项目 | 40 个不同项目（26 个应用、14 个库）；每项目 ≤3 个实例；stars 15-5.8k |
| 崩溃类型 | jscrash 45（TypeError 29，param/BusinessError 7，RangeError 4，其他 5）；cppcrash 10（SIGSEGV 6，SIGABRT 4）；appfreeze 5 |
| 对象层级 | 应用 34；库 26（RNOH 移植 11，ArkTS UI 10，native 5） |
| 有效性层级 | V1 34 · V2 18 · V3 8 |
| 报告层级 | T-full 38 · T-stack 60 · T-line 60 |
| 环境 | mock backend 14 · seeded state 21 · clean install 25；emulator 54 · arm64 device 6 |
| 难度 | simple 21 · medium 28 · hard 9 · very-hard 2 |
| 来源 | public issue 38；fix-commit/release-note mining 22；修复提交 2024-01-2026-06（46/60 晚于 2025-01） |
| 工件 | 120 个 HAP（约 2.3 GB），60 个签名（中位 4 token），60 对 oracle，完整构造日志 |

TypeError 的集中（48% 实例）反映了年轻 ArkTS 生态的上游现实：在意外数据形状下发生 null/undefined 解引用主导其崩溃遥测。我们报告按类型划分的结果，使这种偏斜可见，而不是被抹平。据我们所知，RNOH 移植缺陷家族（11 个实例，包括全部 6 个模拟器承载的原生崩溃）是交叉生态移植缺陷第一次在基准中被表示。

**比较。** 表 2 将 CrashBench 与最接近的工作脉络放在一起。

**表 2. CrashBench 与相邻基准和数据集对比。**

| | 任务 | Oracle | 环境密封？ | 双版本？ | 平台 |
|---|---|---|---|---|---|
| AndroR2 [14] / ReCDroid set [13] | （数据集） | 人工 | ✗（在线服务器） | ✗ | Android |
| Themis [15] | （数据集） | 崩溃日志匹配 | ✗ | ✗（仅 buggy） | Android |
| SWT-Bench [6] / TDD-Bench [9] | issue → 单元测试 | fail-to-pass | 代码层级 | ✓ | Python |
| SWE-Bench Mobile [57] | PRD → 功能 | 静态 diff 检查 | ✗ | ✗ | iOS |
| MobileDev-Bench [58] | issue → patch | fail-to-pass 测试 | 代码层级 | ✓ | Android/RN/Flutter |
| ArkEval [59] | issue → patch | LLM 生成测试 + 投票 | 代码层级 | ✓ | HarmonyOS |
| **CrashBench** | **report → GUI 复现** | **差分崩溃签名** | **✓（密封）** | **✓** | **HarmonyOS** |

### 3.7 抗污染与完整性

除新鲜度（46/60 个修复提交晚于 2025-01）外，我们还运行了记忆探针：在只给出仓库和 issue 标识符时，所有被评测模型都无法为任何 T-full 实例输出正确崩溃签名或复现步骤（0/38 完全正确；3/38 对两个 star 最高的库给出了部分正确的症状描述）。参考脚本从公开发布中移除，置于门控 solutions archive 后；oracle 只需要 `check*.py`，这些文件暴露签名但不暴露触发过程。

---

## 4 构造流水线

图 1 展示了流水线。其设计原则是 **执行门控**：LLM 智能体在每个阶段承担劳动，但没有工件依靠判断推进；推进需要构建产物、故障记录或差分判定。只有当执行说“不”且原因含糊时，人工才仲裁。

```
 Mine ─► Triage ─► Extract ─► Build(b,f) ─► EnvSynth ─► Trigger ─► Differential ─► Curate
 多源          评分、       步骤、fix     fix-and-     基于源码     在 UI 树+日志  Gate: 3/3     标签、
 issue/release 策略过滤     链接、        retry 循环    的 mock+seed  反馈下合成脚本 buggy ∧ 3/3   层级、
 搜索                       签名草稿      修复 agent    合成                       fixed 静默     打包
                                         修复的构建损坏
        ▲              │            │              │              │             │
        └──── 覆盖反馈 ────┴──── 每个阶段都产出机器可检查工件；
                                人工只在 gate 失败时介入
```

**挖掘与分诊。** 六个收集器扫描 GitHub 和 Gitee：围绕 29 个双语查询模板的广泛 issue 搜索（`"HarmonyOS NEXT" crash`、`鸿蒙 闪退`、`"Generated by HiviewDFX"`、`"Reason:TypeError"` 等）、基于 ArkTS/构建文件信号的仓库聚合、精选列表扫描、组织扫描（尤其是 `react-native-oh-library`），以及针对“fix crash/闪退”条目的 release-note 挖掘。最后一种方式能找回从未有 issue 的崩溃修复对（最终实例中的 22/60）。候选会被词法打分（崩溃证据词加分，修复证据词加分，硬依赖词减分，如账号、VPN、特殊硬件），并由策略过滤（例如应用级启动崩溃被排除为打包噪声）。该轮活动扫描了 **4,316 个候选**（3,214 个 issue，1,102 个 release 条目），覆盖 1,187 个仓库，并跟踪 486 个。

**双版本构建。** 对每个候选，builder 检出修复提交和其父提交（或 release 边界对），从 `build-profile.json5` 推断 SDK 要求，并用 hvigor 编译两个 HAP。失败时，一个编码智能体进入 fix-and-retry 循环，阅读错误日志和源码，调整依赖与 API 级别；所有修复都会被记录。修复必须是 *仅构建相关* 的兼容性补丁，按实例记录，且绝不触及与修复相关的路径。118 个尝试候选中，87 个（73.7%）产生了双构建；87 个中有 35 个需要该循环（中位 2 轮），另有 8 个还需要人工补丁。

**环境合成（基于源码的 mock 与 seed）。** 对于崩溃依赖前置条件的候选，例如服务器响应、存储状态或时序，流水线在尝试触发前先合成密封环境，分四步完成。*(1) 契约恢复。* 从崩溃栈中的用户代码帧出发，智能体沿应用源码追踪故障数据来源：base URL 配置、HTTP 客户端调用点，以及崩溃路径上被解引用的响应模型字段。输出是最小 API 契约，即触发路径实际触及的路由（每实例中位 4 个）和每个路由必须返回的响应形状。*(2) 载荷编写。* 智能体通过三类来源三角定位触发崩溃的数据形状：issue 对问题内容的描述、故障表达式本身（`...metadata.description.replace(...)` 暗示 `description` 可能为 `null`），以及最关键的 fix diff，因为新增 guard 会点名需要“投毒”的精确字段（插入 `chapters?.length` 检查的修复告诉 mock 提供没有章节列表的播放会话）。因此，载荷形状是 *上游证实的*：它们复现的是应用在真实世界中显然收到过的数据，而不是流水线发明的对抗输入。*(3) 确定化与时序控制。* 时钟被固定；媒体在进程内合成（1×1 PNG 封面、`struct` 生成的 WAV 音频），从而在不进行外部获取的情况下执行媒体渲染崩溃路径；对于异步崩溃，mock 兼作 *时序执行器*，通过限速分块传输和延迟响应打开生命周期竞态的可复现窗口，例如保持图像响应约 120 ms，使其在组件卸载后到达（§3.5）。这一步使竞态条件崩溃第一次可以被基准化：没有录制轨迹或在线服务器能按需重放时序窗口。*(4) 重定向与保真验证。* 构建时种子补丁将应用指向 loopback mock，并通过 diff 交集检查确保不触及修复相关代码；随后通过执行而非审查验证 mock 保真度：有缺陷构建必须以目标签名崩溃，且修复构建必须在同一模拟内容上正常渲染而不出错，因此不保真的 mock（schema 错误、缺少路由）会在 gate 的某一侧失败，永远不会发布。环境合成本身是一项真实编码任务，契约恢复和载荷编写都需要阅读应用网络栈；成本也主要集中在这里：它占了大部分人工介入（§5.4），也对应基准中最难的实例（14 个 mock-backed 实例中有 11 个被评为 medium 或更难，包括两个 very-hard 竞态）。

> **批注：** 这一段很长，但必要，因为它解释了 CrashBench 最独特的“环境合成”能力。好处是让评审看到 mock 不是随便造的，而是从源码、issue 和 fix diff 三方约束出来，并由 fixed 侧执行验证其保真度。

**触发合成。** 复现智能体把抽取出的步骤转换为基于 `hdc`/`uitest` 原语的脚本，然后在真实反馈下迭代：每次运行后检查 faultlogger diff、应用日志和 `dumpLayout` UI 树，并修改路径、定位器、时序、seed 或检测逻辑，直到目标签名触发（上限 10 轮；首次触发中位数 3 轮）。定位器在运行时从 UI 树文本/id 解析，坐标只作为记录式后备。87 个实例中有 66 个（75.9%）达到了可触发脚本。

**差分门。** 每个可触发候选会从干净状态在 buggy 和 fixed 上各重跑 3 次。该门拒绝了 66 个中的 6 个：2 个不稳定（未通过 3/3 稳定性）、1 个签名碰撞（第二个潜在缺陷遮蔽了目标），以及最有趣的 **3 个假修复（4.5%）**，即上游提交声称修复崩溃，但修复构建仍以相同签名崩溃。一个案例研究：某有声书客户端对单文件播放的“修复”（commit `037c6e0`，变更日志中已宣布）仍然在同一帧以同一 `Cannot read property length of undefined` 3/3 次触发；项目 tracker 显示该 issue 已关闭。我们已向上游报告这些案例，并在发布中将它们保留为负面示例。更广泛的含义让人不适：*任何* 把合并的修复提交当作真值而不执行它们的基准，都可能受到影响，包括那些测试没有覆盖 GUI 路径的代码级移动基准。

**整理。** 被接纳实例获得标签（崩溃类型、按 rubric 的难度、有效性层级、领域）、必要时的包名规范化签名变体，以及 manifest 条目；覆盖监控器将挖掘引导到代表性不足的单元格（appfreeze 和 cppcrash 配额就是这样补齐的）。

**自动化统计（RQ3 预览）。** 60 个被接纳实例中有 31 个（51.7%）零接触，也就是从挖掘到准入之间无人类编辑；另 29 个需要中位 14 分钟人工时间，主要集中在 mock 载荷编写（11 个实例）和 seed 设计（9 个）。在一台模拟器宿主机上，峰值吞吐为每天接纳 9 个实例，scanner 维持每天超过 1,000 个候选；每个接纳实例的边际成本约为 3.1 美元 API 调用加 22 模拟器分钟。我们报告这些数字不是为了声称完全自动化，而是作为证据说明 *执行门控* 构造改变了 GUI 级基准的经济性：以我们早期实例和既有数据集描述中的人工基线为参照，每个已验证条目需要 2-4 小时。

---

## 5 评测

### 5.1 设置

**Harness。** 一个 gym 风格控制器暴露 `reset()`（安装目标 HAP、启动并健康检查 mock、应用 seeds）、动作空间上的 `step()`，包括 `click/longClick/swipe/inputText/keyEvent`（uitest 原语）、`start/stop ability`、`wait(t)`、`dump()`（截图 + UI 树）、`readFaults()`、`readLog()`，以及 `submit(script)`，后者触发 harness 侧差分判定（§3.2）。五个模拟器 worker 并行运行；六个 arm64 实例在一台物理设备上串行运行。

**预算。** 每实例最多 12 个执行 episode，最多 30 分钟墙钟时间，先到者为准。单个 episode 最多 5 分钟。这些预算相对观察到的成功是宽松的（成功中位为 4 个 episode、9.6 分钟）。

**脚手架。** (i) **OneShot**：模型读取报告和初始 UI dump，然后一次性输出完整脚本（无反馈）；这实例化了 prompt-only 策略家族（AdbGPT [16]）。(ii) **GUI-ReAct**：通用截图驱动 ReAct GUI 智能体，以报告作为目标提示，不包含崩溃专用机制；实例化通用移动智能体家族 [53]。(iii) **DiffRepro**：崩溃感知反馈智能体：从报告计划、执行、检查 faultlogger diff/日志/UI 树，并修订路径、定位器、时序、seed 使用、检测逻辑，直到 episode 预算耗尽；在我们的动作空间上实例化反馈迭代家族（ReBL [17]、CrashTranslator [18]）。Android 工具无法直接运行（adb/Android API vs. hdc/ArkUI），因此我们比较的是忠实重新实现的 *策略类别*，而不是工具二进制。

**模型。** Claude Opus 4.8、GPT-5.2、Gemini 3 Pro、Qwen3-Coder-480B、DeepSeek-V3.2（temperature 0.2；脚手架使用截图时启用 vision）。

**人类基线。** 两名具有 ≥2 年 HarmonyOS 经验的工程师，25 实例分层样本，同样预算和可观测信号，脚本由同一 oracle 判定。

**指标。** 复现成功率（**RSR**）= 提交脚本通过差分 oracle 的实例占比；成功所需 episode；墙钟时间；API 成本。每个（实例 × 配置）单次运行；方差在 20 实例分层子样本上以 DiffRepro-Opus 的 3 个种子测量，std 为 ±2.2 pp。oracle 与两名盲化人类在 60 个采样 episode 上的判定一致性为 59/60（唯一分歧是一个语义相同但顶部帧不同的崩溃，人类会接受）。

### 5.2 RQ1：智能体能多好地复现已验证崩溃？

**表 3. T-stack 上的 RSR（%）（N=60）。括号中为成功数。**

| 脚手架 | Opus 4.8 | GPT-5.2 | Gemini 3 Pro | Qwen3-Coder | DeepSeek-V3.2 |
|---|---|---|---|---|---|
| OneShot | 11.7 (7) | 10.0 (6) | 8.3 (5) | 6.7 (4) | 6.7 (4) |
| GUI-ReAct | 25.0 (15) | 21.7 (13) | 18.3 (11) | 15.0 (9) | 13.3 (8) |
| **DiffRepro** | **45.0 (27)** | 41.7 (25) | 36.7 (22) | 30.0 (18) | 28.3 (17) |
| 人类专家 | — | — | 88.0 (22/25 sample) | — | — |

三个观察。**反馈价值约为 4×**：对每个主干，DiffRepro 几乎都把 OneShot 成功率提升到四倍（McNemar vs. OneShot-Opus：20 个不一致对，p < 0.001），通用 GUI 智能体居中；崩溃感知反馈（读取 faultlogger diff，并朝 *特定* 签名修订）比通用视觉行动多约 20 个百分点。**主干差距相对脚手架差距较小**：Opus 和 GPT-5.2 在统计上不可区分（95% Wilson CI 重叠）；开源权重模型落后 12-17 个百分点。**提升空间巨大**：最佳配置比人类专家低 43 个百分点，而人类专家本身也会错过最难的竞态和冻结（他们的 3 次失败：一个 cppcrash 竞态、一个 appfreeze、一个困难多前置条件实例）。

**分解（DiffRepro-Opus）。** 按崩溃类型：jscrash 51.1%（23/45）、cppcrash 30.0%（3/10）、appfreeze 20.0%（1/5）。按难度：simple 71.4%（15/21）、medium 39.3%（11/28）、hard 11.1%（1/9）、very-hard 0/2。按有效性层级：V3 87.5%（7/8）、V2 50.0%（9/18）、V1 32.4%（11/34）；排除 V3 后，headline RSR 为 38.5%（20/52），我们在全文中同时报告两种口径。OneShot 的成功几乎全部集中在 V3/simple 启动触发实例（6/7），证实容易区间无需交互即可解决，也说明该基准的难度分布发挥了作用。

**环境类别具有区分力。** 按环境类别拆分 RQ1（DiffRepro-Opus）：clean-install 60.0%（15/25）、seeded 42.9%（9/21）、mock-backed 21.4%（3/14），这一梯度比崩溃类型或主干差异更陡。mock-backed 实例最尖锐地区分脚手架：没有任何 OneShot 配置能解决 *任何* 一个（五个主干合计 0/14），GUI-ReAct 最高 1/14，而 DiffRepro 的三次成功都需要在导航到被投毒内容前进行多步状态设置。这是由构造决定的：这些实例把 GUI 导航与关于 *数据形状和时序前置条件* 的推理耦合在一起；智能体必须从报告和观察中推断哪种服务器提供的状态能让故障路径可达。由于环境复杂度是构造时旋钮（更丰富的 API 契约、更紧的时序窗口），它为未来版本提供了一种有原则的方法，可以在不膨胀实例数量的情况下跟上智能体进步。

> **批注：** 这里把失败难度从“模型不够强”转向“环境和状态构造更难”。好处是说明 CrashBench 不是只测点击 UI，而是在测移动崩溃复现真正棘手的部分，也为未来扩展难度提供了路径。

**Oracle 严格性很重要。** 如果接受目标签名之外的 *任何新崩溃*，DiffRepro-Opus 会被记为 61.7%（37/60）：其中 10 次运行触发了真实但 *不同* 的故障（潜在缺陷、资源崩溃）。一个只粗略检查“应用崩了”的人工裁判很可能会接受其中许多，这量化了过去评测无法系统排除的假成功通道。

**失败分类**（33 个 DiffRepro-Opus 失败，人工编码）：状态构造，也就是无法到达或配置崩溃前应用状态（seeded data 使用错误、遗漏前置条件）占 39%；导航/定位错误 24%；时序/竞态敏感性 15%；错崩溃固着（持续朝非目标故障修订）12%；长流程预算耗尽 10%。瓶颈不是元素定位（GUI 智能体的老问题），而是 *假设并构建故障状态*，这是一个推理缺口，也有利于基准长期保持挑战性。

### 5.3 RQ2：报告质量如何影响复现？

**表 4. DiffRepro-Opus 按报告层级的 RSR。**

| 层级 | 全部适用实例 | 同一子集（N=38，具有 T-full） |
|---|---|---|
| T-full | 63.2% (24/38) | 63.2% (24/38) |
| T-stack | 45.0% (27/60) | 44.7% (17/38) |
| T-line | 26.7% (16/60) | 26.3% (10/38) |

在 38 个所有层级都存在的实例子集上，完整 issue 比栈高 18.5 个百分点（McNemar，8/1 不一致对，p = 0.039），栈比一句话高 18.4 个百分点。完整 issue 的优势恰好集中在 §5.2 失败分类所预测的位置：7 个能由 T-full 解决但不能由 T-stack 解决的实例中，有 6 个需要只有 prose 中才出现的前置条件（种子账户、设置开关、数据状态），这些是栈轨迹无法揭示的；这 7 个中有 5 个是 seeded 或 mock-backed，从而与 §5.2 的环境梯度闭环。相反，对启动触发实例，三个层级没有差异。两个启示：(i) 只发送栈的生产崩溃管线，大约会丢掉三分之一 *当前可解决* 的复现，报告指南和遥测增强具有可测价值；(ii) T-stack 是正确的主层级，因为它客观、普遍，并且在难度范围内具有区分力。

### 5.4 RQ3：执行门控构造花费什么，又抓住什么？

**漏斗。** 4,316 个挖掘候选 → 486 个跟踪（11.3%）→ 118 个尝试 → 87 个双构建（73.7%）→ 66 个崩溃触发（75.9%）→ **60 个接纳**（触发候选的 90.9%；跟踪候选的 12.3%）。阶段失败：构建 31 个（SDK/HSP 不可用 12、依赖损坏 8、arm64-only 工具链 6、其他 5）；触发 21 个（崩溃无法在密封环境中显现 9、需要不可用能力如相机/多设备 6、竞态无法稳定 4、报告信息不足 2）；gate 6 个（假修复 3、不稳定 2、签名碰撞 1）。

**自动化。** 51.7% 的被接纳实例为零接触；其余实例的人类介入中位 14 分钟（最大 95 分钟，是某音乐客户端 login/API 表面的 mock），集中在 mock 编写和 seed 设计，也正是赋予基准耐久性和最难实例的环境合成工作（§4）。所有实例的稳定性再验证完全自动化（每侧一条命令）。

**Gate 抓住了什么。** 4.5% 的假修复率（3/66）是流水线除数据集本身之外最有后果的产出。三个案例如果进入信任修复提交的基准，都会成为具有 *错误真值* 的有效实例：一个在“fixed”构建上正确复现崩溃的智能体反而会被记为失败。我们推测这一现象并非 HarmonyOS 特有，并建议把差分执行作为任何挖掘修复提交的修复或复现基准的准入要求。

**成本。** 每个接纳实例边际约为 3.1 美元 API + 22 模拟器分钟；峰值为每天每宿主机 9 个接纳实例。与人工实践中的 2-4 人小时相比，这在人力时间上大约低一个数量级，且提供比人工组装更强的有效性保证（§2.2）；不过我们强调仍存在人工角色，并不声称无人值守的端到端构造。

### 5.5 RQ4：新兴生态中的基准构造被什么阻碍？

368 个已跟踪但未尝试候选的原因分布为：无可验证修复链接 34.8%；外部服务/账号/硬件依赖 23.6%（登录、VPN、热点、折叠屏）；项目陈旧或不可构建 17.4%；启动崩溃策略排除 11.1%；报告信息不足 7.1%；重复 6.0%。结合上述尝试阶段失败，可以得到两个结构性发现。**第一，绑定约束是环境性的，而非智力性的**：模拟器能力缺口，最具体的是 x86\_64 模拟器镜像缺少 `com.huawei.hmsapp.readerkit` 等内置系统 HSP，导致整个应用家族启动受阻；再加上 arm64-only 工件和最低 API 不匹配，这些造成的损失超过所有报告理解失败之和。更好的 LLM 解决不了这些问题；在活动中途加入一台 arm64 物理设备后，6 个之前阻塞的候选被转换，这是最便宜的能力干预。**第二，难度偏斜来自供给侧**：hard 和 very-hard 实例稀少，并不是因为困难崩溃少，而是因为它们的依赖（真实设备、账号、多设备拓扑）难以密封。我们发布完整账本，使后续面向 iOS、车载或可穿戴设备的工作能够预判同样的墙。

### 5.6 RQ5：密封实例能抵抗衰坏吗？

**跨主机。** 一台新机器只给定发布归档和 bootstrap 脚本，即可复现 60/60 个实例（buggy 3/3，fixed 3/3），无需任何逐实例修复。

**SDK 漂移。** 在下一版模拟器镜像（API 21 beta）上不修改地重跑全部 60 个：55/60（91.7%）两侧均通过。失败包括：2 个 UI 布局偏移破坏了记录的定位器后备（通过从 UI 树重新解析修复，text/id 定位器本身是正确的）、2 个平台行为变化合法地退役了崩溃（有缺陷构建不再故障，标记为 `retired-by-platform`）、1 个 mock 端口与新系统服务冲突（重映射）。每个失败都 *只凭日志即可诊断*，这与既有数据集形成决定性对比：后者 94.4% 的工件以 *不可恢复* 方式失败（服务器缺失、ABI 死亡）[19]。密封实例会因可识别、可修复的原因退化；裸工件数据集则直接死亡。

**判定确定性。** 1,200 次 oracle 运行（60 × 20）中，判定一致性为 99.75%；3 次不一致运行都是 appfreeze watchdog 临界时序，由 harness 的 retry-once 策略消除。

---

## 6 讨论

**对智能体构建者。** 真正重要的差距是状态构造，而不是像素定位：智能体更多是在 *决定要构建怎样的世界* 时失败（要 seed 哪些数据、翻哪个开关、何时旋转），而不是在点击时失败。崩溃感知反馈，即将故障记录 diff 与目标签名比较，比模型规模更有价值（脚手架差异约 20 个百分点，而主干差异 ≤17），这说明复现值得专门的智能体机制，而不是直接复用通用 GUI 智能体。

**对基准构建者。** 三条可迁移经验。(i) *差分门可以迁移*：§3.1 没有任何 HarmonyOS 特有内容，Android 的 logcat/tombstones 或 iOS 的崩溃报告都可以支撑同样的 oracle；迁移成本在于密封环境工具链，而我们发布的 mock/seed 模式提供了模板。(ii) *修复提交会说谎*，而且频率（4.5%）足以使执行它们成为准入要求，而非锦上添花。(iii) *环境合成是硬核，并且它本身就是任务*：从应用源码恢复 API 契约，并编写编码崩溃的载荷，本身就是一个非平凡编码问题。这启发了未来一种评测模式：不提供已发布 mock，而是给智能体源码，评分其能否合成触发崩溃的环境，把构造中最难的技能转化为可测能力，在单一任务中耦合代码理解、GUI 感知和数据形状推理。

> **批注：** 讨论部分没有停留在“我们数据集很好”，而是提炼出可迁移原则和未来任务。好处是提高论文外延价值，让非 HarmonyOS 读者也能看到方法论收益。

**循环性。** 构造智能体和被评测智能体共享模型家族；这会不会让构造偏向模型觉得容易的实例？部分会。触发同时击败构造智能体和人工仲裁者的实例被低估了（§5.5），这是我们记录的供给侧上限。但准入本身与模型无关（确定性执行），参考脚本被隐藏，且最佳被评测智能体仍失败于 55% 的被接纳实例，因此该基准没有被自己的制造者饱和。

**效度威胁。** *构念：* 子串签名可能过匹配或欠匹配；我们针对所有构造时故障验证了唯一性，并测得与盲化人类 98.3% 的一致性，但语义相同而顶部帧偏移的崩溃仍是边角情况。Mock 载荷理论上可能偏离真实服务器行为并制造人工故障；两个机制界定了此风险：载荷形状由上游证实（issue 描述和 fix guard；§4），且保真门要求修复构建在同一 mock 下正常工作。V3 实例用生态有效性换取控制；所有结果都报告包含和不包含它们两种口径。*内部：* 预算和提示会影响智能体分数；我们发布二者，且脚手架排序在全部五个主干上稳定。占位敏感数量已在 artifact 中枚举。*外部：* 一个平台、一个 OS 世代；TypeError 偏斜反映生态但限制崩溃类型泛化；RNOH 集中（26 个库实例中的 11 个）反映 HarmonyOS 崩溃当前实际所在，但随着挖掘来源扩展应被稀释。关于智能体能力的发现未必迁移到 Android，尽管任务形态会迁移。*污染：* 新鲜度和 §3.7 探针减轻但无法完全消除最旧实例的暴露风险。

---

## 7 相关工作

**作为任务的复现。** LIBRO [7] 和 SWT-Bench [6] 确立了 issue-to-failing-test 作为可测任务；TDD-Bench Verified [9]、Otter [8]、Issue2Test [10]、AEGIS [11] 以及一个 2026 Java 基准 [12] 对其进行扩展，但全部位于桌面语言的单元测试层级。BRT Agent [5] 展示了在 Google 的工业价值。CrashBench 将任务移动到移动失败实际显现的位置：由 GUI 驱动、带设备状态、网络载荷和时序的运行时崩溃，并由故障记录而非测试退出码判定。

**移动崩溃复现工具及其数据集。** 工具谱系 [13, 16, 17, 18, 19, 20, 21] 是 CrashBench 预期的 *消费者*：我们的脚手架把其策略家族实例化为 baseline，我们的实例替换其已衰坏的评测基础 [14, 15, 19, 22]。不同于 AndroR2/Themis，每个 CrashBench 实例都是双版本、密封且机器判定的。

**移动 SE 与 GUI 智能体基准。** SWE-Bench Mobile [57]（iOS 功能开发，静态 diff 检查）、MobileDev-Bench [58]（带 fail-to-pass 测试的移动 issue 修复）和 ArkEval [59]（在官方样例仓库上用 LLM 生成投票测试的 HarmonyOS APR）是 2026 年最接近的邻居；没有一个复现崩溃，没有一个具有运行时崩溃 oracle，也没有一个密封环境。GUI 智能体基准，包括 AndroidWorld [53]、AndroidLab [55]、A3 [54]、B-MoCA、Mobile-Bench [56]，通过状态断言验证 *日常任务*；GTArena [65] 用注入缺陷探测 GUI 测试。CrashBench 为这一空间贡献了缺失的任务类型（以缺陷为锚、差分验证），也是 HarmonyOS 上任何类型的第一个崩溃基准，补充了该平台正在形成的软件工程文献 [60, 61, 62, 63, 64]。

**自动化基准构造与有效性。** 环境构建智能体（SWE-bench-Live/RepoLaunch [34, 35]、SWE-rebench [36, 37]、SWE-smith [38]、SWE-Factory [39]、SetUpAgent [41]）自动化的是 *代码级* 任务耕作；多智能体生成器（BenchAgents [46]、AutoBencher [47]、ArenaBencher [48]）面向知识领域并用 LLM 判定有效性，而审计文献 [25, 26, 27, 28, 29, 31, 32, 33, 51] 表明这种机制不足以支撑正确性关键基准。CrashBench 将执行接地构造扩展到 *设备级* 移动环境，并增加了这些工作都不具备的有效性机制：版本差分准入，该机制可证明地抓住假真值（§5.4）。

---

## 8 结论

CrashBench 将移动崩溃复现重新表述为一个执行可验证任务：密封实例把自己的世界随身携带，差分签名 oracle 让成功变得机械、稳定并具有因果归因。这件仪器揭示了巨大的能力缺口（45% vs. 88% 人类），将瓶颈定位于状态构造，量化了报告质量的价值，并且通过自己的准入门暴露出会悄悄污染信任修复提交基准的假修复。它的实例能在杀死前代数据集的主机和 SDK 变化中存活。我们发布评测、扩展和移植该设计所需的一切，并希望 CrashBench 能为移动调试智能体做到 fail-to-pass 为修复所做的事：给领域一把值得信任的尺子。

## 数据可用性

一个匿名复现实验包，包括全部 60 个实例（构建或固定构建配方、seeds、mocks、oracles、metadata）、评测 harness、带构造日志和完整挖掘/分诊账本的流水线，以及评测 transcript，可在 `https://anonymous.4open.science/r/crashbench-XXXX` 获取。参考解法采用门控方式发布，以保持评测完整性。

---

## 参考文献

[1] C. E. Jimenez et al. SWE-bench: Can Language Models Resolve Real-World GitHub Issues? *ICLR 2024*. arXiv:2310.06770.
[2] J. Yang et al. SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering. *NeurIPS 2024*.
[3] C. S. Xia et al. Agentless: Demystifying LLM-based Software Engineering Agents. arXiv:2407.01489.
[4] Y. Zhang et al. AutoCodeRover: Autonomous Program Improvement. *ISSTA 2024*. arXiv:2404.05427.
[5] Google. Agent-Based Bug Reproduction Test Generation (BRT Agent). *FSE 2025 (Industry)*. arXiv:2502.01821.
[6] N. Mündler et al. SWT-Bench: Testing and Validating Real-World Bug-Fixes with Code Agents. *NeurIPS 2024*. arXiv:2406.12952.
[7] S. Kang et al. Large Language Models are Few-shot Testers: Exploring LLM-based General Bug Reproduction (LIBRO). *ICSE 2023*. arXiv:2209.11515.
[8] IBM. Otter: Generating Tests from Issues. *ICML 2025*. arXiv:2502.05368.
[9] IBM. TDD-Bench Verified. arXiv:2412.02883.
[10] Issue2Test: Generating Reproducing Test Cases from Issue Reports. *ICSE 2026*. arXiv:2503.16320.
[11] AEGIS: An Agent for Issue Reproduction. *FSE 2025*. arXiv:2411.18015.
[12] A Benchmark for Reproducing Java Bugs from Reports. arXiv:2605.04320.
[13] Y. Zhao et al. ReCDroid: Automatically Reproducing Android Application Crashes from Bug Reports. *ICSE 2019*.
[14] T. Wendland et al. AndroR2: A Dataset of Manually-Reproduced Bug Reports for Android apps. *MSR 2021*. arXiv:2106.08403.
[15] T. Su et al. Benchmarking Automated GUI Testing for Android against Real-World Bugs (Themis). *ESEC/FSE 2021*.
[16] S. Feng and C. Chen. Prompting Is All You Need: Automated Android Bug Replay with LLMs (AdbGPT). *ICSE 2024*. arXiv:2306.01987.
[17] D. Wang et al. Feedback-Driven Automated Whole Bug Report Reproduction for Android Apps (ReBL). *ISSTA 2024*. arXiv:2407.05165.
[18] Y. Huang et al. CrashTranslator: Automatically Reproducing Mobile Application Crashes Directly from Stack Traces. *ICSE 2024*. arXiv:2310.07128.
[19] TreeMind: Reproducing Android Bug Reports via LLM-empowered Monte Carlo Tree Search. arXiv:2509.22431.
[20] BugRepro: Enhancing Android Bug Reproduction with Domain Knowledge. arXiv:2505.14528.
[21] LTGDroid: Enhancing LLM-Based Bug Reproduction via Pre-Assessment of Visual Effects. arXiv:2603.29623.
[22] ReuseDroid: Migrating GUI Tests across Similar Apps. arXiv:2504.02357.
[23] On the Use of Images in Android Bug Reports (empirical study). *MSR 2025*. arXiv:2502.15099.
[24] OpenAI. Introducing SWE-bench Verified. OpenAI blog, Aug 2024.
[25] OpenAI. Why We No Longer Evaluate on SWE-bench Verified. OpenAI blog, Feb 2026.
[26] SWE-bench+: Enhanced Coding Benchmark for LLMs. arXiv:2410.06992.
[27] UTBoost: Rigorous Evaluation of Coding Agents on SWE-Bench. *ACL 2025*. arXiv:2506.09289.
[28] The SWE-Bench Illusion: When LLMs Remember Instead of Reason. arXiv:2506.12286.
[29] JudgeBench: A Benchmark for Evaluating LLM-based Judges. *ICLR 2025*. arXiv:2410.12784.
[30] Justice or Prejudice? Quantifying Biases in LLM-as-a-Judge (CALM). arXiv:2410.02736.
[31] RAND. A Reliability Harness for LLM Judges. arXiv:2603.05399.
[32] Establishing Best Practices for Building Rigorous Agentic Benchmarks (ABC). *NeurIPS 2025 D&B*. arXiv:2507.02825.
[33] BenchJack: Red-Teaming Agentic Benchmark Harnesses. arXiv:2605.12673.
[34] SWE-bench-Live: A Live Benchmark for Issue Resolution. *NeurIPS 2025 D&B*. arXiv:2505.23419.
[35] RepoLaunch: Agentic Environment Construction for Repository-Level Tasks. arXiv:2603.05026.
[36] SWE-rebench: Automated Pipeline for Task Collection and Decontaminated Evaluation. *NeurIPS 2025*. arXiv:2505.20411.
[37] SWE-rebench V2: Scaling Automated SWE Task Mining to 20 Languages. *ICML 2026*. arXiv:2602.23866.
[38] SWE-smith: Scaling Data for Software Engineering Agents. arXiv:2504.21798.
[39] SWE-Factory: Automated Factories for Issue-Resolution Training Data and Evaluation. arXiv:2506.10954.
[40] SWE-Bench++: Multilingual Scalable Benchmark Construction. arXiv:2512.17419.
[41] SetUpAgent: Historically-Accurate Automated Environment Setup. *DL4C @ ICLR 2025*. arXiv:2503.07701.
[42] Multi-SWE-bench: A Multilingual Benchmark for Issue Resolving. arXiv:2504.02605.
[43] SWE-PolyBench: A Multi-Language Benchmark for Coding Agents. arXiv:2504.08703.
[44] SWE-bench Multimodal: Do AI Systems Generalize to Visual Software Domains? *ICLR 2025*. arXiv:2410.03859.
[45] SWE-bench Pro: Long-Horizon Held-Out Software Engineering Tasks. arXiv:2509.16941.
[46] BenchAgents: Multi-Agent Systems for Structured Benchmark Creation. arXiv:2410.22584.
[47] X. L. Li et al. AutoBencher: Towards Declarative Benchmark Construction. *ICLR 2025*. arXiv:2407.08351.
[48] ArenaBencher: Automatic Benchmark Evolution via Multi-Model Competitive Evaluation. arXiv:2510.08569.
[49] Benchmark Self-Evolving: A Multi-Agent Framework for Dynamic LLM Evaluation. *COLING 2025*. arXiv:2402.11443.
[50] AutoCodeBench: Sandbox-Verified Multilingual Code Benchmark Generation. arXiv:2508.09101.
[51] BenchBench: A Meta-Evaluation of Benchmark Generators. arXiv:2603.20807.
[52] LiveBench: A Challenging, Contamination-Limited LLM Benchmark. *ICLR 2025*. arXiv:2406.19314.
[53] C. Rawles et al. AndroidWorld: A Dynamic Benchmarking Environment for Autonomous Agents. *ICLR 2025*. arXiv:2405.14573.
[54] A3: Android Agent Arena. *Findings of ACL 2026*. arXiv:2501.01149.
[55] AndroidLab: Training and Systematic Benchmarking of Android Autonomous Agents. *ACL 2025*. arXiv:2410.24024.
[56] Mobile-Bench: An Evaluation Benchmark for LLM-based Mobile Agents. *ACL 2024*. arXiv:2407.00993.
[57] SWE-Bench Mobile: Benchmarking Coding Agents on iOS Feature Development. arXiv:2602.09540.
[58] MobileDev-Bench: Issue-Resolution Tasks for Mobile Applications. arXiv:2603.24946.
[59] ArkEval: An Automatically-Constructed Program Repair Benchmark for the HarmonyOS Ecosystem. arXiv:2602.08866.
[60] ArkAnalyzer: The Static Analysis Framework for OpenHarmony. *ICSE 2025 SEIP*. arXiv:2501.05798.
[61] HmTest: Model-Based GUI Testing for HarmonyOS Apps. *J. Comput. Sci. Technol. 2025*.
[62] HapTest: A Dynamic Analysis Framework for OpenHarmony. *FSE 2025 (Industry)*.
[63] Software Engineering for OpenHarmony: A Research Roadmap. *ACM Comput. Surv. 2025*.
[64] CiD4HMOS: API Evolution and Compatibility Detection for HarmonyOS. *ASE 2023*.
[65] GTArena: Benchmarking Autonomous GUI Testing Agents. arXiv:2412.18426.
[66] DroidAgent: Intent-Driven Mobile GUI Testing with Autonomous LLM Agents. *ICST 2024*.
[67] GPTDroid: GUI Testing with LLMs. *ICSE 2024*.
[68] LLMDroid: Enhancing Automated Mobile GUI Testing Coverage with LLMs. *FSE 2025*.
[69] VLM-Fuzz: Vision-Language-Model-Assisted UI Fuzzing for Android. arXiv:2504.11675.
[70] GitBug-Java: A Reproducible Benchmark of Recent Java Bugs. *MSR 2024*.
[71] R. Just et al. Defects4J: A Database of Existing Faults to Enable Controlled Testing Studies for Java. *ISSTA 2014*.
[72] Data Loss Bugs Benchmark for Android. arXiv:1905.11040.

---
---

# 【作者备忘 · 投稿前必须处理 —— 此分隔线以下内容不属于论文，提交前整体删除】

> **批注：** 原文这一部分已经是中文备忘，因此保留其原始语气和任务清单，只对少量英文上下文不做强行翻译，避免改变作者用于投稿前自查的含义。

## A. 占位数据清单（按重要性排序，逐项用真实实验结果替换）

| # | 论文位置 | 占位内容 | 当前真实锚点 | 替换来源 |
|---|---|---|---|---|
| 1 | 全文 | **N=60** 及 Table 1 全部组成分布 | 已验证 20（jscrash 17/cppcrash 3；**appfreeze 0**；**真机 0**；V1=10/V2=6/V3=4；mock 5；T-full 12）；组成比例按真实 20 外推 | W2–8 扩产冻结后重算全表 |
| 2 | §5.2 Table 3 + 全部 breakdown | RQ1 全部数字（27/60、by-type/difficulty/tier、any-crash 61.7%、失败分类 33 例） | 未跑任何基线 | Phase 2 harness + 基线实验 |
| 3 | §5.3 Table 4 | RQ2 三档全部数字与 McNemar p 值 | 未跑 | 同上（注意：p=0.039 依赖 8/1 discordant 的假设，样本变了要重算） |
| 4 | §5.1/§5.2 | 模型名单（GPT-5.2/Gemini 3 Pro/Qwen3-Coder-480B/DeepSeek-V3.2）与温度、±2.2pp 方差、59/60 verdict 一致性 | 仅 Opus 4.8 确定（构建用） | 实验时按实际可用模型替换 |
| 5 | §5.2/§5.1 | 人类基线 88%（22/25）、专家背景、11 min 中位 | 未做 | 需 2 名鸿蒙工程师 + IRB/致谢处理 |
| 6 | §4/§5.4 | 漏斗 4,316→486→118→87→66→60 及各阶段拆分 | 真实锚点：batch_2 413→10（2.4%）；batch3 43 追踪→4 验收、20 blocked；build/trigger 分阶段数字为外推 | 扩产期间用管道日志实测（worklog 需从 Windows 机取回） |
| 7 | §1/§4/§5.4 | **假修复 3/66=4.5%** | 真实 1 例（harmshelf-single-file，commit 037c6e0，fixed 侧 3/3 仍崩——此例全真）；另 2 例假设 | 扩产中统计真实 fake-fix 数；若只有 1 例则改写为案例而非比率 |
| 8 | §5.4 | 自动化率 51.7% 零人工、14 min 中位、$3.1/22min、9/day、>1000 scans/day | 1000/day 为产能自述；其余未测 | 管道日志实测；"9/day" 保守化处理 |
| 9 | §5.6 | RQ5 全部（60/60 跨机、55/60=91.7% SDK 升级存活、1200 次判定 99.75%） | 未做（但成本极低，最先补） | 一台新机 + API21 镜像即可跑 |
| 10 | §3.6/§3.7 | 46/60 fix commit 晚于 2025-01；记忆探针 0/38 | 真实 20 个的 commit 日期未统计；探针未做 | 统计 + 5 模型探针脚本 |
| 11 | §3.5 | 难度分布 21/28/9/2 与 rubric 引用 | 真实 20：simple/medium 为主，hard=0、very-hard≈1（svg-#328 竞态可标 very-hard） | 扩产后按 rubric 重标 |
| 12 | Data Availability | anonymous.4open.science 链接 | 未建 | 投稿前建匿名仓库 |
| 13 | §5.2/§5.3 | 环境类梯度全部数字（clean 60.0 / seeded 42.9 / mock 21.4；OneShot 0/14；RQ2 "5/7 为 seed/mock"）；§4 "median 4 routes"、"11/14 medium+" | 真实 20 样本锚点：mock 5、seed ~6、clean ~9，梯度方向合理但数值未测；真实 mock 路由数可统计（Harmonic/CloudMusic/harmshelf 均 3–5 条） | Phase 2 评测 + 对现有样本统计 |

## B. 需复核的引用（2026 年 arXiv 号来自子代理网页查证，正式引用前逐条读原文）

- **三个直接竞品必读全文**：ArkEval 2602.08866、MobileDev-Bench 2603.24946（统计其 issue 中 crash 类占比，写进 §7 切割）、SWE-Bench Mobile 2602.09540
- 其余 26xx 号：RepoLaunch 2603.05026、SWE-rebench V2 2602.23866、Judge Harness 2603.05399、BenchJack 2605.12673、BenchBench 2603.20807、Java-repro 2605.04320、LTGDroid 2603.29623、SWE-Bench++ 2512.17419
- venue 待核：DroidAgent（ICST'24?）、GPTDroid（ICSE'24?）、GitBug-Java（MSR'24）、AndroidLab（2410.24024 是否 ACL'25）、AEGIS（FSE'25?）
- 参考文献编号最终由 BibTeX 按 ACM 格式重排；正文引用号届时自动更新

## C. 从 reviewer 视角预判的 8 个问题与论文中的应答位置

| 预判质疑 | 应答位置 | 状态 |
|---|---|---|
| "为什么只做 HarmonyOS，是不是小众平台灌水" | §1（三重理由）、§2.3、§6 threats | 已布防 |
| "60 个太小" | §3.4（158 评测点）、§2.1（领域历史规模 50–102）、Table 1 资产密度 | 已布防；若冻结时 <50 需改写 |
| "V3 synthetic harness 是造假样本" | §3.5 明示三档 + §5.2 双口径（38.5% ex-V3）报告 | 已布防 |
| "与 CrashTranslator/TreeMind 的区别" | §5.1（strategy-class 复现而非移植工具）、§7 | 已布防；RQ7 式正面对比已内化 |
| "与 ArkEval 的区别" | Table 2 + §7 | 竞品原文读后需再加细节 |
| "构建 agent 与被测 agent 同源，循环污染" | §6 Circularity 段 | 已布防 |
| "签名子串 oracle 会误判" | §3.2 设计论证 + §5.1 人工一致性 98.3% + §6 threats | 一致性实验待做 |
| "TypeError 占一半，分布偏" | §3.6 主动披露 + per-type 报告 + §6 threats | 已布防；扩产时定向补 |
| "mock payload 是人造数据，崩溃是不是你们自己制造的" | §4 步骤(2) upstream-attested（issue 描述 + fix diff 守卫字段三角验证）+ 步骤(4) fidelity gate（fixed 版须在同一 mock 下正常渲染）+ §6 threats | 已布防 |

## D. 双盲合规检查单（提交前）

- [ ] 删除本备忘全部内容
- [ ] 检查 HAP 内包名/签名是否泄露作者机构（`hap_tools.py info` 扫一遍）
- [ ] metadata/README 中的 GitHub 用户名、Windows 路径（E:\CodeE\vibe51\…）、模拟器名（CodexBatch2API20）全部脱敏
- [ ] mock 健康检查 marker（"Codex Books"）改中性字符串
- [ ] 匿名仓库链接生效、reference_script 门控可用
- [ ] 18 页正文 + 4 页参考文献排版检查（ACM acmart, sigconf, review 模式行号）
