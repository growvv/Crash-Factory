• Service tier set to priority


› 安装 alphaXiv mcp


• It seems like I need to find out how to install alphaXiv MCP, possibly needing to inspect the server or current info. The user is asking about installation,
  so browsing the web might be necessary for the latest details. I could also consider using the terminal for installation steps. I wonder if I should search
  for any specific guides or documentation related to this? Let’s get started on finding that information.

• 我会先确认 alphaXiv MCP 的官方安装方式，然后在本机配置里安装，避免猜错包名或启动命令。

• Searching the web

• Searched the web for alphaXiv MCP server install

• I need to check if I have the Codex installed, and it seems like I should inspect the MCP configuration. The Codex configuration is probably located
  at /.codex/config.toml, but I'm not entirely sure about the format. I’ll need to dig a little deeper to get it right. Let's explore this step by step to see
  what I can find!

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 我找到了 alphaXiv 公开的远程 MCP 端点：https://api.alphaxiv.org/mcp/v1，配置方式是 HTTP transport，后续需要在客户端里完成 OAuth 认证。接下来我检查本机 Codex
  的 MCP 配置位置和现有格式。

• Explored
  └ List .codex
    Search mcp|mcp_servers|mcpServers|alphaxiv in .codex

• I'm noticing that my request seems too broad and is still running. I need to think about whether I should stop it or poll to see if it has completed. If the
  session is still running, I don't want it to continue indefinitely. So, I might need to intervene with a poll or use a control command to stop it. I need to
  figure this out to avoid leaving anything running unnecessarily.

↳ Interacted with background terminal
  └

• Searching the web

• Searched the web for site:alphaxiv.org mcp alphaXiv

• I'm trying to figure out why the search isn't giving me an install option. It seems like I might need to check some documentation pages. Hm, maybe I should
  use curl to access the homepage instead? That could help me find the information I need. I'll have to explore this to see if it leads me in the right
  direction!

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 本机配置是 ~/.codex/config.toml，它是当前 profile 的符号链接。我会只改这个 profile 的配置，并先备份，避免影响其他 profile。

• Explored
  └ Read config.toml

• Ran codex mcp --help
  └ Manage external MCP servers for Codex

    … +26 lines (ctrl + t to view transcript)
      -h, --help
              Print help (see a summary with '-h')

• Ran curl -fsSL https://www.alphaxiv.org/robots.txt | sed -n '1,120p'
  └ User-agent: *
    Allow: /
    … +41 lines (ctrl + t to view transcript)

    Sitemap: https://www.alphaxiv.org/sitemaps/sitemap-index.xml

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 配置里已经有 [mcp_servers.*] 区块，Codex CLI 也支持 codex mcp add/login。我现在确认 add 对 HTTP MCP 的参数格式，然后用 CLI 写入配置。

• Ran codex mcp add --help
  └ Usage: codex mcp add [OPTIONS] <NAME> (--url <URL> | -- <COMMAND>...)

    … +38 lines (ctrl + t to view transcript)
      -h, --help
              Print help (see a summary with '-h')

• Ran codex mcp list
  └ Name             Command                                                                                                       Args
    Env
    … +11 lines (ctrl + t to view transcript)
    NODE_REPL_TRUSTED_BROWSER_CLIENT_SHA256S=*****, NODE_REPL_TRUSTED_CODE_PATHS=*****  -
    enabled  Unsupported

• Ran curl -i -sS https://api.alphaxiv.org/mcp/v1 | sed -n '1,80p'
  └ HTTP/1.1 200 Connection established

    … +24 lines (ctrl + t to view transcript)

    {"error":{"message":"Missing Authorization"}}

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• alphaXiv 端点返回 401 Missing Authorization 和 OAuth metadata，说明地址有效但需要登录。我会先添加 MCP 配置，再尝试启动 codex mcp login alphaxiv。

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 配置已经写入了 alphaxiv。我现在验证列表里是否生效，并检查生成的 TOML 区块。

• Waited for background terminal · cp ~/.codex/config.toml ~/.codex/config.toml.bak.$(date +%Y%m%d%H%M%S) && codex mcp add alphaxiv --url
https://api.alphaxiv.org/mcp/v1

• Ran cp ~/.codex/config.toml ~/.codex/config.toml.bak.$(date +%Y%m%d%H%M%S) && codex mcp add alphaxiv --url https://api.alphaxiv.org/mcp/v1
  └ Detected OAuth support. Starting OAuth flow…
    Authorize `alphaxiv` by opening this URL in your browser:
    … +1 lines (ctrl + t to view transcript)

    Successfully logged in.

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• codex mcp add 已经自动进入 OAuth 流程，并在本地开了回调端口。需要浏览器完成授权；我会打开授权 URL，登录/确认这一步可能需要你在浏览器里操作。

• Ran open
  │ 'https://api.alphaxiv.org/auth/oauth2/authorize?response_type=code&client_id=QWgEWIcSmorSXEqGFwNvWIZYXrYvUafo&state=dqogtAZ4qyS5AGZlQTMbHg&code_challenge=IQoHgq9X7GyyUF7eJBhILo_H72cQBvoeeJZXI5ZCBCo&code_challenge_method=S256&redirect_uri=http%3A%2F%2F127.0.0.1%3A60908%2Fcallback%2FNESivLi33MjG&scope=openid+profile+email+offline_access&resource=https%3A%2F%2Fapi.alphaxiv.org%2Fmcp%2Fv1'
  └ (no output)

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 浏览器已打开授权页面。请在页面里登录并允许 alphaXiv 访问；命令行这边会等待本地回调完成。

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• OAuth 登录已经完成。我做最后一次验证，确认 Codex 能看到 alphaXiv MCP 且认证状态正常。

• Explored
  └ Read config.toml

• Ran codex mcp get alphaxiv
  └ alphaxiv
      enabled: true
    … +4 lines (ctrl + t to view transcript)
      env_http_headers: -
      remove: codex mcp remove alphaxiv

• Ran codex mcp list
  └ Name             Command                                                                                                       Args
    Env
    … +14 lines (ctrl + t to view transcript)
    Name      Url                              Bearer Token Env Var  Status   Auth
    alphaxiv  https://api.alphaxiv.org/mcp/v1  -                     enabled  OAuth

• It looks like the tail command didn’t show the alphaxiv details, which makes me think it might have been inserted earlier. I wonder if using rg (ripgrep)
  with just the configuration would be better for this. I should consider how to set that up properly, checking the configuration settings to make sure
  everything is aligned. Overall, I want to ensure I’m getting the right data this time!

• Explored
  └ Search \[mcp_servers\.alphaxiv\]|api\.alphaxiv in config.toml

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 已安装并完成登录。

  配置位置：~/.codex/config.toml

  新增内容：

  [mcp_servers.alphaxiv]
  url = "https://api.alphaxiv.org/mcp/v1"

  验证结果：codex mcp list 显示 alphaxiv 状态为 enabled，认证为 OAuth。下次启动 Codex 后应该会加载这个 MCP。

─ Worked for 35m 45s ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


› deep research 一下多agent构建mobile app crash bug benchmark 的论文，给我一些insight ，并提出几个新颖的有insight 的idea


• I’m figuring out how to answer a request for the latest research papers. It looks like I need to browse and likely use the web. I must make sure to cite
  everything properly. The user may want this information in Chinese, so I’ll need to keep that in mind. I wonder if I can find papers on alphaXiv, even
  though it’s not a tool I can access directly. I'll search for relevant papers online!

• 我会先查近期关于 mobile app crash、bug benchmark、multi-agent/LLM agents 生成或复现缺陷基准的论文和数据集，再把它们按“已有做法、空白、可做的新方向”整理成可
  执行的研究想法。

• Searching the web

• Searched the web for mobile app crash bug benchmark paper Android crash reproduction dataset LLM agent

• Searching the web

• Searched the web for DroidDefects Android exception bugs benchmark 33 reproducible exceptions test cases

• I need to find the official benchmark for AndroidWorld. It seems like doing a search would be the best way to go about this. I'll look up recent data or
  comparisons that are available, as those should provide valuable insights into the benchmarks I'm seeking. It’s important to find reliable information, so
  focusing on recognized sources will be part of my strategy. Alright, time to get started on that search!

• Searching the web

• Searched the web for AndroidWorld benchmark mobile agents paper tasks apps

• I need to synthesize some information, and I'm thinking that searching for "benchmark construction with agents" might be a good approach. There could be a
  lot of relevant data out there that could help clarify what I'm trying to accomplish. I want to make sure I gather the right information, so researching
  this topic should definitely put me on the right track! Let's see what insights I can find.

• Searching the web

• Searched the web for multi agent LLM software testing benchmark construction bug benchmark paper

• Searching the web

• Searched the web for ReActDroid One Sentence Can Kill the Bug Auto-Replay Mobile App Crashes paper

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 截至 2026-07-04，我没看到一篇正好叫“用 multi-agent 自动构建 mobile app crash bug benchmark”的成熟论文。更准确地说，这个方向处在三个研究流的交叉点：Android
  crash/bug benchmark、LLM/agent bug reproduction、mobile GUI agent benchmark。这里反而有机会。

  相关工作脉络

  1. 传统 Android crash benchmark
      - CrashScope 自动探索 app、触发 crash，并生成截图、复现步骤、stack trace、可 replay 脚本；重点是“发现和报告 crash”。(arxiv.org
        (https://arxiv.org/abs/1706.01130?utm_source=openai))

      - DroidDefects 是 Android exception bug benchmark，包含 33 个可复现异常、测试用例、stack trace、buggy/fixed 版本等。(github.com
        (https://github.com/tingsu/DroidDefects?utm_source=openai))

      - AndroR2 包含 90 个手工复现的 Android bug report，来自 GitHub issue，带复现脚本和元数据。(semanticscholar.org

        (https://www.semanticscholar.org/paper/Andror2%3A-A-Dataset-of-Manually-Reproduced-Bug-for-Wendland-Sun/1eea87b7c797abb96a0984bc263d5f4ff1ea15c8?utm_source=openai))

  2. LLM/agent 做 Android bug replay
      - AdbGPT 用 prompting、few-shot、CoT 从 bug report 自动 replay，报告了 81.3% 成功率。(arxiv.org (https://arxiv.org/abs/2306.01987?utm_source=openai))
      - ReBL 不只抽取 S2R，而是用完整 bug report + feedback loop 复现 Android bug；在 96 个 report 上达到 90.63%。(arxiv.org
        (https://arxiv.org/abs/2407.05165?utm_source=openai))

      - ReActDroid 针对只有一句 crash overview 的报告，尝试从极弱文本自动复现 crash；在 102 个 crash report 上复现 57.8%。(computer.org
        (https://www.computer.org/csdl/journal/ts/2025/04/10869838/2427HSCSf6w?utm_source=openai))

      - TreeMind 把 LLM 和 MCTS 结合，用 Expander/Simulator 两类 agent 在 UI 状态空间里搜索复现路径，评估 93 个真实 bug report。(arxiv.org
        (https://arxiv.org/abs/2509.22431?utm_source=openai))

      - LTGDroid 进一步强调“视觉效果预评估”，构建了 75 个 bug report benchmark，并和 ReBL/AdbGPT 对比。(arxiv.org
        (https://arxiv.org/html/2603.29623v1?utm_source=openai))

  3. mobile agent benchmark
      - AndroidWorld 提供真实 Android emulator 环境、20 个 app、116 个可程序化 reward 的任务。(arxiv.org (https://arxiv.org/abs/2405.14573?utm_source=openai))
      - MobileAgentBench 有 100 个任务、10 个开源 app，评估 mobile LLM agents。(arxiv.org (https://arxiv.org/html/2406.08184v1?utm_source=openai))
      - Mobile-Bench 更偏 general mobile agent，832 条数据，200+ 多 app 协作任务。(aclanthology.org
        (https://aclanthology.org/2024.acl-long.478.pdf?utm_source=openai))

      - AndroidLab 覆盖 9 个常用 app、138 个任务，强调可复现 Android agent 评测环境。(aclanthology.org
        (https://aclanthology.org/2025.acl-long.107.pdf?utm_source=openai))

  4. multi-agent testing 相关但不直接是 crash benchmark
      - Trident/VisionDroid 用 Explorer、Monitor、Detector 三类 agent 检测 non-crash functional bug。(arxiv.org
        (https://arxiv.org/html/2407.03037v2?utm_source=openai))

      - “Breaking Single-Tester Limits” 用 multi-agent LLM 测试多用户移动功能，如聊天、直播、通话。(arxiv.org
        (https://arxiv.org/abs/2506.17539?utm_source=openai))

      - AndroB2O/FBO4A 关注从 bug report 生成 failure-based oracle，152 个 Android reported failures，说明“oracle 质量”正在成为 benchmark
        的核心问题。(conf.researchr.org

        (https://conf.researchr.org/details/ase-2025/ase-2025-papers/85/Generating-Failure-Based-Oracles-to-Support-Testing-of-Reported-Bugs-in-Android-Apps?utm_source=openai))

  核心 Insight

  现在的空白不是“能不能让 agent 点手机”，而是“能不能自动构建可信、可复现、可比较的 crash benchmark”。

  已有工作大多把 benchmark 当评测材料，而不是研究对象。DroidDefects、AndroR2、ReBL、ReActDroid、TreeMind 都依赖较小规模、强人工筛选或已有 report。Mobile agent
  benchmark 又大多评估任务完成，不评估 crash、failure oracle、bug causality。

  一个好 benchmark 至少要有这些东西：buggy/fixed 版本、可复现 action trace、stack trace、环境配置、oracle、最小触发条件、negative control、去重、难度分层。现
  在多数数据集只覆盖其中一部分。

  几个有新意的 Idea

  Idea 1：Multi-Agent Crash Benchmark Foundry

  做一个“benchmark 构建流水线”，不是单个 replay agent。

  角色设计：

  - Miner Agent：从 GitHub issue、release note、commit message、crash logs 挖候选 bug。
  - Reproducer Agent：在 emulator 上探索复现路径。
  - Oracle Agent：判断 crash 是否和 report 对应，而不是任何 crash 都算成功。
  - Minimizer Agent：把 action trace 最小化，去掉无关步骤。
  - Environment Agent：搜索 Android 版本、设备配置、权限、locale、网络状态。
  - Judge Agent：多模型/规则交叉验证，过滤 hallucinated benchmark item。

  贡献点可以写成：第一个自动化构建 Android crash benchmark 的 multi-agent framework。评估指标不是 replay success，而是 benchmark item yield、human validation
  cost、trace minimality、oracle precision、cross-device stability。

  Idea 2：FragBench：面向 Android 碎片化的 crash benchmark

  Android crash 很多不是“固定路径 crash”，而是环境相关：API level、厂商 ROM、屏幕尺寸、权限状态、深色模式、语言、网络、后台限制。

  做法：

  - 同一个 bug 在设备矩阵上运行。
  - 找到 crash 的最小环境谓词，比如 API >= 33 && permission denied && locale=ar.
  - 给每个 benchmark item 标注 environmental sensitivity。
  - 构造 positive/negative device pairs。

  新意：现有 benchmark 多强调 action reproduction，低估 Android fragmentation。这个 benchmark 可以专门挑战 agent 的环境推理能力。

  Idea 3：Causal Crash Witness Benchmark

  不要只给“能 crash 的脚本”，而是给 causal witness：

  每个样本包含：

  - crashing trace；
  - fixed-version non-crashing trace；
  - same-version near-miss trace；
  - stack trace；
  - suspected root cause commit；
  - minimal UI/event delta；
  - oracle explaining why this is the same bug。

  这样可以避免 agent 只学会“点到某个 crash”而不知道是不是目标 bug。论文卖点是把 crash benchmark 从 outcome-level 提升到 causality-level。

  Idea 4：Multi-User / Cross-App Crash Benchmark

  现在很多 mobile crash 发生在复杂交互里：通知跳转、分享 intent、deep link、后台恢复、多账号聊天、通话中切换网络、支付回调、扫码登录。

  用 multi-agent 很自然：

  - Agent A 操作发送端。
  - Agent B 操作接收端。
  - Agent C 控制系统事件：通知、旋转、网络切换、后台清理。
  - Coordinator 保证时序。

  这比单机 GUI replay 更接近真实 crash。可以借鉴 multi-user feature testing，但目标换成 crash benchmark construction。

  Idea 5：Adversarial Bug Report Benchmark

  构建一批“报告质量分层”的 crash benchmark：

  同一个真实 crash，生成/收集多种 report：

  - full S2R；
  - missing steps；
  - one-sentence overview；
  - misleading step；
  - wrong UI label；
  - mixed language；
  - screenshot-only；
  - stack-trace-only。

  然后评估 replay agent 在信息退化下的鲁棒性。ReActDroid 和 TreeMind 已经碰到这个问题，但还没有一个系统 benchmark 专门衡量“report ambiguity tolerance”。

  Idea 6：Benchmark of Benchmark Builders

  更激进一点：不是评测 replay agent，而是评测“agent 构建 benchmark 的能力”。

  任务输入：

  - 一个 GitHub Android repo；
  - issue tracker；
  - commit history；
  - APK build instructions。

  agent 输出：

  - crash benchmark item；
  - replay script；
  - oracle；
  - validation evidence；
  - fixed version comparison。

  评分：

  - 是否真实 crash；
  - 是否对应 issue；
  - 是否可在 fresh machine 复现；
  - 是否有 fixed-version pass；
  - 人工审核成本；
  - 是否去重。

  这个方向很像 SWE-bench 之于 coding agent，但对象换成 mobile crash benchmark curation。很有 paper 潜力。

  我最推荐的论文切入

  题目可以是：

  > CrashBenchForge: Multi-Agent Construction of Reproducible Android Crash Bug Benchmarks

  主张：

  1. 现有 Android crash benchmark 小、人工重、环境信息不足。
  2. 现有 LLM replay 工作把 benchmark 当输入，没解决 benchmark 生产问题。
  3. multi-agent 分工能把“挖掘、复现、验证、最小化、归因、环境搜索”串起来。
  4. 输出一个新的 benchmark，包含 crash trace、oracle、buggy/fixed pair、环境谓词、negative controls。
  5. 证明它能降低人工构建成本，并暴露现有 replay agent 的盲点。

  最关键的 insight：未来 mobile crash benchmark 的价值不在数量，而在“因果可验证 + 环境可复现 + oracle 可执行”。 Multi-agent 的真正作用不是多几个 LLM 投票，而
  是把 benchmark 构建拆成多个可审计、可失败、可交叉验证的工程步骤。

─ Worked for 2m 16s ──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────


› 可以，就做这个题目，针对这个题目，再次进行调研，包括web search以及  alphaxiv mcp，检索论文并分析思路，怎么做 crashbenchforge，multi agent如何设计调度，各自
  如何设计，角度，都需要一些创新点，novelty 还是非常重要，至少需要一个insight 才能写这篇论文，根据检索的论文分析，给我一些具体的idea


• The user is asking for answers in Chinese and wants to search for something specifically related to "alphaxiv mcp." I need to clarify if I should use
  alphaXiv MCP tools. Maybe the available tools aren't fully exposed via MCP. I might consider calling a list or search for MCP resources. It seems like
  exploring tool search options, alongside web resources, would be wise to ensure I can provide the best information available.

• 我会把调研收窄到 CrashBenchForge 这个题目：先查 Android crash/replay/benchmark 的代表论文，再用 alphaXiv MCP 看相关 arXiv/alphaXiv 论文讨论和近作，最后把
  novelty 压到能写成论文主线的几个具体设计。

• 当前工具发现只暴露了 node_repl，没有直接暴露 alphaXiv 的 MCP search 工具。我会用已配置的 alphaXiv HTTP MCP 做一次协议级探测；如果没有可直接调用工具，就用
  alphaXiv/arXiv 网页和 API 作为等价检索来源，并明确区分来源。

• Ran codex mcp list && codex mcp get alphaxiv
  └ Name             Command                                                                                                       Args
    Env
    … +22 lines (ctrl + t to view transcript)
      env_http_headers: -
      remove: codex mcp remove alphaxiv

• I need to dig into the web search details. It seems like the search results came back empty? That's puzzling. Maybe the tool isn't displaying correctly. I
  might need to use a different approach. The search_query returned blank, which feels a bit odd. I'll consider trying specific domains like arxiv to see if I
  can find the information I need. It’s important that I get this sorted out!

• Searching the web

• Searched the web for CrashScope Android crash reproduction arXiv

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 检索已经确认一个关键事实：相关论文主要在“复现 bug”而不是“构建 benchmark”。我还会补齐数据集、oracle、mobile-agent benchmark、multi-agent testing 四块，否则
  novelty 会容易和 AdbGPT/ReBL/TreeMind 撞车。

• Called codex.list_mcp_resources({})
  └ {"resources": []}

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 当前会话没有把 alphaxiv 注册成可直接枚举的 MCP resource/tool，所以我无法像内置 MCP 那样直接调用它的工具；但本机配置和 OAuth 是正常的。我会继续用 alphaXiv/
  arXiv 页面检索来覆盖同一批论文，并在结论里注明这个限制。

• I need to collect sources, and it looks like a web search didn’t yield much, so maybe I can use a browser to search open URLs directly for known arXiv
  papers. It feels a bit challenging, but I know I need to be specific in my search to find what I'm looking for. Alright, let's see if I can make this work!
  I just want to ensure I get reliable information.

• Searching the web

• Searched the web for 2407.05165 ReBL Android bug report reproduction

• Searching the web

• Searched the web for DroidDefects Android exception bugs benchmark reproducible exceptions

• Searching the web

• Searched the web for site:alphaxiv.org/overview 2407.05165 ReBL

• Searching the web

• Searched the web for https://www.alphaxiv.org/overview/2407.03037

• Searching the web

• Searched the web for MobileAgentBench benchmark mobile LLM agents Android tasks paper

• Searching the web

• Searched the web for Generating Failure-Based Oracles Android reported bugs ASE 2025 AndroB2O FBO4A

• I need to incorporate some findings regarding crash reporting and benchmarks. CrashScope is good for crash detection, and DroidDefects has a high benchmark
  with reproducible results. AndroR2 showed a decent amount of manually reproduced reports. However, there are several gaps, like missing environments in 180
  bug reports. Also, I need to ensure quality metrics are included for benchmarks. My current design involves using various inputs like GitHub issues and
  crash analytics to generate a useful output schema.

  Planning pilot project

  I’m considering a manageable pilot project with 30 apps and a mining of 200 candidates, aiming to target 50 certified crash items. I need to compare this to
  several baselines: single agent, ReBL-style replay, and CrashScope random, among others. There are some research questions to consider as well. I should
  ensure the final documentation is in Chinese and include a note about alphaXiv. I'll also need to link to my sources without making it too verbose.

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────

• 下面是针对 CrashBenchForge: Multi-Agent Construction of Reproducible Android Crash Bug Benchmarks 的再次调研和具体论文思路。

  说明：我检查了本机 alphaxiv MCP 配置，已启用 OAuth，但当前会话没有暴露可直接调用的 alphaXiv MCP tool/resource。因此这次 alphaXiv 部分主要使用 alphaXiv 页面
  与 arXiv/web search 交叉检索，例如 AndroidWorld 和 Trident 的 alphaXiv overview；没有直接调用到 MCP 工具接口。

  1. 相关论文地图

  核心结论：现在已有工作主要在做 bug replay / mobile agent benchmark / crash discovery，但几乎没有把“自动构建可信 crash benchmark”作为主要研究对象。

  代表工作：

  - CrashScope：自动探索 Android app，触发 crash，并生成截图、复现步骤、stack trace、可 replay 脚本。它是 crash discovery/reporting 工具，不是 benchmark
    construction pipeline。(arXiv (https://arxiv.org/abs/1706.01130))

  - DroidDefects：Android exception bug benchmark，包含 33 个可复现异常、test cases、stack traces、buggy/fixed versions，另有 3,696 个 ground-truth
    exceptions。(GitHub (https://github.com/tingsu/DroidDefects), paper PDF (https://lingling-fan.github.io/llfan_files/tse2020-study.pdf))

  - AndroR2：90 个人工复现 Android bug reports，其中 23 个 crash，67 个 non-crash，带 APK、reproduction script、metadata。(arXiv PDF
    (https://arxiv.org/pdf/2106.08403))

  - AdbGPT：用 prompt/few-shot/CoT 从 bug report 自动 replay Android bug，报告 81.3% 成功率。(arXiv (https://arxiv.org/abs/2306.01987))
  - ReproBot：NLP + RL 自动复现 Android bug reports，77 个真实 bug report 上复现约 74%。(artifact (https://github.com/USC-SQL/ReproBot-Artifact), paper PDF
    (https://zhaoxu-zhang.github.io/files/issta2023.pdf))

  - ReBL：不用显式 S2R 抽取，而是利用 whole bug report + feedback loop 复现，96 个 Android bug reports 上 90.63%。(arXiv (https://arxiv.org/abs/2407.05165))
  - ReActDroid：从 one-sentence crash overview 自动 replay crash，102 个 crash reports 上成功 57.8%。(IEEE (https://ieeexplore.ieee.org/document/10869838/),
    GitHub (https://github.com/wuchiuwong/ReActDroid/))

  - TreeMind：LLM + MCTS，在 UI 状态空间中搜索 Android bug reproduction path。(arXiv HTML (https://arxiv.org/html/2509.22431v2))
  - LTGDroid：先执行当前页面所有可能 UI action，记录 visual effects，再让 LLM 选路径；75 个 bug reports 上 87.51%。(arXiv (https://arxiv.org/abs/2603.29623))
  - AndroidWorld / AndroidLab / MobileAgentBench / Mobile-Bench：评估 mobile agents 的任务完成能力，不关注 crash benchmark 的因果性、fixed
    version、oracle、环境谓词。(AndroidWorld (https://arxiv.org/abs/2405.14573), alphaXiv overview (https://www.alphaxiv.org/overview/2405.14573), AndroidLab
    (https://aclanthology.org/2025.acl-long.107/), MobileAgentBench (https://arxiv.org/abs/2406.08184), Mobile-Bench (https://arxiv.org/abs/2407.00993))

  - Trident / VisionDroid：MLLM multi-agent 检测 non-crash functional bugs，Explorer/Monitor/Detector 架构很值得借鉴，但目标不是 crash benchmark
    construction。(arXiv HTML (https://arxiv.org/html/2407.03037v2), alphaXiv overview (https://www.alphaxiv.org/overview/2407.03037))

  - AndroB2O / FBO4A：从 Android bug reports 生成 failure-based oracles，152 个 reported failures 上 61.2% oracle 有效。说明 “oracle synthesis” 正在变成
    benchmark 可信度核心。(ASE 2025
    (https://conf.researchr.org/details/ase-2025/ase-2025-papers/85/Generating-Failure-Based-Oracles-to-Support-Testing-of-Reported-Bugs-in-Android-Apps))

  2. 可以打的核心 Gap

  已有工作问的是：

  > 给定一个 bug report，agent 能不能复现？

  CrashBenchForge 应该问：

  > 给定 app repo / issue tracker / release history，multi-agent 能不能自动产出一个“可验证、可复现、可比较”的 crash benchmark item？

  这是不同问题。前者是 replay problem，后者是 benchmark certification problem。

  现有 benchmark 的弱点：

  - 很多靠人工筛选，规模扩展困难。
  - crash oracle 往往太粗：只看 app 是否崩溃，不能证明是目标 bug。
  - environment 信息不完整：Android API、权限、locale、屏幕、网络、深色模式、后台状态经常决定 crash。
  - 少 fixed-version check / negative control / near-miss trace。
  - replay trace 不一定最小，可能包含偶然步骤。
  - 缺少 benchmark construction 的质量指标，例如 yield、human validation cost、trace minimality、cross-device stability、target-bug precision。

  3. 最重要的 Insight

  我建议论文主 insight 写成：

  > Android crash benchmark construction is not just finding a crashing trace; it is certifying a causal crash witness under UI and environment uncertainty.

  中文说就是：一个 crash benchmark item 的价值不在于“能让 app 崩一次”，而在于它能证明这个 crash 是某个目标 bug 在某个最小环境条件下由某个最小交互序列导致的。

  这个 insight 可以支撑整篇论文的 novelty。

  因此 CrashBenchForge 的核心产物不是普通 replay script，而是：

  > Causal Crash Certificate，CCC

  每个 benchmark item 包含：

  - buggy APK / commit；
  - fixed APK / commit；
  - original issue / crash report / commit evidence；
  - minimal action trace；
  - stack trace fingerprint；
  - environment predicate；
  - positive reproduction evidence；
  - fixed-version non-crash evidence；
  - near-miss trace；
  - negative environment controls；
  - executable oracle。

  这比 AndroR2/DroidDefects/ReBL 数据集更强，也和 AdbGPT/ReBL/ReActDroid 这种 replay tool 拉开距离。

  4. CrashBenchForge 系统设计

  整体是一个 blackboard + verifier-driven multi-agent pipeline。

  输入：

  - GitHub repo；
  - issues / PRs / commits / releases；
  - APKs 或可 build source；
  - optional: user crash logs, Play Store reviews, CI logs。

  输出：

  - certified crash benchmark items；
  - replay scripts；
  - Docker/emulator config；
  - oracle；
  - metadata；
  - benchmark quality report。

  Agent 设计：

  1. Bug Candidate Miner Agent

  职责：从 issues、PR、commit message、release notes 中找 crash candidates。

  信号：

  - issue title/body 包含 crash、exception、NPE、ANR、force close、stack trace；
  - commit message 包含 fix crash、fix NPE；
  - diff 涉及 lifecycle、adapter、fragment、permission、intent、null handling；
  - issue 和 commit 时间相邻。

  输出：candidate tuple：

  (repo, issue_id, suspected_buggy_version, suspected_fixed_version, textual_evidence, stack_evidence, confidence)

  创新点：不只是 keyword mining，而是要求 Miner 产出 temporal evidence chain：issue -> discussion -> fix commit -> release。

  2. Version & Build Resolver Agent

  职责：定位 buggy/fixed APK。

  策略：

  - 优先找 GitHub release APK；
  - 否则 checkout tags/commits build；
  - 若 build 失败，自动修 Gradle/JDK/SDK 兼容；
  - 记录 build provenance。

  输出：

  buggy.apk, fixed.apk, build recipe, dependency lock, sdk version

  这个 agent 很关键，因为 benchmark construction 最大瓶颈经常不是 replay，而是版本复原。

  3. Environment Synthesizer Agent

  职责：搜索环境配置。

  维度：

  - Android API level；
  - device profile；
  - screen size / density；
  - locale；
  - dark mode；
  - permissions granted/denied；
  - network online/offline；
  - rotation；
  - background/foreground；
  - battery saver；
  - notification/deep link state。

  核心算法：environment delta debugging。

  先广泛搜索能触发 crash 的环境，再最小化成谓词：

  API >= 33 AND permission.POST_NOTIFICATIONS = denied AND locale = ar

  这是很强的 novelty。现有 replay 工作大多默认单一 emulator。

  4. Reproducer Agent

  职责：找 action trace。

  建议别只用单 LLM。用混合搜索：

  - LLM 根据 report/issue 规划 high-level route；
  - GUI crawler 做 candidate action expansion；
  - MCTS / beam search 做 path exploration；
  - visual-effect pre-assessment 借鉴 LTGDroid；
  - history abstraction 借鉴 Trident Monitor。

  状态表示：

  s = screenshot + view hierarchy + activity + logcat summary + action history + issue goal

  动作：

  tap, long_tap, type, swipe, back, rotate, grant/deny permission, open notification, send intent, toggle network

  5. Crash Triage & Dedup Agent

  职责：判断 crash 是否是目标 crash，而不是随机 crash。

  使用：

  - exception type；
  - top stack frames；
  - package frame ratio；
  - method/class overlap with fix diff；
  - issue text / stack trace semantic match；
  - crash timing relative to action.

  输出：

  target_match_score
  stack_fingerprint
  dedup_cluster_id

  6. Causal Verifier Agent

  这是论文最重要的 agent。

  验证条件：

  - buggy version + trace + env -> crash；
  - fixed version + same trace + same env -> no same crash；
  - buggy version + near-miss trace -> no crash；
  - buggy version + altered env -> no crash or different behavior；
  - crash stack overlaps issue/fix evidence。

  这一步把“发现 crash”升级为“认证 crash benchmark”。

  7. Trace Minimizer Agent

  职责：最小化 trace。

  算法：

  - action-level ddmin；
  - input simplification；
  - wait-time reduction；
  - environment predicate minimization；
  - optional UI state equivalence checking。

  输出：

  minimal_trace
  removed_actions
  minimality_confidence

  8. Oracle Synthesizer Agent

  生成 executable oracle，而不是自然语言判断。

  Crash benchmark 的 oracle 可以多层：

  assert app_process_died()
  assert exception_type == "NullPointerException"
  assert stack_fingerprint_similarity >= 0.8
  assert top_app_frame in suspected_fix_files
  assert fixed_version_does_not_show_same_fingerprint()

  如果结合 AndroB2O/FBO4A 的思路，可以把 oracle 写成 failure-based oracle。

  9. Adversarial Judge Agent

  职责：专门找 benchmark item 的问题。

  它尝试反驳：

  - 这个 crash 是否和 issue 无关？
  - trace 是否不稳定？
  - fixed version 是否只是隐藏了路径？
  - 环境谓词是否过拟合？
  - 是否和已有 item 重复？
  - 是否依赖外部服务状态？

  只有 Judge 无法反驳的 item 才进入 benchmark。

  5. 调度方式

  不要做简单串行 multi-agent。建议设计成 certification-driven scheduler。

  流程：

  Candidate Mining
    -> Version Resolution
    -> Parallel Reproduction Search
         action search
         environment search
         report interpretation
    -> Crash Triage
    -> Causal Verification
    -> Trace/Env Minimization
    -> Oracle Synthesis
    -> Adversarial Judging
    -> Benchmark Packaging

  调度策略：

  - Blackboard 保存所有 evidence。
  - 每个 candidate 有一个 certification score。
  - Scheduler 根据当前短板分配 agent：
      - 有 crash 但不匹配 stack -> 调 Triage/Reproducer；
      - trace 成功但 fixed 也 crash -> 调 Judge/Miner 重新归因；
      - 只在一个设备成功 -> 调 Environment Synthesizer；
      - trace 太长 -> 调 Minimizer；
      - oracle 不稳定 -> 调 Oracle Agent。

  - 用 budget-aware multi-armed bandit 分配搜索资源：高置信 issue 多给复现预算，低置信快速淘汰。

  这比普通 “planner + executor + critic” 更像研究贡献。

  6. 具体 Novelty 选项

  我建议主打 3 个 novelty，够写一篇强 paper。

  Novelty A：Causal Crash Certificate

  每个 crash benchmark item 必须通过：

  Crash on buggy
  No same crash on fixed
  No same crash on near-miss trace
  No same crash under minimized negative env
  Stack/fix/report evidence aligned

  这解决“任意 crash 都算成功”的问题。

  Novelty B：Environment Predicate Mining

  把 Android fragmentation 从 nuisance 变成 benchmark 维度。

  输出不是一句“在 Pixel API 34 上复现”，而是：

  minimal environment condition = API 31-34 + denied camera permission + rotation landscape

  这会让 benchmark 更有 insight，也能解释为什么很多 replay agent 表面失败。

  Novelty C：Adversarial Benchmark Construction

  multi-agent 不只是协作，而是 Proposer vs Falsifier。

  - Proposer agents 负责挖掘、复现、最小化；
  - Falsifier agents 负责证明 item 不可靠；
  - 通过反驳的 item 才进入 benchmark。

  这在 benchmark construction 里很新，也容易写成方法论。

  7. 可以落地的实验设计

  RQ 可以这样设计：

  - RQ1：CrashBenchForge 能自动构建多少 certified crash benchmark items？
      - 指标：candidate-to-certified yield、人工审核时间、每个 item 平均成本。

  - RQ2：Causal Crash Certificate 是否提升 benchmark 可信度？
      - 对比：只用 crash detection vs 加 fixed check vs 加 near-miss/env controls。

  - RQ3：Environment Predicate Mining 发现了多少环境敏感 crash？
      - 指标：单环境漏报率、最小环境谓词大小、cross-device stability。

  - RQ4：multi-agent 分工是否必要？
      - ablation：无 Environment Agent、无 Judge Agent、无 Minimizer、single-agent replay。

  - RQ5：新 benchmark 是否暴露现有 replay agents 的盲点？
      - 跑 AdbGPT/ReBL/ReActDroid-style baseline，看它们在 CCC items 上的 target-bug success，而不是普通 crash success。

  8. 初版 Benchmark 构建范围

  建议先做可控版本：

  - 选择 30-50 个开源 Android apps；
  - 来源：F-Droid + GitHub release 有 APK 的项目；
  - mining 500-1000 个 crash-related issues/commits；
  - 目标产出 50-100 个 certified crash items；
  - 每个 item 包含 buggy/fixed APK、trace、oracle、env predicate、near-miss trace。

  不要一开始追求大规模。强 benchmark paper 更看重 item 质量和验证协议。

  9. 最像论文贡献的表述

  可以写成：

  > We present CrashBenchForge, the first multi-agent framework that automatically constructs causally certified Android crash benchmarks from open-source
  > development artifacts.

  Contributions：

  1. 提出 Causal Crash Certificate，定义 crash benchmark item 的可信标准。
  2. 提出 multi-agent benchmark construction pipeline，覆盖 mining、version recovery、reproduction、environment search、triage、minimization、oracle
     synthesis、adversarial validation。

  3. 提出 environment predicate mining，系统刻画 Android crash 的环境敏感性。
  4. 构建一个新的 Android crash benchmark，并用它评估现有 replay/mobile agents，展示它们在 target-crash certification 上的不足。

  最强主线就是：不是再做一个 replay agent，而是做一个能自动生产“可因果验证”的 crash benchmark 的 agentic foundry。

─ Worked for 3m 08s 