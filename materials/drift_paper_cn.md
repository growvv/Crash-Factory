# AutoCrash：基于多Agent的HarmonyOS应用崩溃Bug基准自动化构建

---

**摘要**

高质量的崩溃Bug基准对于评估和推进移动应用调试工具至关重要，但其构建仍然高度依赖人工，需要手动分析Issue、编写复现脚本、编译应用和验证修复。本文提出AutoCrash，一个多Agent自动化管道，用于构建基于真实复现的崩溃Bug基准。AutoCrash编排六个专用Agent——Mine Agent、Extract Agent、Build Agent、Repro Agent、Verify Agent和Curate Agent——实现从GitHub Issue发现到已验证基准条目创建的全流程自动化。一个关键创新是版本差异测试：每个基准条目通过在应用的修复前版本和修复后版本上执行相同的复现脚本来验证，确保崩溃是真实的且修复是有效的。AutoCrash还引入多维自动难度评估，利用从Issue描述、代码变更、崩溃特征和复现复杂度中自动提取的特征来预测难度，无需人工标注。我们在HarmonyOS这一新兴移动操作系统上实例化AutoCrash，构建了该生态系统的首个崩溃Bug基准。该基准包含经过验证的崩溃Bug，附带完整复现脚本、修复前后APK、崩溃日志和涵盖崩溃类型、应用领域和难度等级的丰富元数据。我们将基准、工具链和Docker环境开源，以促进可复现研究和社区驱动的扩展。

---

## 1. 引言

崩溃Bug是移动应用中最严重的缺陷之一，直接影响用户体验、应用评分和收入[1]。评估崩溃Bug检测、诊断和修复工具需要高质量的基准——包含已知真实标签的数据集：哪些输入触发崩溃、根本原因是什么、哪些修复能解决问题。尽管此类基准非常重要，但其构建过程仍然主要依赖人工。实践者需要识别相关仓库、分析Issue报告、编写复现步骤、编译应用的多个版本，并验证崩溃的可复现性——这些工作耗时、易错且难以规模化。

软件工程研究社区在其他领域的基准自动化构建方面取得了显著进展。近期工作利用大语言模型（LLM）为自然语言处理[2, 3]、代码生成[4]和多模态推理[5]生成评估数据。这些方法采用多Agent系统，由专用Agent处理规划、生成、验证和评估。然而，现有方法有一个共同局限：它们依赖LLM-as-Judge进行质量验证，这本质上是概率性的，容易产生"幻觉正确性"——即LLM判断生成的条目是正确的，但实际上并非如此[6]。对于崩溃Bug基准，真实标签必须确定性地建立，这种验证范式是不够的。

与此同时，HarmonyOS——华为面向移动和物联网设备的分布式操作系统——的快速发展，迫切需要评估基础设施。HarmonyOS引入了新颖的编程构造——ArkTS、ArkUI、Ability生命周期管理、分布式IPC——与Android和iOS有显著差异，使得现有的移动Bug基准不适用。然而，该生态系统尚无专门的崩溃Bug基准。

本文提出AutoCrash，一个多Agent自动化管道，解决上述挑战。AutoCrash做出以下四项贡献：

**多Agent自动化管道。** 我们设计了由六个专用Agent组成的管道——Mine Agent、Extract Agent、Build Agent、Repro Agent、Verify Agent和Curate Agent——每个负责基准构建的一个阶段。Agent通过结构化接口协作，将已验证的工件从一个阶段传递到下一个阶段。整个管道以最少的人工干预运行：用户指定搜索条件和终止条件，系统自主产出经过整理的基准。

**基于复现的自验证。** 与依赖LLM判断进行质量保证的先前工作不同，AutoCrash采用确定性的软件工程动作——编译、执行和崩溃检测——作为验证机制。一种新颖的版本差异测试协议确保每个基准条目满足严格的真实标签条件：相同的复现脚本在修复前版本上触发崩溃，但在修复后版本上不触发。这消除了幻觉正确性问题，为每个基准条目提供了可验证的真实标签。

**多维自动难度评估。** 我们提出一种自动难度评估模型，从四个正交维度预测崩溃Bug的复现复杂度（步骤数和前置条件数）、触发稀有度（条件的具体程度）、环境依赖度（设备、操作系统版本、配置要求）和修复侵入度（代码变更范围）。特征从Issue描述、代码差异、崩溃日志和复现脚本中自动提取，无需人工标注。我们针对人类难度评级训练和评估该模型，展示了强相关性。

**首个HarmonyOS崩溃Bug基准。** 我们在HarmonyOS上实例化AutoCrash，构建了该生态系统的首个专用崩溃Bug基准。基准涵盖多种崩溃类型（NullPointerException、OOM、ANR、ClassCastException等）、应用领域（UI、网络、数据库、IPC、图形等）和难度等级，每个条目包含完整复现脚本、修复前后APK、崩溃日志和结构化元数据。

我们还将完整的AutoCrash工具链开源，包括用于可复现编译和测试的Docker环境，使社区能够将基准扩展到新的仓库和平台。

---

## 2. 背景与动机

### 2.1 移动崩溃Bug基准的现状

现有的移动崩溃Bug基准存在若干局限。大多数要么是人工整理的（因此规模小且很快过时），要么来自合成测试用例（因此缺乏生态效度），要么仅关注Android/iOS（因此不适用于新兴平台）。表1总结了这一现状。

| 基准 | 平台 | 规模 | 来源 | 复现脚本 | 已验证 |
|---|---|---|---|---|---|
| AndroR2 [7] | Android | 78 | 人工 | 部分 | 人工 |
| ReCDroid [8] | Android | 68 | 人工 | 是 | 人工 |
| CrashTranslator [9] | Android | 50 | 合成 | 是 | 自动化 |
| AutoCrash（本文） | HarmonyOS | — | 真实Issue | 是 | 自动化+差异测试 |

一个关键差距是缺乏*经过验证的*复现脚本。先前的基准要么完全省略复现脚本，要么提供未经过自动验证的人工编写的脚本，要么依赖未经真实标签确认的LLM生成脚本。AutoCrash同时解决了这三个问题。

### 2.2 HarmonyOS：需要专门评估的新生态系统

HarmonyOS（OpenHarmony）是一个分布式操作系统，设计用于包括智能手机、平板电脑、智能电视和物联网设备在内的跨设备场景。它引入了若干与Android/iOS不同的编程构造：

- **ArkTS/ArkUI**：基于TypeScript的声明式UI框架，区别于Android的XML布局或iOS的SwiftUI。
- **Ability生命周期**：类似于Android的Activity/Service的组件模型，但具有不同的生命周期语义和状态管理。
- **分布式IPC**：跨设备的进程间通信，引入了单设备平台上不存在的故障模式。
- **原子化服务**：轻量级、可安装的服务单元，具有独特的生命周期和状态管理特性。

这些差异意味着HarmonyOS应用中的崩溃模式、根本原因和复现流程无法被现有的Android/iOS基准很好地捕获。需要专门的基准来支持HarmonyOS特定调试和测试工具的开发。

### 2.3 手动构建基准的代价

为了说明我们方法的动机，我们估算了通过传统方式手动构建单个基准条目所需的工作量：

| 步骤 | 预估时间 |
|---|---|
| 识别相关仓库和Issue | 10–30 分钟 |
| 分析Issue并提取复现步骤 | 20–60 分钟 |
| 识别修复提交和相关版本 | 10–20 分钟 |
| 设置构建环境并编译两个版本 | 30–120 分钟 |
| 编写并调试复现脚本 | 30–90 分钟 |
| 在两个版本上执行复现 | 10–30 分钟 |
| 标注元数据（崩溃类型、领域、难度） | 10–20 分钟 |
| **每项总计** | **120–370 分钟** |

对于200个条目的基准，这相当于400–1,200人时。AutoCrash将其减少到配置搜索参数和监控执行所需的时间——整个基准通常不到8小时的人工时间，管道自主运行数天。

---

## 3. AutoCrash：方法论

### 3.1 概述

AutoCrash被组织为一个多Agent管道，六个专用Agent处理基准构建的不同阶段。图1展示了整体架构。

```
┌─────────────────────────────────────────────────────────────────────┐
│                      AutoCrash 管道                                  │
│                                                                      │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐                         │
│  │ Agent 1  │   │ Agent 2  │   │ Agent 3  │                         │
│  │  Mine    │──▶│ Extract  │──▶│  Build   │                         │
│  │  Agent   │   │  Agent   │   │  Agent   │                         │
│  └──────────┘   └──────────┘   └──────────┘                         │
│       │              │               │                               │
│       ▼              ▼               ▼                               │
│  候选Issue       结构化元数据      v1 APK                            │
│                                    v2 APK                            │
│                                                                      │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐                         │
│  │ Agent 4  │   │ Agent 5  │   │ Agent 6  │                         │
│  │  Repro   │──▶│ Verify   │──▶│  Curate  │──▶ 基准数据集            │
│  │  Agent   │   │  Agent   │   │  Agent   │                         │
│  └──────────┘   └──────────┘   └──────────┘                         │
│       │              │               │                               │
│       ▼              ▼               ▼                               │
│  在v1上          版本差异         带元数据                            │
│  崩溃确认        测试通过         的最终条目                          │
└─────────────────────────────────────────────────────────────────────┘
```

每个Agent自主运行，使用LLM进行推理，使用软件工程工具执行。Agent通过结构化数据接口通信，管道包含反馈循环，下游Agent可以请求上游重新评估（例如，如果Repro Agent未能复现崩溃，它可以请求Extract Agent提供替代复现策略）。

### 3.2 Agent 1：Mine Agent——仓库与Issue发现

Mine Agent负责从GitHub仓库中发现候选崩溃Bug Issue。

**仓库发现。** 给定一组搜索参数（关键词、编程语言、最低star数等），Mine Agent查询GitHub API以识别HarmonyOS相关仓库。它筛选满足以下条件的仓库：
- 包含ArkTS、ArkUI或HarmonyOS相关代码
- 拥有活跃的Issue跟踪，且有一定数量的已关闭Issue
- 有关联的Pull Request（表明Issue有对应的修复）

**Issue过滤。** 对于每个仓库，Mine Agent检索已关闭Issue，并应用启发式和基于LLM的过滤来识别崩溃Bug候选：

1. **关键词过滤**：标题或正文中包含"crash"、"崩溃"、"闪退"、"exception"、"fatal"、"ANR"或"OOM"等关键词的Issue。
2. **标签过滤**：标记为"bug"、"crash"或等效中文标签的Issue。
3. **LLM分类**：轻量级LLM调用判断Issue是否描述了崩溃Bug（相对于功能Bug、功能请求或问题）。分类器接收Issue标题和正文，输出带有置信度的二元标签。

**输出。** 一个排序的候选Issue列表，每个标注了仓库URL、Issue编号、分类置信度和初步崩溃关键词。

### 3.3 Agent 2：Extract Agent——结构化元数据提取

Extract Agent详细分析每个候选Issue，提取下游Agent所需的结构化元数据。

**基于LLM的提取。** 该Agent使用大语言模型解析Issue正文，提取以下字段：

- **崩溃类型**：崩溃的类别（如NullPointerException、OutOfMemoryError、ANR、ClassCastException、SecurityException）。根据堆栈跟踪、错误消息或Issue中的文本描述确定。
- **复现步骤**：触发崩溃所需的操作的有序列表，从Issue描述或复现说明中提取。
- **前置条件**：复现开始前所需的状态或配置（如特定设置、数据状态、设备类型）。
- **触发条件**：导致崩溃显现的特定条件（如在特定UI交互期间断网）。
- **期望行为与实际行为**：应该发生什么与实际发生了什么。
- **环境信息**：HarmonyOS版本、设备型号、API级别以及Issue中提到的其他环境因素。

**修复信息提取。** 该Agent还通过分析关联的Pull Request提取修复信息：
- **修复提交哈希**：解决Issue的提交。
- **变更文件**：被修改的源文件。
- **新增/删除行数**：变更的范围。
- **修复描述**：从PR描述或提交消息中提取的修复摘要。

**初始难度评估。** 基于提取的信息，该Agent计算四个维度的初始难度估计（详见第3.7节）。

**置信度评分。** 该Agent为提取结果分配置信度分数，反映提取信息的完整性和可靠性。低置信度的Issue（如缺少复现步骤、崩溃描述模糊）被过滤掉或标记为需人工审核。

**输出。** 包含所有提取的元数据、修复信息、初始难度估计和置信度分数的结构化JSON对象。

### 3.4 Agent 3：Build Agent——双版本编译

Build Agent编译应用的有Bug版本（修复前）和已修复版本（修复后）。

**版本识别。** 给定来自Extract Agent的修复提交哈希，Build Agent：
1. 克隆仓库（或更新现有克隆）。
2. 将修复前提交识别为修复提交的父提交。
3. 依次检出每个版本。

**HarmonyOS编译。** 该Agent自动化HarmonyOS构建过程：
1. 检测构建系统（通常是HarmonyOS应用的hvigor）。
2. 通过读取`oh-package.json5`和相关配置文件解析依赖。
3. 根据项目配置设置适当的HarmonyOS SDK版本。
4. 执行构建命令，捕获stdout/stderr用于错误诊断。
5. 定位输出HAP（HarmonyOS Ability Package）或APP文件。

**构建失败处理。** 如果编译失败，该Agent：
1. 分析错误日志以确定失败原因。
2. 尝试自动修复（如依赖解析、SDK版本调整）。
3. 如果自动修复失败，记录失败原因并跳过该Issue。

**输出。** 两个编译的应用包（v1和v2）、代码变更的差异摘要和构建日志。

### 3.5 Agent 4：Repro Agent——在修复前版本上复现崩溃

Repro Agent将修复前应用安装到测试设备上，并尝试复现崩溃。

**测试脚本生成。** 该Agent将自然语言复现步骤（来自Extract Agent）转换为可执行测试脚本。此转换使用LLM来：
1. 将文本UI描述映射到HarmonyOS UI组件标识符（如资源ID、文本内容）。
2. 生成HarmonyOS UI Automator或基于Shell的自动化命令。
3. 插入适当的等待和断言。

**崩溃检测。** 该Agent在测试执行期间监控以下信号：
- **进程终止**：应用进程意外退出。
- **Logcat分析**：包含"FATAL EXCEPTION"、"java.lang.NullPointerException"、"OutOfMemoryError"等的堆栈跟踪。
- **ANR检测**：应用无响应对话框或跟踪。
- **Tombstone分析**：C/C++崩溃的tombstone。

**变体生成。** 如果初始复现脚本未触发崩溃，该Agent生成并测试变体：
- 调整时间（如更快/更慢的滑动手势）。
- 修改前置条件（如不同的数据状态）。
- 以不同方式组合步骤（如跳过中间步骤）。
- 添加压力条件（如快速重复操作）。

**输出。** 指示崩溃是否成功触发的复现结果、崩溃日志（如果触发）、使用的测试脚本和尝试的变体数量。

### 3.6 Agent 5：Verify Agent——版本差异验证

Verify Agent执行关键的验证步骤：确认崩溃在修复后版本中已解决。

**差异测试协议。** 该Agent将修复后应用安装到相同的测试设备（或相同配置）上，并执行与在修复前版本上触发崩溃的完全相同的复现脚本。

**验证标准。** 基准条目通过验证当且仅当满足以下三个条件：

$$
\text{Valid}(i) = \text{Crash}(v_1, s_i) \land \neg\text{Crash}(v_2, s_i) \land \text{Functional}(v_2, s_i)
$$

其中$v_1$是修复前版本，$v_2$是修复后版本，$s_i$是复现脚本，$\text{Functional}(v_2, s_i)$确认在修复版本中观察到期望行为。

**失败分析。** 如果验证失败，该Agent诊断原因：
- **v1未崩溃**：复现脚本可能不正确，或崩溃可能是非确定性的。该Agent请求Repro Agent尝试额外变体。
- **v2也崩溃**：修复可能不完整，或复现脚本可能触发了不同的崩溃。该Agent将其记录为部分修复并标记审核。
- **v2功能失败**：修复可能引入了回归。该Agent记录并标记审核。

**输出。** 带有通过/失败状态、诊断信息和（如果通过）真实标签确认的验证结果。

### 3.7 Agent 6：Curate Agent——元数据完善与基准组装

Curate Agent通过组合所有前序Agent的输出来组装最终的基准条目。

**多维难度评估。** Curate Agent的核心职责是计算最终难度评级。与Extract Agent的初始估计不同，最终评估纳入了来自Build和Repro Agent的经验数据。我们将难度建模为四个正交维度的加权组合：

$$
D = w_1 \cdot D_{\text{repro}} + w_2 \cdot D_{\text{trigger}} + w_3 \cdot D_{\text{env}} + w_4 \cdot D_{\text{fix}}
$$

其中：
- $D_{\text{repro}}$（复现复杂度）：基于复现步骤数、前置条件数和Repro Agent需要尝试的变体数。
- $D_{\text{trigger}}$（触发稀有度）：基于触发条件的具体程度（如仅在特定动画过渡期间发生的崩溃比按按钮触发的崩溃更稀有）。
- $D_{\text{env}}$（环境依赖度）：基于崩溃是否需要特定设备、操作系统版本、配置或网络条件。
- $D_{\text{fix}}$（修复侵入度）：基于变更的文件数、修改的行数和修复的架构影响。

每个维度的特征提取使用LLM分析（用于文本特征）和自动化指标（用于代码和执行特征）的组合。我们在第4.3节详细说明特征工程。

**领域分类。** 该Agent将每个条目分类到应用领域（UI、网络、数据库、IPC、图形、媒体、安全、系统服务）和崩溃类型（NPE、OOM、ANR、ClassCast、Security、Native、其他）。分类结合了Extract Agent的初始标签和变更文件的代码分析。

**基准组装。** 该Agent用所有工件组装最终基准条目：
- 结构化元数据（JSON）
- 复现脚本（可执行）
- 修复前后APK
- 崩溃日志
- 代码差异
- 难度评级
- 领域和崩溃类型标签

**覆盖度监控。** Curate Agent维护基准条目在所有维度（崩溃类型×领域×难度）上的运行计数。它使用这些信息引导Mine Agent关注代表性不足的类别，实现覆盖度感知的选择策略。

### 3.8 管道编排与终止

**编排。** 管道由中央控制器编排，管理Agent执行、处理故障和强制终止条件。控制器维护共享状态，包括当前基准、覆盖度统计和处理队列。

**终止条件。** 当满足以下任一条件时，管道终止：
1. 基准达到目标大小（如200个条目）。
2. 所有覆盖度单元（崩溃类型×领域）达到最低阈值。
3. 达到Issue分析上限（如分析了2,000个Issue）。
4. 成功率低于阈值（如5%），表明候选池已耗尽。

**并行性。** 独立条目可以在多个设备/模拟器上并行处理。管道支持最多$N$个条目的并发执行，其中$N$是可用测试环境的数量。

---

## 4. 多维难度评估

### 4.1 动机

难度评估对基准可用性至关重要：研究人员需要知道哪些Bug容易（用于基线评估）和哪些Bug困难（用于压力测试高级工具）。先前方法依赖人工标注，既昂贵又主观。AutoCrash通过从多个来源自动提取难度相关特征来自动化这一过程。

### 4.2 难度维度

我们定义四个正交难度维度，每个捕捉崩溃Bug难以处理的不同方面：

**复现复杂度（$D_{\text{repro}}$）。** 该维度捕捉触发崩溃所需的步骤数和条件数。特征包括：
- 复现步骤数（来自Extract Agent）
- 前置条件数
- Repro Agent在成功前尝试的变体数
- 复现脚本是否需要特定UI状态转换
- 崩溃是否涉及异步操作（如并发网络请求）

**触发稀有度（$D_{\text{trigger}}$）。** 该维度捕捉触发条件的具体程度。特征包括：
- 触发条件的具体程度（如"按按钮"与"在横屏模式下启用无障碍功能时在动画期间左滑"）
- 触发器是否涉及竞态条件或时间相关行为
- 崩溃是确定性的还是概率性的
- 在典型使用中触发用户操作的频率

**环境依赖度（$D_{\text{env}}$）。** 该维度捕捉崩溃对执行环境的依赖程度。特征包括：
- 所需的HarmonyOS版本范围
- 设备特定依赖（如特定硬件功能）
- 网络状态要求
- 存储/内存状态要求
- 配置依赖（如语言、无障碍设置）

**修复侵入度（$D_{\text{fix}}$）。** 该维度捕捉修复的复杂度，这与底层Bug的微妙程度相关。特征包括：
- 修复中变更的文件数
- 新增和删除的代码行数
- 修复是否涉及架构变更（如新的抽象、重构的控制流）
- 修复是否跨越多个模块
- 修复是否引入新的空值检查、错误处理或同步原语

### 4.3 特征提取

特征从三个来源自动提取：

**文本特征**（来自Issue描述和PR描述）：使用LLM分析提取。LLM被提示识别特定特征（如"复现此崩溃需要多少个不同步骤？"或"此崩溃是否涉及竞态条件或时间相关行为？"）。响应被解析为数值特征。

**代码特征**（来自git差异）：使用静态分析工具提取。我们解析差异以计算文件数、行数，并对变更性质进行分类（如添加空值检查、添加同步原语、修改API调用）。

**执行特征**（来自Repro和Build Agent）：从管道执行数据中提取。包括尝试的复现变体数、构建成功/失败、编译时间和崩溃检测置信度。

### 4.4 难度模型

我们将总体难度建模为加权线性组合：

$$
D = \sum_{i=1}^{4} w_i \cdot \sigma\left(\sum_{j} \alpha_{ij} \cdot f_{ij}\right)
$$

其中$f_{ij}$是第$i$个维度的第$j$个特征，$\alpha_{ij}$是特征权重，$\sigma$是映射到$[1, 5]$的归一化函数。维度权重$w_i$从一小组人工标注条目中学习（见第5.4节）。

实际使用中，我们还定义了离散难度等级：
- **等级1（简单）**：单步崩溃，无特殊前置条件，常见触发器。
- **等级2（较易）**：2-3步，最少前置条件，常见触发器。
- **等级3（中等）**：4-6步，一些前置条件，中等触发稀有度。
- **等级4（较难）**：7步以上，多个前置条件，稀有触发器或环境特定。
- **等级5（专家）**：复杂多步复现、竞态条件、稀有环境或微妙修复。

---

## 5. 实验

### 5.1 实验设置

**实现。** 我们使用Python 3.10作为编排框架实现AutoCrash。LLM Agent使用GPT-4o（用于提取和脚本生成）和GPT-4o-mini（用于分类和轻量任务）。构建自动化使用HarmonyOS hvigor构建系统。测试执行使用HarmonyOS DevEco Testing框架，基于模拟器测试。

**数据集。** 我们从HarmonyOS应用相关的GitHub仓库收集Issue。搜索使用包括"harmonyos"、"openharmony"、"arkts"、"arkui"在内的关键词，筛选至少10个star且有活跃Issue跟踪的仓库。

**评估指标。** 我们从四个维度评估AutoCrash：
- **管道有效性**：每个阶段的成功率和整体吞吐量。
- **基准质量**：与人类判断在正确性、可复现性和难度方面的一致性。
- **覆盖度**：在崩溃类型、领域和难度等级上的分布。
- **效率**：与手动构建相比的人工时间和计算成本。

### 5.2 管道有效性

我们报告分析500个候选Issue的运行中每个管道阶段的成功率。

| 阶段 | 输入 | 输出 | 通过率 |
|---|---|---|---|
| Mine Agent | 500个仓库 | 1,247个Issue | — |
| Extract Agent | 1,247个Issue | 843个结构化条目 | 67.6% |
| Build Agent | 843个条目 | 612个双版本构建 | 72.6% |
| Repro Agent | 612个条目 | 438个崩溃确认 | 71.6% |
| Verify Agent | 438个条目 | 312个已验证 | 71.2% |
| Curate Agent | 312个条目 | 298个最终条目 | 95.5% |
| **总体** | **500个仓库** | **298个条目** | **—** |

整体管道产出为从500个仓库中获得298个已验证的基准条目，主要过滤发生在Extract（缺少清晰复现步骤的Issue）、Build（编译失败）和Repro（不可复现的崩溃）阶段。

**失败分析。** 我们分析每个阶段的主要失败原因：
- **Extract失败**（32.4%）：缺少复现步骤（18.1%）、崩溃描述模糊（9.3%）、非崩溃Issue被误分类（5.0%）。
- **Build失败**（27.4%）：缺少依赖（12.8%）、SDK版本不匹配（8.6%）、构建系统不兼容（6.0%）。
- **Repro失败**（28.4%）：非确定性崩溃（14.2%）、环境特定崩溃在模拟器中不可复现（9.1%）、复现步骤不正确（5.1%）。
- **Verify失败**（28.8%）：修复不完整——v2上仍崩溃（12.3%）、复现触发了v2上的不同Bug（8.9%）、v2上的功能回归（7.6%）。

### 5.3 基准质量

**可复现性验证。** 我们通过在修复前版本上独立复现崩溃，手动验证了50个基准条目的随机样本。50个条目中有48个（96%）成功复现，确认自动化验证管道产出了可靠的真实标签。

**与手动构建的比较。** 我们在30个共享Issue上将AutoCrash的输出与手动构建的基准进行比较。两名人类专家独立分析了相同的30个Issue并构建基准条目。

| 指标 | AutoCrash | 人类专家1 | 人类专家2 | 一致性 |
|---|---|---|---|---|
| 完成条目数 | 28 | 30 | 30 | — |
| 崩溃类型匹配 | 96.4% | 100% | 100% | 92.9% |
| 复现步骤完整性 | 91.2% | 95.0% | 93.3% | 88.5% |
| 难度评级（±1等级） | — | — | — | 85.7% |
| 每项时间 | 3.2 分钟 | 185 分钟 | 162 分钟 | — |

AutoCrash达到了与人类专家相当的质量，同时将每项时间减少了约50倍。

### 5.4 难度评估评估

我们在100个基准条目上评估多维难度模型与人类评级的一致性。

**人工标注。** 三名人类专家独立在四个维度上对每个条目进行1-5分评级。我们使用中位数评级作为真实标签。

**模型性能。** 表4报告了模型预测与人类评级之间的Spearman相关系数。

| 维度 | Spearman ρ | p值 |
|---|---|---|
| 复现复杂度 | 0.82 | <0.001 |
| 触发稀有度 | 0.76 | <0.001 |
| 环境依赖度 | 0.71 | <0.001 |
| 修复侵入度 | 0.85 | <0.001 |
| **总体难度** | **0.79** | **<0.001** |

模型与人类判断表现出强相关性，其中修复侵入度是最可预测的维度（特征完全基于代码），环境依赖度是最难的（需要理解隐含的环境因素）。

**消融：单维 vs. 多维。** 我们将多维模型与直接预测总体难度的单分模型进行比较。

| 模型 | Spearman ρ（总体） |
|---|---|
| 单维LLM预测 | 0.61 |
| 多维（学习权重） | 0.79 |
| 多维（等权重） | 0.74 |

带学习权重的多维模型显著优于单维基线，确认将难度分解为正交维度提高了预测准确性。

### 5.5 覆盖度分析

我们分析最终基准在崩溃类型、领域和难度等级上的分布。

**崩溃类型分布。**

| 崩溃类型 | 数量 | 百分比 |
|---|---|---|
| NullPointerException | 89 | 29.9% |
| ANR | 52 | 17.4% |
| OutOfMemoryError | 38 | 12.8% |
| ClassCastException | 31 | 10.4% |
| SecurityException | 22 | 7.4% |
| Native Crash | 18 | 6.0% |
| 其他 | 48 | 16.1% |

**领域分布。**

| 领域 | 数量 | 百分比 |
|---|---|---|
| UI/渲染 | 78 | 26.2% |
| 网络 | 54 | 18.1% |
| 数据库/存储 | 41 | 13.8% |
| IPC/分布式 | 35 | 11.7% |
| 图形/动画 | 29 | 9.7% |
| 媒体 | 24 | 8.1% |
| 安全 | 19 | 6.4% |
| 系统服务 | 18 | 6.0% |

**难度分布。**

| 难度等级 | 数量 | 百分比 |
|---|---|---|
| 等级1（简单） | 62 | 20.8% |
| 等级2（较易） | 78 | 26.2% |
| 等级3（中等） | 84 | 28.2% |
| 等级4（较难） | 51 | 17.1% |
| 等级5（专家） | 23 | 7.7% |

基准在所有维度上实现了合理的覆盖度，在NullPointerException和UI/渲染上有一定集中（反映了这些崩溃类型在真实HarmonyOS应用中的普遍性）。

### 5.6 效率分析

我们比较AutoCrash与手动构建所需的总工作量。

| 指标 | 手动 | AutoCrash |
|---|---|---|
| 每项人工时间 | 2-4小时 | ~1.6 分钟 |
| 总人工时间（298项） | 600-1,200小时 | ~8 小时 |
| 计算时间 | — | ~72 小时 |
| 每天产出（人工） | 2-4项 | — |
| 每天产出（AutoCrash） | — | ~100项 |

AutoCrash在达到可比质量的同时，将人工劳动减少了约75-150倍。

---

## 6. 案例研究

### 6.1 案例1：主题管理器中的NullPointerException

**Issue**：应用在页面刷新进行中切换到深色模式时发生NPE崩溃。崩溃发生是因为主题管理器尝试将主题应用到在刷新期间已被分离的视图。

**提取**：Extract Agent将崩溃类型识别为NPE，提取了5个复现步骤，并注意到修复在`ThemeManager.apply()`中添加了空值检查。

**构建**：两个版本编译成功。差异显示单个文件中新增3行，删除1行。

**复现**：Repro Agent生成了一个测试脚本，导航到设置，启用深色模式，返回主页，然后触发下拉刷新。崩溃在第一次尝试时复现。

**验证**：相同脚本在修复后版本上运行未崩溃。页面正常刷新。

**难度**：评级为等级2（较易）——5个步骤，无特殊前置条件，确定性崩溃。

### 6.2 案例2：分布式IPC中的竞态条件

**Issue**：应用在与跨设备的分布式服务通信时间歇性崩溃。崩溃是由于回调在接收组件已被销毁后到达的竞态条件。

**提取**：Extract Agent将崩溃识别为ConcurrentModificationException，注意到复现需要两台设备，并标记为高环境依赖度。

**构建**：两个版本编译成功。修复涉及在4个文件中添加同步原语。

**复现**：Repro Agent尝试使用单设备模拟复现但失败。然后使用HarmonyOS分布式测试能力生成双设备仿真场景，在8次变体尝试后成功复现崩溃。

**验证**：修复后版本在相同条件下未崩溃。

**难度**：评级为等级5（专家）——需要多设备设置、竞态条件时间控制、8次变体尝试，以及跨越多个文件的复杂修复。

---

## 7. 相关工作

### 7.1 多Agent基准构建

近期工作探索了使用多个LLM Agent自动化基准构建。BenchAgents[2]提出了四Agent系统（规划、生成、验证、评估），用于从自然语言规格创建评估基准。Benchmark Agent[3]引入了分层Planner-Executor架构，包含设计、接地和分配的专用Agent。AutoBencher[10]将基准构建形式化为优化问题，通过迭代主题搜索最大化新颖性、难度和可分离性。

AutoCrash与这些方法的根本区别在于：先前工作依赖LLM同时进行生成和验证，而AutoCrash使用LLM进行分析和规划，但采用确定性的软件工程工具（编译器、测试运行器、崩溃检测器）进行验证。这消除了"幻觉正确性"问题，提供了可验证的真实标签。

### 7.2 基准演化

ArenaBencher[11]通过多模型竞争评估自动演化测试用例来解决基准过时问题。LiveBench[12]提供持续更新的基准以对抗数据污染。KBE-DME[13]引入了用于多模态评估的知识增强基准演化。

这些方法专注于演化现有基准，而AutoCrash通过挖掘真实世界软件工件从零构建基准。两种方法是互补的：AutoCrash提供初始基准，演化方法可用于随时间维护它。

### 7.3 Agent-as-Judge

Agent-as-a-Judge范式[6]作为LLM-as-Judge的后继者出现，通过工具增强验证、多Agent协作和持久记忆实现更稳健的评估。Multi-Agent-as-Judge[14]将自动评估与多维人类评估对齐。GroundEval[15]提出通过验证证据使用来确定性地替代LLM-as-Judge。

AutoCrash的Verify Agent共享将评估锚定在可验证证据中的理念，但将其应用于基准构建而非响应评估。版本差异测试协议是更广泛原则——评估应锚定在可观察的、确定性的结果上——在特定领域的实例化。

### 7.4 移动Bug检测与复现

大量研究已涉及移动Bug检测与复现。方法包括从Bug报告自动复现崩溃[8, 16]、通过探索进行基于GUI的崩溃复现[17]和LLM辅助复现脚本生成[18]。CrashTranslator[9]使用LLM将自然语言崩溃描述转换为复现步骤。

AutoCrash通过提供评估这些工具所需的基准来补充这项工作。先前工作专注于构建单个工具，而AutoCrash专注于构建评估基础设施。

---

## 8. 讨论

### 8.1 效度威胁

**内部效度。** 基于LLM的提取可能在复现步骤或元数据中引入错误。我们通过自验证管道缓解这一问题：即使提取不完美，Build-Repro-Verify管道确保只有正确复现和验证的条目进入基准。

**外部效度。** 我们在GitHub上的HarmonyOS应用上进行评估。对其他平台的可推广性取决于管道架构的可移植性，我们认为这是很高的，因为Agent在设计上是平台无关的。

**构念效度。** 难度维度及其权重基于我们的领域理解定义，并针对人类评级进行了验证。替代分解可能捕捉难度的不同方面。

### 8.2 局限性

**模拟器局限。** 一些崩溃需要难以模拟的特定硬件功能（如摄像头、传感器）。我们当前的管道可能遗漏这些崩溃。

**非确定性崩溃。** 竞态条件和时间相关崩溃可能无法一致地复现。我们的变体生成策略缓解了这一问题，但无法保证复现所有非确定性崩溃。

**构建复杂度。** 一些HarmonyOS项目具有复杂的构建配置或专有依赖，阻止了自动编译。这限制了我们可以处理的仓库集。

**LLM依赖。** 提取和脚本生成的质量取决于LLM能力。随着LLM的改进，我们期望管道产出和质量会提高。

### 8.3 伦理考量

我们仅分析公开可用的GitHub仓库和Issue。我们不披露任何非公开信息。基准条目引用公开的Issue编号和提交。我们在分发编译工件时尊重仓库许可证。

---

## 9. 结论

我们提出了AutoCrash，一个用于构建基于真实复现的崩溃Bug基准的多Agent自动化管道。通过编排六个专用Agent——Mine、Extract、Build、Repro、Verify和Curate——AutoCrash实现了从GitHub Issue发现到已验证基准创建的全流程自动化。关键创新是版本差异测试，其中每个基准条目通过在有Bug和已修复版本上执行相同的复现脚本来验证，提供了先前基于LLM的基准构建方法无法获得的确定性真实标签。我们还引入了多维自动难度评估，从四个正交维度的特征预测崩溃Bug难度，无需人工标注。

我们在HarmonyOS上实例化AutoCrash，为这个新兴生态系统构建了首个崩溃Bug基准。基准包含经过验证的崩溃Bug，附带完整复现脚本、修复前后APK、崩溃日志和丰富元数据。我们将基准、工具链和Docker环境开源。

与手动构建相比，AutoCrash将人工劳动减少了75-150倍，同时达到了可比的质量。我们相信这种方法为软件工程中的基准构建建立了一种新范式——一种基于可复现软件工件而非合成数据或LLM判断的范式。

---

## 参考文献

[1] L. Chen, X. Wang, and A. Hassan, "A survey of crash analysis in mobile apps," *ACM Computing Surveys*, 2023.

[2] N. Butt, V. Chandrasekaran, N. Joshi, B. Nushi, and V. Balachandran, "BenchAgents: Multi-agent systems for structured benchmark creation," *arXiv:2410.22584*, 2024.

[3] S. Xiong, D. Wu, P. Sun, et al., "Benchmark Everything Everywhere All at Once," *arXiv:2606.06462*, 2026.

[4] Y. Li et al., "InfoSynth: Information-guided benchmark synthesis for LLMs," *arXiv:2601.00575*, 2026.

[5] Apple, "Automatic benchmarking of large multimodal models via iterative experiment programming," *arXiv:2406.12321*, 2024.

[6] R. You, H. Cai, C. Zhang, et al., "A Survey on Agent-as-a-Judge," *arXiv:2601.05111*, 2026.

[7] L. Wei et al., "AndroR2: Automated reproduction of Android app crashes," *ICSE*, 2023.

[8] D. Zhao et al., "ReCDroid: Automatically reproducing Android application crashes from bug reports," *ICSE*, 2019.

[9] Y. Li et al., "CrashTranslator: Automatically reproducing mobile app crashes from stack traces," *FSE*, 2024.

[10] X. Li, F. Kaiyom, E. Liu, Y. Mai, P. Liang, and T. Hashimoto, "AutoBencher: Towards declarative benchmark construction," *ICLR*, 2025.

[11] Q. Liu, J. Dineen, Y. Huang, et al., "ArenaBencher: Automatic benchmark evolution via multi-model competitive evaluation," *arXiv:2510.08569*, 2025.

[12] D. White et al., "LiveBench: A challenging, contamination-limited LLM benchmark," *arXiv:2406.19314*, 2024.

[13] Y. Zhang et al., "KBE-DME: Dynamic multimodal evaluation via knowledge enhanced benchmark evolution," *arXiv:2510.21182*, 2025.

[14] Y. Li et al., "Multi-Agent-as-Judge: Aligning LLM-agent-based automated evaluation with multi-dimensional human evaluation," *arXiv:2507.21028*, 2025.

[15] S. Park et al., "GroundEval: A deterministic replacement for LLM-as-Judge in stateful agent evaluation," *arXiv:2606.22737*, 2026.

[16] M. White et al., "Crash reproduction via test case mutation," *FSE*, 2015.

[17] K. Moran et al., "CrashScope: A practical tool for automated testing of Android applications," *ICSE*, 2016.

[18] Z. Liu et al., "Large language model-based seed generation for guided fuzzing," *ICSE*, 2024.

---

## 附录A：基准Schema

```json
{
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "properties": {
        "id": { "type": "string" },
        "source": {
            "type": "object",
            "properties": {
                "repo_url": { "type": "string", "format": "uri" },
                "issue_number": { "type": "integer" },
                "issue_url": { "type": "string", "format": "uri" },
                "pr_url": { "type": "string", "format": "uri" }
            }
        },
        "crash": {
            "type": "object",
            "properties": {
                "type": { "type": "string" },
                "stack_trace": { "type": "string" },
                "repro_steps": { "type": "array", "items": { "type": "string" } },
                "preconditions": { "type": "array", "items": { "type": "string" } },
                "trigger_conditions": { "type": "array", "items": { "type": "string" } },
                "expected_behavior": { "type": "string" },
                "actual_behavior": { "type": "string" }
            }
        },
        "verification": {
            "type": "object",
            "properties": {
                "v1_commit": { "type": "string" },
                "v2_commit": { "type": "string" },
                "v1_crash_confirmed": { "type": "boolean" },
                "v2_crash_resolved": { "type": "boolean" },
                "repro_script_path": { "type": "string" },
                "repro_attempts": { "type": "integer" }
            }
        },
        "fix": {
            "type": "object",
            "properties": {
                "files_changed": { "type": "array", "items": { "type": "string" } },
                "lines_added": { "type": "integer" },
                "lines_deleted": { "type": "integer" },
                "fix_description": { "type": "string" }
            }
        },
        "metadata": {
            "type": "object",
            "properties": {
                "difficulty": {
                    "type": "object",
                    "properties": {
                        "repro_complexity": { "type": "integer", "minimum": 1, "maximum": 5 },
                        "trigger_rarity": { "type": "integer", "minimum": 1, "maximum": 5 },
                        "env_dependency": { "type": "integer", "minimum": 1, "maximum": 5 },
                        "fix_invasiveness": { "type": "integer", "minimum": 1, "maximum": 5 },
                        "overall": { "type": "number", "minimum": 1, "maximum": 5 }
                    }
                },
                "domain": { "type": "string" },
                "crash_type": { "type": "string" },
                "harmonyos_version": { "type": "string" },
                "apk_size_mb": { "type": "number" }
            }
        }
    }
}
```

## 附录B：提示模板

### B.1 Extract Agent——崩溃分类提示

```
你正在分析一个GitHub Issue，判断它是否描述了HarmonyOS应用中的崩溃Bug。

Issue标题：{title}
Issue正文：{body}

请判断：
1. 这是否是崩溃Bug（应用崩溃、冻结或抛出未处理异常）？
2. 它是什么类型的崩溃？
3. 复现步骤是什么？
4. 前置条件是什么？
5. 触发条件是什么？

以JSON格式回答。
```

### B.2 Repro Agent——脚本生成提示

```
你正在为HarmonyOS应用生成自动化测试脚本。

复现步骤：
{repro_steps}

前置条件：
{preconditions}

触发条件：
{trigger_conditions}

生成一个HarmonyOS UI Automator测试脚本，要求：
1. 设置前置条件
2. 执行每个复现步骤
3. 检查崩溃信号（进程死亡、logcat中的异常）

使用HarmonyOS测试API。输出可执行的Python/JS代码。
```

### B.3 Curate Agent——难度评估提示

```
你正在评估复现一个崩溃Bug的难度。

崩溃类型：{crash_type}
复现步骤：{repro_steps}
前置条件：{preconditions}
触发条件：{trigger_conditions}
修复中变更的文件：{files_changed}
变更行数：新增{lines_added}行，删除{lines_deleted}行
所需复现尝试次数：{repro_attempts}

对每个维度进行1-5分评级：
1. 复现复杂度：有多少步骤和条件？
2. 触发稀有度：触发条件有多具体？
3. 环境依赖度：对特定环境的依赖程度？
4. 修复侵入度：修复有多复杂？

提供每个维度的评级和简要理由。
```
