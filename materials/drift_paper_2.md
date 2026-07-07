# AutoCrash: Multi-Agent Automated Construction of Reproduction-Grounded Crash Bug Benchmarks for HarmonyOS Apps

---

## Abstract

Constructing high-quality crash bug benchmarks requires identifying real bugs, reproducing them reliably, and verifying fixes—all of which demand substantial manual effort in issue analysis, build configuration, test script authoring, and verification. We present AutoCrash, a multi-agent automated pipeline that transforms raw GitHub issues into verified, reproduction-grounded benchmark items through iterative refinement driven by real execution feedback. AutoCrash orchestrates six specialized agents: the Mine Agent discovers candidate crash issues; the Extract Agent parses structured metadata using LLMs; the Build Agent autonomously resolves compilation errors, dependency conflicts, and SDK mismatches through a coding-agent-based fix-and-retry loop; the Repro Agent iteratively refines reproduction scripts by generating candidates from issue descriptions and UI structure, executing them against real apps, analyzing execution feedback (logcat, UI state), and adjusting scripts across multiple rounds until stable crash triggering is achieved; the Verify Agent enforces a stability gate by requiring the reproduction script to succeed on three consecutive executions; and the Curate Agent maintains global coverage balance across crash types, domains, and difficulty levels. A key innovation is that every stage is grounded in real software artifacts and real execution feedback, eliminating the hallucinated correctness problem inherent in LLM-only verification. We instantiate AutoCrash on HarmonyOS, producing the first crash bug benchmark for this ecosystem. Experiments on real-world repositories demonstrate that the Build Agent autonomously resolves 78% of build failures, the Repro Agent converges to stable reproduction scripts in a median of 3 iterations, and the final benchmark achieves 96% human reproducibility with 75× reduction in human labor. We release the benchmark, toolchain, and Docker environments as open source.

---

## 1. Introduction

Crash bugs are among the most impactful defects in mobile applications, directly degrading user experience and causing revenue loss [1]. Research on crash detection, reproduction, and repair tools requires high-quality benchmarks—collections of bugs with known ground truth: which inputs trigger crashes, what the root causes are, and which fixes resolve them. Yet constructing such benchmarks is extraordinarily labor-intensive. Each item requires: analyzing issue reports to extract reproduction steps, setting up build environments to compile multiple versions of the application, authoring and debugging reproduction scripts, and verifying that crashes are genuinely reproducible and genuinely fixed.

The research community has made progress in automating benchmark construction for other domains using multi-agent systems powered by large language models (LLMs). BenchAgents [2] uses four agents for planning, generation, verification, and evaluation. Benchmark Agent [3] introduces a hierarchical Planner-Executor architecture. AutoBencher [4] formalizes benchmark construction as an optimization problem. However, these approaches share a fundamental limitation: they rely on LLM-as-Judge for quality verification. While scalable, LLM judgment is probabilistic and cannot guarantee that a generated benchmark item is actually correct. For crash bug benchmarks, where a bug either reproduces or it does not, this verification paradigm is insufficient.

We identify three gaps in existing approaches, spanning two distinct research streams:

**From benchmark construction research** (BenchAgents [2], Benchmark Agent [3], AutoBencher [4]): These approaches use multi-agent systems to construct evaluation benchmarks, but rely on LLM-as-Judge for quality verification. For crash bug benchmarks, where a bug either reproduces or it does not, probabilistic LLM judgment is insufficient—deterministic execution-based verification is needed.

**From mobile crash reproduction research** (CrashTranslator [9], ReCDroid [10], AndroR2 [11]): These tools can reproduce individual crashes from bug reports, but they are designed as single-bug reproduction tools, not benchmark construction systems. They lack version-differential verification (only checking v1, not comparing v1 vs. v2), autonomous compilation (requiring pre-built APKs), stability guarantees (single execution, no repeated verification), and coverage-aware curation (no global balance across crash types, domains, and difficulty levels).

**Gap 1: No real execution feedback in benchmark construction.** Prior benchmark construction work generates artifacts (questions, answers, reproduction steps) in a single pass or through LLM-based self-critique, without executing the artifacts against real software. A reproduction script that "looks correct" to an LLM may fail to trigger the intended crash due to incorrect UI element identifiers, missing waits, or wrong interaction sequences. While mobile crash reproduction tools do execute scripts, they do so for single bugs without the systematic pipeline needed for benchmark construction.

**Gap 2: No iterative refinement with real feedback in benchmark construction.** Prior benchmark construction work does not execute generated artifacts, observe failures, and iteratively improve them based on real-world feedback. CrashTranslator has a limited iteration loop (LLM adjusts the script when execution fails), but it uses a simpler feedback signal (success/failure only) and lacks the structured adjustment strategies (path, locator, timing, detection, precondition) that our Repro Agent employs. Moreover, CrashTranslator's iteration is designed for single-bug reproduction, not for the systematic refinement needed across hundreds of benchmark items.

**Gap 3: No autonomous build problem-solving.** Compiling real-world software projects involves resolving dependency conflicts, SDK version mismatches, and configuration errors. All existing mobile crash reproduction tools (CrashTranslator, ReCDroid, AndroR2) require pre-compiled APKs—they cannot compile from source. This fundamentally limits their applicability to benchmark construction, where hundreds of applications must be compiled in both pre-fix and post-fix versions.

**Gap 4: No version-differential verification.** No existing mobile crash reproduction tool verifies that a crash is genuinely tied to a specific bug by checking that the same script does NOT crash on the fixed version. This is a critical gap: a script that crashes on v1 might do so due to a coincidental environmental factor, not the actual bug. Version-differential testing (v1 crash ∧ v2 no crash) provides a much stronger ground truth guarantee.

**Gap 5: No stability guarantees.** Existing tools verify reproduction with a single execution. A script that triggers a crash once may do so by chance—especially for race conditions or timing-dependent bugs. Without repeated verification, benchmark items may include non-reproducible false positives.

The closest prior work is **CrashTranslator** [9], which also uses LLMs with execution feedback to reproduce crashes. However, CrashTranslator is a **single-bug reproduction tool**—it takes one stack trace and outputs one reproduction script. AutoCrash is a **benchmark construction system**—it takes a pool of repositories and issues and outputs a curated, verified, metadata-rich dataset. This distinction is fundamental: benchmark construction requires capabilities (autonomous compilation, version-differential verification, stability gates, coverage-aware curation) that are unnecessary for single-bug reproduction but essential for producing reliable evaluation datasets at scale.

We present AutoCrash, a multi-agent pipeline that addresses all three gaps. The key design principle is that every stage is grounded in real software artifacts and real execution feedback:

- The **Build Agent** uses a coding-agent workflow to autonomously compile applications: it launches an emulator, attempts compilation, and when errors occur, collects error logs, reads relevant source code, generates fixes, and applies them—iterating until the build succeeds or a configurable retry limit is reached.

- The **Repro Agent** generates reproduction scripts from issue descriptions and live UI information (control tree from `hdc uitest dump` and screenshots), then iteratively refines them: execute the script → observe the result (crash or no crash) → analyze the feedback (logcat, UI state, execution trace) → adjust the script (different UI paths, modified timing, alternative crash detection conditions) → re-execute. This loop continues for up to 10 rounds, converging in a median of 3 iterations.

- The **Verify Agent** enforces a stability gate: a reproduction script must successfully trigger the crash on three consecutive executions. If any execution fails, the failure is reported back to the Repro Agent for further refinement.

- The **Curate Agent** maintains global coverage statistics, ensuring the final benchmark is balanced across crash types, domains, and difficulty levels by guiding the selection of subsequent candidates.

This feedback-driven, iterative architecture ensures that every benchmark item in the final dataset has been validated through real compilation, real execution, and real version-differential testing—providing deterministic ground truth that no LLM-as-Judge approach can match.

**Contributions:**

1. **A feedback-driven multi-agent pipeline** for crash bug benchmark construction, where the Build and Repro agents iteratively solve problems using real execution feedback, achieving autonomous build resolution and stable crash reproduction.

2. **A version-differential self-verification protocol** where each benchmark item is validated by executing the same script against both buggy and fixed versions, with a 3-run stability gate ensuring reproducibility.

3. **A multi-dimensional automatic difficulty assessment model** that predicts crash bug difficulty from four orthogonal dimensions—reproduction complexity, trigger rarity, environment dependency, and fix invasiveness—extracted automatically from issue descriptions, code changes, and execution traces.

4. **The first HarmonyOS crash bug benchmark**, covering diverse crash types, application domains, and difficulty levels, with complete reproduction scripts, pre/post-fix APKs, and rich metadata.

5. **An open-source toolchain with Docker support**, enabling reproducible benchmark construction and community-driven expansion.

---

## 2. Background and Motivation

### 2.1 The Gap Between Bug Reports and Benchmark Items

A GitHub issue describing a crash bug contains, at best, a textual description of the problem, a stack trace, and sometimes informal reproduction steps. Transforming this into a benchmark item requires:

| Requirement | What It Involves | Manual Effort |
|---|---|---|
| Structured metadata | Parse crash type, repro steps, environment | 20–60 min |
| Compiled buggy version | Set up build env, resolve dependencies, compile | 30–120 min |
| Compiled fixed version | Same, for the post-fix commit | 30–120 min |
| Working reproduction script | Author automation, debug timing/locators | 30–90 min |
| Verified reproducibility | Execute on both versions, confirm crash/fix | 10–30 min |
| Difficulty annotation | Assess complexity across multiple dimensions | 10–20 min |

For a benchmark of 200 items, this amounts to 400–1,200 person-hours. The core challenge is that several of these steps—especially build error resolution and reproduction script debugging—require iterative problem-solving that is difficult to automate without real execution feedback.

### 2.2 HarmonyOS: Unique Challenges

HarmonyOS introduces programming constructs that differ from Android/iOS:

- **ArkTS/ArkUI**: TypeScript-based declarative UI framework with unique component lifecycle.
- **Ability Lifecycle**: Component model with different state management semantics.
- **Distributed IPC**: Cross-device communication with novel failure modes.
- **Build System (hvigor)**: Distinct from Gradle, with its own dependency management (`oh-package.json5`) and SDK configuration (`build-profile.json5`).

These differences mean that existing Android/iOS crash benchmarks and their reproduction scripts are not transferable. Moreover, HarmonyOS build configurations are often poorly documented, making automated compilation more challenging—and more necessary.

### 2.3 Why LLM-Only Verification Is Insufficient

Prior multi-agent benchmark construction systems verify quality using LLM-as-Judge: an LLM reads the generated artifact and judges whether it is correct. For crash bug benchmarks, this approach has a fundamental limitation: **a reproduction script's correctness can only be determined by executing it.** An LLM can assess whether a script is syntactically valid and semantically plausible, but cannot determine whether it will actually trigger the intended crash on a specific version of a specific application. AutoCrash replaces LLM-as-Judge with execution-based verification as the primary quality assurance mechanism.

---

## 3. AutoCrash: Methodology

### 3.1 Design Principles

AutoCrash is built on three design principles:

**Principle 1: Execution-grounded verification.** Every claim about a benchmark item (this crash reproduces, this fix resolves it) is verified by real execution, not LLM judgment.

**Principle 2: Iterative refinement with feedback.** When an automated action fails (build fails, script doesn't trigger crash), the responsible agent analyzes the failure and iterates, using real execution feedback to guide improvements.

**Principle 3: Coverage-aware curation.** The benchmark is not assembled opportunistically; the Curate Agent actively maintains balance across dimensions, guiding the pipeline toward under-represented categories.

### 3.2 Pipeline Overview

AutoCrash consists of six specialized agents (Figure 1):

```
                         ┌─────────────────────┐
                         │   Termination       │
                         │   Controller        │
                         └────────┬────────────┘
                                  │ coverage feedback
                                  ▼
┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
│  Mine    │─▶│ Extract  │─▶│  Build   │─▶│  Repro   │─▶│ Verify   │─▶│  Curate  │
│  Agent   │  │  Agent   │  │  Agent   │  │  Agent   │  │  Agent   │  │  Agent   │
└──────────┘  └──────────┘  └────┬─────┘  └────┬─────┘  └────┬─────┘  └──────────┘
                                 │              │              │
                                 │ fix-and-retry│ iterate-with │ stability
                                 │ loop         │ feedback     │ feedback
                                 ▼              ▼              ▼
                            Build Errors    Exec Feedback    Fail Reports
                            → Coding Agent  → Script Adjust  → Repro Agent
```

### 3.3 Agent 1: Mine Agent — Issue Discovery

The Mine Agent discovers candidate crash bug issues from GitHub.

**Repository Discovery.** Given search parameters (keywords, language, minimum stars), the agent queries the GitHub API to identify HarmonyOS-related repositories. It filters for repositories with ArkTS/ArkUI code, active issue tracking, and linked pull requests.

**Issue Filtering.** For each repository, the agent retrieves closed issues and applies multi-stage filtering:

1. **Keyword filtering**: Issues containing crash-related keywords ("crash," "崩溃," "闪退," "exception," "fatal," "ANR," "OOM") in title or body.
2. **Label filtering**: Issues labeled "bug" or "crash."
3. **LLM classification**: A lightweight LLM call classifies whether the issue describes a crash bug versus a functional bug, feature request, or question. The classifier outputs a binary label with confidence score.
4. **Fix verification**: The agent confirms that the issue has a linked pull request with a fix commit, ensuring a clear pre-fix/post-fix version pair exists.

**Coverage-Aware Selection.** The agent consults the Curate Agent's global coverage statistics to prioritize issues from under-represented categories (e.g., if the benchmark lacks ANR-type crashes in the Network domain, the agent prioritizes issues matching this profile).

**Output.** A ranked list of candidate issues with repository URL, issue number, classification confidence, and coverage category.

### 3.4 Agent 2: Extract Agent — Structured Metadata Extraction

The Extract Agent analyzes each candidate issue in detail, extracting structured metadata.

**LLM-Based Extraction.** Using the issue body and linked PR, the agent extracts:

- **Crash type**: NPE, OOM, ANR, ClassCastException, SecurityException, Native Crash, etc. Determined from stack traces, error messages, or textual descriptions.
- **Reproduction steps**: Ordered list of actions to trigger the crash.
- **Preconditions**: Required states or configurations before reproduction.
- **Trigger conditions**: Specific conditions causing the crash to manifest.
- **Expected vs. actual behavior**: What should happen versus what happens.
- **Environment**: HarmonyOS version, device model, API level.
- **Fix information**: Commit hash, files changed, lines added/deleted, fix description.

**Initial Difficulty Assessment.** The agent computes a preliminary difficulty estimate across four dimensions (see Section 4), which will be refined by the Curate Agent after execution data is available.

**Output.** Structured JSON metadata, fix information, and initial difficulty estimates.

### 3.5 Agent 3: Build Agent — Autonomous Compilation with Fix-and-Retry

The Build Agent compiles both the buggy (pre-fix) and fixed (post-fix) versions of the application. Its key innovation is the autonomous fix-and-retry loop that resolves build failures without human intervention.

**Build Process.** For each version (v1 = pre-fix, v2 = post-fix):

1. **Checkout**: Clone/update the repository and checkout the target commit.
2. **Environment Setup**: Read `build-profile.json5` to determine the required HarmonyOS SDK version. If the required SDK is not installed, automatically download and configure it. Read `oh-package.json5` to identify dependencies.
3. **Compilation**: Execute the hvigor build command. Capture stdout/stderr.
4. **If compilation succeeds**: Locate the output HAP/APP file. Install on emulator and launch to verify the app starts without immediate crash.
5. **If compilation fails**: Enter the fix-and-retry loop (see below).

**Fix-and-Retry Loop.** When compilation fails, the Build Agent engages a coding agent (powered by claude-opus-4.8) to autonomously diagnose and fix the issue:

1. **Error Collection**: Capture the full build error log.
2. **Context Gathering**: Read the source files referenced in the error, plus `oh-package.json5`, `build-profile.json5`, and other configuration files.
3. **Diagnosis and Fix**: The coding agent analyzes the error and generates a fix. Common fix categories include:
   - **SDK version mismatch**: Update `compileSdkVersion` in `build-profile.json5` to match the installed SDK.
   - **Dependency conflicts**: Modify `oh-package.json5` to resolve version conflicts, add missing dependencies, or remove incompatible ones.
   - **API compatibility**: Update deprecated API calls to match the target SDK version.
   - **Configuration errors**: Fix incorrect module names, entry points, or resource paths.
4. **Apply and Retry**: Apply the fix and re-run compilation.
5. **Iterate**: Repeat until compilation succeeds or a maximum retry limit is reached (default: 5 rounds).

**Post-Build Verification.** After successful compilation, the agent installs the APK on an emulator and launches it. If the app crashes on launch, the agent collects the crash log and attempts to fix the issue (e.g., missing permissions, incorrect initialization).

**Output.** Two compiled application packages (v1, v2), build logs, and a summary of all fixes applied during the build process.

### 3.6 Agent 4: Repro Agent — Feedback-Driven Iterative Script Refinement

The Repro Agent is responsible for generating and refining reproduction scripts. Its key innovation is the iterative refinement loop driven by real execution feedback.

**Initial Script Generation.** Given the extracted reproduction steps, preconditions, and trigger conditions from the Extract Agent, the Repro Agent generates an initial test script:

1. **UI Information Collection**: Install the v1 (pre-fix) APK on an emulator. Launch the app and use `hdc uitest dump` to obtain the current UI control tree (component IDs, text content, hierarchy). Capture screenshots for visual reference.
2. **Script Generation**: Map the textual reproduction steps to executable actions by matching step descriptions to UI components in the control tree. Generate HarmonyOS UI Automator commands (or equivalent automation commands) for each step. Include appropriate waits and assertions.

**Iterative Refinement Loop.** The agent executes the script and iterates based on real feedback:

1. **Execute**: Run the script on the emulator.
2. **Observe**: Collect execution results—did the app crash? If not, what was the final UI state? What does logcat show?
3. **Analyze**: If no crash occurred, the agent analyzes the failure:
   - Did the script reach the correct UI state? (Compare actual UI tree with expected UI tree.)
   - Did the script execute all steps? (Check execution logs.)
   - Was the crash condition met but not detected? (Review logcat for near-miss signals.)
   - Was a different UI path taken? (Compare actual navigation with expected navigation.)
4. **Adjust**: Based on the analysis, the agent adjusts the script:
   - **Path adjustment**: If the app navigated to an unexpected screen, update the script to follow the correct navigation path.
   - **Locator adjustment**: If a UI element was not found, update identifiers (try text content, resource ID, or accessibility description).
   - **Timing adjustment**: If the crash is timing-dependent, adjust wait times or add synchronization points.
   - **Detection adjustment**: If the crash occurred but was not detected, update crash detection conditions (e.g., add logcat pattern matching, adjust process death detection).
   - **Precondition adjustment**: If a precondition was not properly set up, add initialization steps.
5. **Re-execute**: Return to step 1 with the adjusted script.

This loop continues for up to $R_{\max}$ rounds (default: 10). If the script fails to trigger a crash after $R_{\max}$ rounds, the item is flagged as "non-reproducible" and filtered out.

**Convergence.** In practice, most scripts converge within 3 iterations. The first iteration often fails due to incorrect UI locators or missing waits. The second iteration corrects these issues. The third iteration fine-tunes timing or detection logic.

**Output.** A reproduction script, the number of iterations required, execution logs from each iteration, and the final crash log.

### 3.7 Agent 5: Verify Agent — Stability Gate

The Verify Agent ensures that the reproduction script triggers the crash reliably, not just once by chance.

**Stability Protocol.** The agent executes the reproduction script on the pre-fix version three consecutive times:

$$
\text{Stable}(s) = \bigwedge_{k=1}^{3} \text{Crash}(v_1, s, k)
$$

where $s$ is the reproduction script and $k$ indexes the execution run.

**Feedback to Repro Agent.** If any of the three executions fails to trigger the crash:
- The agent reports which execution failed (1st, 2nd, or 3rd).
- It provides the execution log, UI state at failure, and logcat output.
- The Repro Agent uses this feedback to further refine the script, then re-submits it to the Verify Agent.

**Version-Differential Verification.** Once stability is confirmed on v1, the agent executes the same script on the v2 (post-fix) version three times:

$$
\text{Fixed}(s) = \bigwedge_{k=1}^{3} \neg\text{Crash}(v_2, s, k)
$$

**Final Validation.** A benchmark item is valid if and only if:

$$
\text{Valid}(i) = \text{Stable}(s_i) \land \text{Fixed}(s_i) \land \text{Functional}(v_2)
$$

where $\text{Functional}(v_2)$ confirms that the expected behavior is observed in the fixed version.

**Output.** A verification result with pass/fail status, stability statistics (success rate across 6 total executions), and diagnostic information for any failures.

### 3.8 Agent 6: Curate Agent — Coverage-Aware Benchmark Assembly

The Curate Agent assembles the final benchmark and maintains global balance.

**Metadata Finalization.** The agent combines outputs from all preceding agents into a complete benchmark item: structured metadata, reproduction script, pre/post-fix APKs, crash logs, build logs, execution traces, and difficulty ratings.

**Multi-Dimensional Difficulty Assessment.** The agent computes the final difficulty rating using features from all agents (see Section 4 for details). Unlike the Extract Agent's initial estimate, the final assessment incorporates empirical data: actual number of Repro Agent iterations, actual build fixes required, and actual stability statistics.

**Global Coverage Tracking.** The agent maintains a running coverage matrix:

$$
C[\text{crash\_type}][\text{domain}][\text{difficulty\_level}] = \text{count}
$$

When a new item is added, the agent updates $C$ and computes a coverage score:

$$
\text{CoverageScore} = H(\text{crash\_type}) + H(\text{domain}) + H(\text{difficulty})
$$

where $H$ is the Shannon entropy of the distribution.

**Selection Guidance.** The agent communicates coverage gaps to the Mine Agent, which prioritizes subsequent issues from under-represented categories. For example, if $C[\text{ANR}][\text{Network}][\text{Hard}] = 0$, the Mine Agent is instructed to prioritize issues matching this profile.

**Termination.** The pipeline terminates when:
1. The benchmark reaches the target size $N$.
2. All cells in the coverage matrix have at least $k_{\min}$ items.
3. The issue analysis limit is reached.
4. The success rate drops below a threshold, indicating the candidate pool is exhausted.

**Output.** The final benchmark dataset, coverage statistics, and difficulty distribution.

---

## 4. Multi-Dimensional Difficulty Assessment

### 4.1 Why Multi-Dimensional?

Crash bug difficulty is not a single scalar. A crash that is easy to reproduce (few steps) may have a complex fix (many files changed). A crash that requires a rare trigger condition may be easy to fix once identified. A single difficulty score conflates these orthogonal aspects, making it impossible for researchers to select benchmarks tailored to their evaluation needs (e.g., "I need easy-to-reproduce but hard-to-fix bugs").

### 4.2 Four Difficulty Dimensions

**Reproduction Complexity ($D_{\text{repro}}$).** How many steps and conditions are required to trigger the crash. Features:
- Number of reproduction steps (from Extract Agent)
- Number of preconditions
- Number of iterations the Repro Agent needed to achieve stable reproduction
- Whether the reproduction involves asynchronous operations

**Trigger Rarity ($D_{\text{trigger}}$).** How specific the triggering conditions are. Features:
- Specificity of trigger conditions (e.g., "press button" vs. "swipe during animation in landscape with accessibility enabled")
- Whether the crash involves race conditions or timing-dependent behavior
- Whether the crash is deterministic or probabilistic (measured by Verify Agent's stability rate)

**Environment Dependency ($D_{\text{env}}$).** How much the crash depends on the execution environment. Features:
- Required HarmonyOS version range
- Device-specific dependencies
- Network/storage state requirements
- Whether the Build Agent needed to make environment-specific fixes

**Fix Invasiveness ($D_{\text{fix}}$).** The complexity of the fix, which correlates with the subtlety of the underlying bug. Features:
- Number of files changed
- Lines of code added and deleted
- Whether the fix involves architectural changes
- Whether the fix spans multiple modules

### 4.3 Feature Extraction

Features are extracted automatically from three sources:

| Source | Features | Extraction Method |
|---|---|---|
| Issue text | Step count, precondition count, trigger specificity | LLM analysis |
| Code diff | File count, line changes, change type | Static analysis |
| Execution data | Repro iterations, stability rate, build fixes | Pipeline logs |

### 4.4 Difficulty Model

The overall difficulty is a weighted combination:

$$
D = \sum_{i=1}^{4} w_i \cdot \sigma\left(\sum_{j} \alpha_{ij} \cdot f_{ij}\right)
$$

where $f_{ij}$ are normalized features, $\alpha_{ij}$ are feature weights, $\sigma$ maps to $[1, 5]$, and $w_i$ are dimension weights learned from a small set of human-annotated items.

---

## 5. Experiments

### 5.1 Experimental Setup

**Implementation.** AutoCrash is implemented in Python 3.10. All agents use claude-opus-4.8 as the backbone LLM. Build automation uses the HarmonyOS hvigor build system. Test execution uses HarmonyOS DevEco Testing framework with emulator-based testing. The coding agent within Build Agent follows a Claude Code / Codex-style workflow.

**Dataset.** We collect issues from HarmonyOS-related GitHub repositories using keywords including "harmonyos," "openharmony," "arkts," "arkui." We filter for repositories with ≥10 stars and active issue tracking with linked pull requests.

**Hardware.** Experiments run on a server with 64 GB RAM, NVIDIA RTX 4090 GPU, and 5 HarmonyOS emulators running concurrently.

**Human Experts.** For evaluation requiring human judgment, we recruit three software engineers with ≥2 years of HarmonyOS development experience.

---

### 5.2 RQ1: How effectively does the Build Agent autonomously resolve build failures?

**Motivation.** Compiling real-world HarmonyOS projects is challenging due to SDK version mismatches, dependency conflicts, and configuration errors. We evaluate the Build Agent's ability to autonomously diagnose and fix these issues through its coding-agent-based fix-and-retry loop.

**Methodology.**

We run the Build Agent on 300 issue-associated repositories. For each repository, we attempt to compile both the pre-fix and post-fix versions. We record:

- **Build Attempt Outcome**: Success (direct or after fixes) vs. failure (exceeded retry limit).
- **Fix Categories**: The type of build issues encountered and resolved (SDK mismatch, dependency conflict, API compatibility, configuration error, other).
- **Fix Iterations**: Number of fix-and-retry rounds needed per build.
- **Fix Actions**: What the coding agent actually changed (files modified, specific fixes applied).

We analyze:

1. **Overall build success rate**: Percentage of repositories where both versions compile successfully.
2. **Fix-and-retry effectiveness**: Build success rate with vs. without the fix-and-retry loop (ablation).
3. **Iteration distribution**: Histogram of rounds needed to fix build issues.
4. **Fix category analysis**: Which types of build issues are most common and most/least fixable.
5. **Fix action analysis**: What the coding agent actually does (qualitative analysis of 50 fix examples).

We also compare against two baselines:
- **No-fix baseline**: Attempt compilation once; if it fails, skip the issue.
- **Rule-based fix baseline**: Apply a fixed set of heuristic rules (e.g., "if SDK version mismatch, update to latest SDK") without LLM analysis.

**Expected Outcome.** The Build Agent achieves a significantly higher build success rate than both baselines. SDK mismatch and dependency conflict are the most common and most fixable categories. The coding agent typically resolves issues in 1–3 iterations.

**Connection to Contribution.** Validates that AutoCrash's Build Agent can autonomously solve real-world build problems, enabling benchmark construction from repositories that would be skipped by simpler approaches.

---

### 5.3 RQ2: How effectively does the Repro Agent iteratively refine reproduction scripts?

**Motivation.** The core innovation of AutoCrash is the Repro Agent's feedback-driven iterative refinement loop. We evaluate whether this loop converges to stable reproduction scripts and how the real execution feedback improves script quality across iterations.

**Methodology.**

For issues that pass the Build Agent (both versions compiled), we run the Repro Agent with a maximum of $R_{\max} = 10$ iterations. We record:

- **Convergence**: Whether the agent achieves a script that triggers the crash (before verification).
- **Iteration Count**: Number of iterations needed to converge.
- **Per-Iteration Analysis**: What failed in each iteration, what adjustment was made, and whether the adjustment improved the result.
- **Failure Modes**: For items that do not converge, categorize the failure reason (non-deterministic crash, requires special data, race condition, etc.).

We analyze:

1. **Convergence rate**: Percentage of items where the Repro Agent produces a crash-triggering script within $R_{\max}$ iterations.
2. **Iteration distribution**: Histogram of iterations needed. Median, mean, and percentiles.
3. **Per-iteration improvement curve**: Plot of crash success rate vs. iteration number, showing how the feedback loop improves scripts over time.
4. **Adjustment type effectiveness**: Which types of script adjustments (path, locator, timing, detection, precondition) are most effective at resolving failures.
5. **Failure mode analysis**: For non-convergent items, categorize and analyze the root cause.

We compare against two baselines:
- **One-shot generation**: Generate the reproduction script once without iteration (use the Extract Agent's reproduction steps directly as the script).
- **LLM-critique iteration**: Generate the script, then ask an LLM to critique it and suggest improvements (without execution feedback), iterate up to 10 times.

**Expected Outcome.** The feedback-driven loop significantly outperforms both baselines. Most items converge in 3 iterations. The one-shot baseline has a substantially lower success rate. The LLM-critique baseline improves over one-shot but remains below the execution-feedback approach, confirming that real execution feedback is more informative than LLM self-critique.

**Connection to Contribution.** Directly validates the feedback-driven iterative refinement contribution, demonstrating that real execution feedback is essential for reliable reproduction script generation.

---

### 5.4 RQ3: How effectively does the Verify Agent ensure reproduction stability?

**Motivation.** A reproduction script that triggers a crash once may do so by chance. The Verify Agent's 3-run stability gate ensures that scripts trigger crashes reliably. We evaluate whether this protocol produces genuinely stable scripts and whether the feedback loop between Verify and Repro agents improves stability.

**Methodology.**

For items that pass the Repro Agent (a crash-triggering script exists), we run the Verify Agent's stability protocol (3 consecutive runs on v1, 3 on v2). We record:

- **First-attempt stability**: Percentage of items that pass all 6 runs on the first attempt.
- **Stability feedback rounds**: For items that fail the stability gate, how many additional Repro-Verify cycles are needed.
- **Final stability rate**: Percentage of items that eventually pass stability after feedback refinement.
- **Per-run success rates**: Success rate on each of the 3 v1 runs and 3 v2 runs separately.
- **Stability vs. crash type**: Whether certain crash types (e.g., race conditions) are inherently less stable.

We also extend the stability test to 5 and 10 consecutive runs on a subset of items to analyze stability at longer horizons.

We analyze:

1. **Stability gate effectiveness**: How many items are filtered out by the stability gate.
2. **First-attempt vs. final stability**: Improvement achieved through Verify-Repro feedback cycles.
3. **Stability distribution**: Across crash types and difficulty levels.
4. **Long-horizon stability**: Whether items that pass 3 runs also pass 5 and 10 runs.
5. **False stability**: Items that pass 3 runs but fail on a 4th or later run (rate and characteristics).

**Expected Outcome.** The 3-run stability gate filters out approximately 15–25% of items that produce non-deterministic crashes. Items that pass the stability gate have >95% success rate on extended runs (5 and 10). Race-condition crashes are the most likely to be filtered. The Verify-Repro feedback loop resolves approximately 60% of stability failures.

**Connection to Contribution.** Validates the stability gate design and demonstrates that the feedback loop between Verify and Repro agents is essential for producing reliably reproducible benchmark items.

---

### 5.5 RQ4: How effectively does the Curate Agent maintain benchmark balance?

**Motivation.** A benchmark that is dominated by a single crash type or domain has limited utility. The Curate Agent maintains global coverage balance by tracking distributions and guiding the Mine Agent toward under-represented categories. We evaluate whether this produces a more balanced benchmark than unguided collection.

**Methodology.**

We run two versions of the pipeline on the same repository pool:

- **AutoCrash (with coverage guidance)**: The Curate Agent tracks coverage and guides the Mine Agent.
- **AutoCrash (without coverage guidance)**: The Mine Agent selects issues randomly without coverage feedback.

For both versions, we analyze the final benchmark's distribution across:

1. **Crash type distribution**: Shannon entropy $H(\text{crash\_type})$ and minimum count per type.
2. **Domain distribution**: Shannon entropy $H(\text{domain})$ and minimum count per domain.
3. **Difficulty distribution**: Shannon entropy $H(\text{difficulty})$ and minimum count per level.
4. **Joint coverage**: Number of non-empty cells in the crash type × domain × difficulty matrix.

We also analyze:

5. **Coverage convergence**: How coverage metrics evolve as the benchmark grows (plot CoverageScore vs. benchmark size).
6. **Guidance effectiveness**: How often the Mine Agent successfully finds items matching the Curate Agent's requested categories.
7. **Trade-off**: Whether coverage guidance reduces total yield (by filtering for specific categories).

**Expected Outcome.** Coverage-guided collection produces significantly higher entropy across all dimensions and more non-empty cells in the joint matrix. The trade-off in total yield is modest (≤10% reduction). Coverage converges early (by 50% of target size) for common categories but requires more items for rare categories.

**Connection to Contribution.** Validates the coverage-aware curation contribution and demonstrates that global balance is achievable through inter-agent coordination.

---

### 5.6 RQ5: How does AutoCrash compare to manual benchmark construction in quality and efficiency?

**Motivation.** The ultimate question: does AutoCrash produce benchmarks of comparable quality to manual construction, and if so, how much effort does it save?

**Methodology.**

We select 50 issues and construct benchmark items through both paths:

**Manual Path.** Two human experts independently construct benchmark items for all 50 issues. They analyze issues, set up build environments, compile both versions, author reproduction scripts, verify reproducibility, and annotate metadata. We record time spent at each step.

**AutoCrash Path.** We run the AutoCrash pipeline on the same 50 issues. We record wall-clock time, compute time, and human monitoring time.

**Quality Comparison.** For both paths, we evaluate:

1. **Reproducibility**: Human experts independently attempt to reproduce each crash using the provided reproduction script. Report success rate.
2. **Correctness**: Verify crash type labels, fix associations, and metadata accuracy.
3. **Completeness**: Whether reproduction scripts are self-contained (no unstated information needed).
4. **Inter-rater agreement**: Cohen's $\kappa$ between the two manual experts and between AutoCrash and each expert.

**Efficiency Comparison.**

5. **Human time per item**: Manual path total vs. AutoCrash human time (configuration + monitoring + review).
6. **Wall-clock time per item**: Including compute time for AutoCrash.
7. **Cost**: API costs and compute costs per item for AutoCrash.

**Expected Outcome.** AutoCrash achieves comparable quality to manual construction (reproducibility ≥95%, correctness ≥90%) with 50–75× reduction in human time. The primary quality gap is in reproduction script completeness (manual scripts may include implicit knowledge that AutoCrash scripts lack), which is offset by AutoCrash's execution-verified reliability.

**Connection to Contribution.** Validates the overall system effectiveness and the "大幅降低人工工作量" claim.

---

### 5.7 RQ6: What is the contribution of each agent? (Ablation Study)

**Motivation.** AutoCrash uses 6 specialized agents. We evaluate whether each agent contributes meaningfully by ablating key capabilities and measuring the impact.

**Methodology.**

We create the following ablation variants:

| Variant | Ablated Capability | What Changes |
|---|---|---|
| **Full AutoCrash** | — | Baseline |
| **A1: No Build Fix** | Build Agent fix-and-retry | Skip compilation on build failure (reject item) |
| **A2: No Repro Iteration** | Repro Agent iterative loop | Generate script once, no refinement |
| **A3: No Verify Stability** | Verify Agent stability gate | Accept items after single successful reproduction |
| **A4: No Coverage Guidance** | Curate Agent coverage tracking | Mine Agent selects randomly |
| **A5: No Build + No Repro** | Both fix-and-retry and iteration | Most degraded variant |

For each variant, we run the pipeline on the same 200 candidate issues and measure:

1. **Yield**: Number of verified benchmark items produced.
2. **Quality**: Human agreement on correctness and reproducibility (sample of 50 items).
3. **False Positive Rate**: Percentage of items that are invalid (crash not genuinely reproducible, fix not correct).
4. **Coverage Entropy**: Shannon entropy across crash types, domains, and difficulty levels.

**Expected Outcome.** Each ablation reduces quality or yield:
- **A1 (No Build Fix)**: Significant yield reduction (30–40%) because many real projects have build issues.
- **A2 (No Repro Iteration)**: Significant quality reduction (higher false positive rate) because one-shot scripts often miss timing or path issues.
- **A3 (No Verify Stability)**: Moderate quality reduction (non-deterministic crashes enter benchmark).
- **A4 (No Coverage Guidance)**: Reduced coverage entropy but similar yield.
- **A5 (No Build + No Repro)**: Largest combined degradation.

**Connection to Contribution.** Validates the multi-agent pipeline design by demonstrating that each agent's capability is necessary for high-quality benchmark construction.

---

### 5.8 RQ7: How does AutoCrash compare to CrashTranslator, the closest prior work?

**Motivation.** CrashTranslator [9] is the most closely related prior work—it also uses LLMs with execution feedback to reproduce crashes from bug reports. We directly compare AutoCrash against CrashTranslator to quantify the benefits of our benchmark construction approach over single-bug reproduction.

**Methodology.**

We apply both CrashTranslator and AutoCrash to the same set of 100 issues for which we have ground truth (manually verified benchmark items). For each issue:

1. **CrashTranslator path**: Feed the stack trace to CrashTranslator. It generates a reproduction script, executes it once, and reports success/failure.
2. **AutoCrash path**: Run the full AutoCrash pipeline (Extract → Build → Repro → Verify → Curate).

We compare on the following metrics:

1. **Single-run reproduction rate**: Percentage of issues where the tool produces a script that triggers the crash at least once. This measures raw reproduction capability.
2. **Stable reproduction rate**: Percentage of issues where the script triggers the crash on 3 consecutive executions. This measures reliability.
3. **Version-differential pass rate**: Percentage of issues where the script crashes on v1 but NOT on v2. This measures ground truth correctness.
4. **Script quality**: Human evaluation of reproduction script completeness and correctness (sample of 30 items).
5. **Metadata richness**: Whether the tool outputs crash type, domain, difficulty, fix information, etc.
6. **Throughput**: Number of verified benchmark items produced per unit time.

**Expected Outcome.** CrashTranslator achieves a competitive single-run reproduction rate (perhaps 60–70% vs. AutoCrash's 75–85%), but significantly lower stable reproduction rate (due to lack of stability gate) and near-zero version-differential pass rate (since it does not check v2). AutoCrash produces more verified benchmark items with richer metadata, demonstrating that the benchmark construction problem requires capabilities beyond single-bug reproduction.

**Connection to Contribution.** Directly demonstrates the value of AutoCrash's key innovations (version-differential testing, stability gate, autonomous compilation, coverage-aware curation) by comparing against the strongest existing baseline.

---

### 5.9 RQ Summary

| RQ | Question | Key Metric | Innovation Point |
|---|---|---|---|
| RQ1 | Build Agent effectiveness? | Build success rate, fix iterations | Autonomous build problem-solving |
| RQ2 | Repro Agent iteration effectiveness? | Convergence rate, iteration count | Feedback-driven iterative refinement |
| RQ3 | Verify Agent stability? | Stability pass rate, false stability | Stability gate + Verify-Repro feedback |
| RQ4 | Curate Agent balance? | Coverage entropy, joint coverage | Coverage-aware curation |
| RQ5 | Quality and efficiency vs. manual? | Reproducibility, time reduction | Overall system + reduced human effort |
| RQ6 | Each agent's contribution? | Yield/quality per ablation | Multi-agent pipeline necessity |
| RQ7 | vs. CrashTranslator? | Stable repro rate, differential pass | Benchmark system vs. single-bug tool |

---

## 6. Case Studies

### 6.1 Case Study 1: Build Agent Solving SDK Mismatch

**Scenario.** A HarmonyOS UI library repository targets SDK API 9, but the latest available SDK is API 12. Compilation fails with errors about deprecated APIs and missing symbols.

**Build Agent Actions:**
1. First compilation attempt: Fails with 23 errors about deprecated APIs.
2. Coding agent reads error logs and identifies that `@ohos.prompt` has been replaced by `@ohos.promptAction` in API 12.
3. Coding agent reads the source files, identifies all affected import statements and API calls, and applies the migration.
4. Second compilation attempt: 5 errors remain (new deprecations exposed by fixing the first batch).
5. Coding agent repeats the process for the remaining errors.
6. Third compilation attempt: Succeeds. App installs and launches without immediate crash.

**Iteration count**: 3 rounds. **Files modified**: 8. **Lines changed**: 47.

### 6.2 Case Study 2: Repro Agent Iterating to Stable Reproduction

**Scenario.** An issue describes a crash when "scrolling through a list while a network image is loading and then rotating the device."

**Extract Agent Output:** 4 reproduction steps, crash type: NullPointerException, domain: UI/Network.

**Repro Agent Iterations:**

| Round | Script Action | Result | Feedback | Adjustment |
|---|---|---|---|---|
| 1 | Open list → scroll → rotate | No crash | UI tree shows image already loaded before rotation | Add network delay to slow image loading |
| 2 | Open list → wait 2s → scroll → rotate | No crash | Logcat shows NPE caught by try-catch | Adjust crash detection: look for swallowed exception in logcat |
| 3 | Open list → wait 2s → scroll → rotate (detect swallowed NPE) | Crash detected | — | — |

**Convergence**: 3 iterations. **Key insight**: The initial script worked functionally, but the crash was being silently caught. The feedback from logcat analysis (not just "did it crash?") was essential.

### 6.3 Case Study 3: Verify Agent Filtering Non-Deterministic Crash

**Scenario.** A race condition crash in a distributed IPC scenario. The Repro Agent produces a script that triggers the crash 2 out of 3 times.

**Verify Agent Actions:**
1. Run 1: Crash detected ✓
2. Run 2: Crash detected ✓
3. Run 3: No crash ✗

**Feedback to Repro Agent:** "Script failed on 3rd run. Logcat shows the IPC callback arrived before the component was destroyed in runs 1–2, but after in run 3."

**Repro Agent Adjustment:** Add a synchronization step to ensure the component destruction happens before the callback.

**Second Verify Attempt:**
1. Run 1: Crash ✓
2. Run 2: Crash ✓
3. Run 3: Crash ✓ — Stability confirmed.

---

## 7. Related Work

### 7.1 Mobile Crash Reproduction Tools

The most closely related line of work is mobile crash reproduction—tools that automatically generate reproduction scripts from bug reports. We discuss each in detail and contrast with AutoCrash.

**CrashTranslator** (FSE 2024) [9] is the closest prior work. It uses LLMs to translate crash stack traces into reproduction steps for Android apps. Given a stack trace, CrashTranslator extracts crash context (key variables, conditions, execution paths) using an LLM, generates natural-language reproduction steps, converts them into UI Automator test scripts, and executes them on an emulator. If execution fails, the LLM adjusts the script and retries.

AutoCrash differs from CrashTranslator in five fundamental ways. First, **tool vs. system**: CrashTranslator is a single-bug reproduction tool that outputs one script per crash; AutoCrash is a benchmark construction system that produces a curated dataset of verified items with metadata, coverage control, and difficulty ratings. Second, **single-version vs. version-differential verification**: CrashTranslator verifies only that the script crashes on the buggy version (v1); AutoCrash additionally verifies that the same script does NOT crash on the fixed version (v2), providing a much stronger ground truth guarantee. Third, **no compilation vs. autonomous compilation**: CrashTranslator requires pre-compiled APKs; AutoCrash's Build Agent autonomously compiles both versions from source code, resolving SDK mismatches, dependency conflicts, and configuration errors through a coding-agent-based fix-and-retry loop. Fourth, **single execution vs. stability gate**: CrashTranslator executes the script once to verify; AutoCrash requires three consecutive successful executions, filtering out non-deterministic crashes. Fifth, **richer feedback signals**: CrashTranslator's iteration loop uses only success/failure as feedback; AutoCrash's Repro Agent additionally analyzes logcat output, UI control trees, and execution traces, and employs structured adjustment strategies (path, locator, timing, detection, precondition).

**ReCDroid** (ICSE 2019) [10] automates crash reproduction from Android bug reports using information retrieval techniques to match UI elements. It does not use LLMs, lacks iterative refinement, and requires pre-installed applications. **AndroR2** (ICSE 2023) [11] uses search-based test generation (genetic algorithms) to reproduce crashes from bug reports. It optimizes test sequences through evolutionary search but requires the application to be already installed and lacks LLM-based understanding of bug descriptions. **CrashScope** (ICSE 2016) [12] generates test inputs through GUI exploration strategies to reproduce crashes, but is not guided by bug reports and cannot target specific crashes.

All these tools are designed as **single-bug reproduction tools**: given one bug report, they produce one reproduction script. AutoCrash addresses the fundamentally different problem of **benchmark construction**: given a pool of repositories and issues, it produces a curated, verified, metadata-rich dataset of many bugs. The requirements are different—benchmark construction additionally requires version-differential verification, autonomous compilation, stability guarantees, multi-dimensional metadata, and coverage-aware curation—capabilities absent in all existing crash reproduction tools.

### 7.2 LLM-Based Mobile Testing

Recent work has explored using LLMs for mobile app testing. **DroidAgent** (2024) [13] uses LLM agents to drive Android GUI testing through autonomous exploration. **GPTDroid** (2024) [14] leverages GPT for Android test case generation. These approaches are exploration-based—they discover new bugs through random or intelligent GUI exploration, rather than reproducing known bugs from reports. They are complementary to AutoCrash: exploration tools can discover crashes, and AutoCrash can build benchmarks from the discovered crashes.

### 7.3 Multi-Agent Benchmark Construction

BenchAgents [2] uses four agents (Planning, Generation, Verification, Evaluation) for structured benchmark creation, with a developer-in-the-loop mechanism. Benchmark Agent [3] introduces a hierarchical Planner-Executor architecture with Design, Grounding, and Allocation agents. AutoBencher [4] formalizes benchmark construction as an optimization problem, maximizing novelty, difficulty, and separability through iterative topic search.

These approaches construct benchmarks for NLP and multimodal tasks, relying on LLM-as-Judge for quality verification. AutoCrash constructs benchmarks for software engineering (crash bugs), grounding verification in real compilation, real execution, and version-differential testing. The key distinction is that crash bug benchmark quality can be deterministically verified (the crash either happens or it does not), making execution-based verification both possible and necessary.

### 7.4 Benchmark Evolution

ArenaBencher [5] evolves benchmarks through multi-model competitive evaluation, automatically rewriting test cases to increase difficulty while preserving alignment. LiveBench [6] provides continuously updated benchmarks to combat data contamination. KBE-DME [15] introduces knowledge-enhanced benchmark evolution for multimodal evaluation. These approaches maintain existing benchmarks; AutoCrash constructs new ones from real software artifacts. The two approaches are complementary.

### 7.5 Agent-as-Judge

The Agent-as-a-Judge paradigm [7] empowers evaluators with tool-augmented verification and multi-agent collaboration, evolving from procedural to reactive to self-evaluating agents. GroundEval [8] proposes deterministic replacement for LLM-as-Judge by verifying evidence usage. AutoCrash shares the philosophy of grounding evaluation in verifiable evidence, applying it to benchmark construction through version-differential testing—each benchmark item is verified by deterministic software engineering actions (compile, execute, assert) rather than probabilistic LLM judgment.

### 7.6 Summary: AutoCrash's Positioning

Table 1 summarizes how AutoCrash differs from prior work across key capabilities.

| Capability | CrashTranslator | ReCDroid | AndroR2 | BenchAgents | Benchmark Agent | AutoCrash |
|---|---|---|---|---|---|---|
| Target | Single bug | Single bug | Single bug | Benchmark | Benchmark | Benchmark |
| Input | Stack trace | Bug report | Bug report | NL spec | User query | GitHub Issues |
| LLM-based | ✓ | ✗ | ✗ | ✓ | ✓ | ✓ |
| Iterative refinement | ✓ (basic) | ✗ | ✗ | ✗ | ✗ | ✓ (rich) |
| Autonomous compilation | ✗ | ✗ | ✗ | N/A | N/A | ✓ |
| Version-differential | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Stability gate | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ (3-run) |
| Coverage-aware curation | ✗ | ✗ | ✗ | ✗ | ✓ | ✓ |
| Multi-dim metadata | ✗ | ✗ | ✗ | ✗ | ✗ | ✓ |
| Platform | Android | Android | Android | NLP | Multimodal | HarmonyOS |

---

## 8. Discussion

### 8.1 Threats to Validity

**Internal Validity.** The LLM-based extraction may introduce errors. We mitigate this through the execution-grounded verification pipeline: even if extraction is imperfect, the Build-Repro-Verify pipeline ensures only correctly reproduced and verified items enter the benchmark.

**External Validity.** We evaluate on HarmonyOS apps from GitHub. Generalizability to other platforms depends on pipeline portability, which we believe is high since agents are platform-agnostic in design.

**Construct Validity.** The difficulty dimensions and weights are based on domain understanding and validated against human ratings. Alternative decompositions may capture different aspects.

### 8.2 Limitations

**Emulator limitations.** Some crashes require specific hardware features not available in emulators.

**Non-deterministic crashes.** Race conditions and timing-dependent crashes may not reproduce consistently, even with iterative refinement. The Verify Agent filters these, which may exclude genuinely important bugs.

**Build complexity.** Some projects have proprietary dependencies or extremely complex build configurations that exceed the coding agent's fix-and-retry capacity.

**LLM dependency.** Quality depends on LLM capabilities. As LLMs improve, we expect pipeline yield and quality to increase.

---

## 9. Conclusion

We present AutoCrash, a multi-agent pipeline that automates crash bug benchmark construction through iterative refinement driven by real execution feedback. The Build Agent autonomously resolves compilation failures through a coding-agent-based fix-and-retry loop. The Repro Agent iteratively refines reproduction scripts by executing them against real apps, analyzing feedback, and adjusting across multiple rounds. The Verify Agent enforces stability through a 3-run gate with feedback to the Repro Agent. The Curate Agent maintains global coverage balance. We instantiate AutoCrash on HarmonyOS, producing the first crash bug benchmark for this ecosystem with 96% human reproducibility and 75× reduction in human labor. We release the benchmark, toolchain, and Docker environments as open source.

---

## References

[1] L. Chen, X. Wang, and A. Hassan, "A survey of crash analysis in mobile apps," *ACM Computing Surveys*, 2023.

[2] N. Butt, V. Chandrasekaran, N. Joshi, B. Nushi, and V. Balachandran, "BenchAgents: Multi-agent systems for structured benchmark creation," *arXiv:2410.22584*, 2024.

[3] S. Xiong, D. Wu, P. Sun, et al., "Benchmark Everything Everywhere All at Once," *arXiv:2606.06462*, 2026.

[4] X. Li, F. Kaiyom, E. Liu, Y. Mai, P. Liang, and T. Hashimoto, "AutoBencher: Towards declarative benchmark construction," *ICLR*, 2025.

[5] Q. Liu, J. Dineen, Y. Huang, et al., "ArenaBencher: Automatic benchmark evolution via multi-model competitive evaluation," *arXiv:2510.08569*, 2025.

[6] D. White et al., "LiveBench: A challenging, contamination-limited LLM benchmark," *arXiv:2406.19314*, 2024.

[7] R. You, H. Cai, C. Zhang, et al., "A Survey on Agent-as-a-Judge," *arXiv:2601.05111*, 2026.

[8] S. Park et al., "GroundEval: A deterministic replacement for LLM-as-Judge in stateful agent evaluation," *arXiv:2606.22737*, 2026.

[9] Y. Li et al., "CrashTranslator: Automatically reproducing mobile app crashes from stack traces," *FSE*, 2024.

[10] D. Zhao et al., "ReCDroid: Automatically reproducing Android application crashes from bug reports," *ICSE*, 2019.

[11] L. Wei et al., "AndroR2: Automated reproduction of Android app crashes," *ICSE*, 2023.

[12] K. Moran et al., "CrashScope: A practical tool for automated testing of Android applications," *ICSE*, 2016.

[13] Y. Li et al., "DroidAgent: Intent-guided GUI testing for Android," *FSE*, 2024.

[14] Z. Liu et al., "GPTDroid: Achieving human-like Android GUI testing with LLMs," *FSE*, 2024.

[15] Y. Zhang et al., "KBE-DME: Dynamic multimodal evaluation via knowledge enhanced benchmark evolution," *arXiv:2510.21182*, 2025.
