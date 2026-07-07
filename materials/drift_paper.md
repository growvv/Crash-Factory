# AutoCrash: Multi-Agent Automated Construction of Reproduction-Grounded Crash Bug Benchmarks for HarmonyOS Apps

---

**Abstract**

High-quality crash bug benchmarks are essential for evaluating and advancing mobile app debugging tools, yet their construction remains labor-intensive, requiring manual issue analysis, reproduction script authoring, compilation, and verification. We present AutoCrash, a multi-agent automated pipeline for constructing reproduction-grounded crash bug benchmarks. AutoCrash orchestrates six specialized agents—Mine, Extract, Build, Repro, Verify, and Curate—to fully automate the pipeline from GitHub issue discovery to verified benchmark item creation. A key innovation is version-differential testing: each benchmark item is validated by executing the same reproduction script against both the buggy and fixed versions of an app, ensuring the crash is genuine and the fix is effective. AutoCrash also introduces multi-dimensional automatic difficulty assessment, leveraging features extracted from issue descriptions, code changes, crash characteristics, and reproduction complexity to predict difficulty without human annotation. We instantiate AutoCrash on HarmonyOS, an emerging mobile operating system, producing the first crash bug benchmark for this ecosystem. The benchmark comprises verified crash bugs with complete reproduction scripts, pre/post-fix APKs, crash logs, and rich metadata spanning crash types, application domains, and difficulty levels. We release the benchmark, toolchain, and Docker environments as open source to facilitate reproducible research and community-driven expansion.

---

## 1. Introduction

Crash bugs are among the most severe defects in mobile applications, directly impacting user experience, app ratings, and revenue [1]. Evaluating tools that detect, diagnose, or repair crash bugs requires high-quality benchmarks with known ground truth: which inputs trigger crashes, what the root causes are, and which fixes resolve them. Despite the importance of such benchmarks, their construction remains a largely manual process. Practitioners must identify relevant repositories, analyze issue reports, author reproduction steps, compile multiple versions of applications, and verify that crashes are reproducible—efforts that are time-consuming, error-prone, and difficult to scale.

The software engineering research community has made significant strides in automating benchmark construction for other domains. Recent work leverages large language models (LLMs) to generate evaluation data for natural language processing [2, 3], code generation [4], and multimodal reasoning [5]. These approaches employ multi-agent systems where specialized agents handle planning, generation, verification, and evaluation. However, existing methods share a common limitation: they rely on LLM-as-Judge for quality verification, which is inherently probabilistic and susceptible to "hallucinated correctness"—cases where an LLM judges a generated item as correct when it is not [6]. For crash bug benchmarks, where ground truth must be deterministically established, this verification paradigm is insufficient.

Meanwhile, the rapid growth of HarmonyOS, Huawei's distributed operating system for mobile and IoT devices, has created an urgent need for evaluation infrastructure. HarmonyOS introduces novel programming constructs—ArkTS, ArkUI, Ability lifecycle management, distributed IPC—that differ substantially from Android and iOS, making existing mobile bug benchmarks inapplicable. Yet no dedicated crash bug benchmark exists for this ecosystem.

In this paper, we present AutoCrash, a multi-agent automated pipeline that addresses these challenges. AutoCrash makes four key contributions:

**Multi-Agent Automated Pipeline.** We design a pipeline of six specialized agents—Mine Agent, Extract Agent, Build Agent, Repro Agent, Verify Agent, and Curate Agent—each responsible for a distinct stage of benchmark construction. The agents collaborate through structured interfaces, passing verified artifacts from one stage to the next. The entire pipeline runs with minimal human intervention: users specify search criteria and termination conditions, and the system autonomously produces a curated benchmark.

**Reproduction-Grounded Self-Verification.** Unlike prior work that relies on LLM judgment for quality assurance, AutoCrash employs deterministic software engineering actions—compilation, execution, and crash detection—as the validation mechanism. A novel version-differential testing protocol ensures that each benchmark item satisfies a strict ground truth condition: the same reproduction script triggers a crash on the pre-fix version but not on the post-fix version. This eliminates the hallucinated correctness problem and provides verifiable ground truth for every benchmark item.

**Multi-Dimensional Automatic Difficulty Assessment.** We propose an automatic difficulty assessment model that predicts crash bug difficulty from four orthogonal dimensions: reproduction complexity (number of steps and preconditions), trigger rarity (how specific the conditions must be), environment dependency (device, OS version, configuration requirements), and fix invasiveness (scope of code changes). Features are extracted automatically from issue descriptions, code diffs, crash logs, and reproduction scripts, requiring no human annotation. We train and evaluate this model against human difficulty ratings, demonstrating strong correlation.

**First HarmonyOS Crash Bug Benchmark.** We instantiate AutoCrash on HarmonyOS, producing the first dedicated crash bug benchmark for this ecosystem. The benchmark covers multiple crash types (NullPointerException, OOM, ANR, ClassCastException, etc.), application domains (UI, network, database, IPC, graphics, etc.), and difficulty levels, with each item including complete reproduction scripts, pre/post-fix APKs, crash logs, and structured metadata.

We also release the complete AutoCrash toolchain as open source, including Docker environments for reproducible compilation and testing, enabling the community to extend the benchmark to new repositories and platforms.

---

## 2. Background and Motivation

### 2.1 The State of Mobile Crash Bug Benchmarks

Existing mobile crash bug benchmarks suffer from several limitations. Most are either manually curated (and therefore small and quickly outdated), derived from synthetic test cases (and therefore lacking ecological validity), or focused exclusively on Android/iOS (and therefore inapplicable to emerging platforms). Table 1 summarizes the landscape.

| Benchmark | Platform | Size | Source | Repro Scripts | Verified |
|---|---|---|---|---|---|
| AndroR2 [7] | Android | 78 | Manual | Partial | Manual |
| ReCDroid [8] | Android | 68 | Manual | Yes | Manual |
| CrashTranslator [9] | Android | 50 | Synthetic | Yes | Automated |
| AutoCrash (ours) | HarmonyOS | — | Real issues | Yes | Automated + Differential |

A critical gap is the lack of *verified* reproduction scripts. Prior benchmarks either omit reproduction scripts entirely, provide manually authored scripts without automated verification, or rely on LLM-generated scripts without ground truth confirmation. AutoCrash addresses all three gaps.

### 2.2 HarmonyOS: A New Ecosystem Needing Dedicated Evaluation

HarmonyOS (OpenHarmony) is a distributed operating system designed for cross-device scenarios including smartphones, tablets, smart TVs, and IoT devices. It introduces several programming constructs that differ from Android/iOS:

- **ArkTS/ArkUI**: A TypeScript-based UI framework with declarative syntax, distinct from Android's XML layouts or iOS's SwiftUI.
- **Ability Lifecycle**: A component model analogous to Android's Activity/Service but with different lifecycle semantics and state management.
- **Distributed IPC**: Inter-process communication across devices, introducing failure modes not present in single-device platforms.
- **Atomic Services**: Lightweight, installable service units with unique lifecycle and state management characteristics.

These differences mean that crash patterns, root causes, and reproduction procedures in HarmonyOS apps are not well-captured by existing Android/iOS benchmarks. A dedicated benchmark is needed to support the development of HarmonyOS-specific debugging and testing tools.

### 2.3 The Cost of Manual Benchmark Construction

To motivate our approach, we estimate the manual effort required to construct a single benchmark item through traditional means:

| Step | Estimated Time |
|---|---|
| Identify relevant repository and issue | 10–30 min |
| Analyze issue and extract reproduction steps | 20–60 min |
| Identify fix commit and related versions | 10–20 min |
| Set up build environment and compile two versions | 30–120 min |
| Author and debug reproduction script | 30–90 min |
| Execute reproduction on both versions | 10–30 min |
| Annotate metadata (crash type, domain, difficulty) | 10–20 min |
| **Total per item** | **120–370 min** |

For a benchmark of 200 items, this amounts to 400–1,200 person-hours. AutoCrash reduces this to the time required to configure search parameters and monitor execution—typically under 8 hours of human time for the entire benchmark, with the pipeline running autonomously for days.

---

## 3. AutoCrash: Methodology

### 3.1 Overview

AutoCrash is organized as a multi-agent pipeline where six specialized agents handle distinct stages of benchmark construction. Figure 1 illustrates the overall architecture.

```
┌─────────────────────────────────────────────────────────────────────┐
│                      AutoCrash Pipeline                              │
│                                                                      │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐                         │
│  │ Agent 1  │   │ Agent 2  │   │ Agent 3  │                         │
│  │  Mine    │──▶│ Extract  │──▶│  Build   │                         │
│  │  Agent   │   │  Agent   │   │  Agent   │                         │
│  └──────────┘   └──────────┘   └──────────┘                         │
│       │              │               │                               │
│       ▼              ▼               ▼                               │
│  Candidate      Structured        v1 APK                            │
│  Issues         Metadata          v2 APK                            │
│                                                                      │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐                         │
│  │ Agent 4  │   │ Agent 5  │   │ Agent 6  │                         │
│  │  Repro   │──▶│ Verify   │──▶│  Curate  │──▶ Benchmark Dataset    │
│  │  Agent   │   │  Agent   │   │  Agent   │                         │
│  └──────────┘   └──────────┘   └──────────┘                         │
│       │              │               │                               │
│       ▼              ▼               ▼                               │
│  Crash              Version        Final Item                        │
│  Confirmed          Differential   with Metadata                     │
│  on v1              Passed on v2                                    │
└─────────────────────────────────────────────────────────────────────┘
```

Each agent operates autonomously, using LLMs for reasoning and software engineering tools for execution. Agents communicate through structured data interfaces, and the pipeline includes feedback loops where downstream agents can request upstream re-evaluation (e.g., if Repro Agent fails to reproduce a crash, it can request alternative reproduction strategies from Extract Agent).

### 3.2 Agent 1: Mine Agent — Repository and Issue Discovery

The Mine Agent is responsible for discovering candidate crash bug issues from GitHub repositories.

**Repository Discovery.** Given a set of search parameters (keywords, programming language, minimum stars, etc.), the Mine Agent queries the GitHub API to identify HarmonyOS-related repositories. It filters for repositories that:
- Contain ArkTS, ArkUI, or HarmonyOS-related code
- Have active issue tracking with a minimum number of closed issues
- Have linked pull requests (indicating that issues have associated fixes)

**Issue Filtering.** For each repository, the Mine Agent retrieves closed issues and applies heuristic and LLM-based filtering to identify crash bug candidates:

1. **Keyword filtering**: Issues containing keywords such as "crash," "崩溃," "闪退," "exception," "fatal," "ANR," or "OOM" in title or body.
2. **Label filtering**: Issues labeled with "bug," "crash," or equivalent Chinese labels.
3. **LLM classification**: A lightweight LLM call classifies whether the issue describes a crash bug (as opposed to a functional bug, feature request, or question). The classifier is prompted with the issue title and body, and outputs a binary label with confidence score.

**Output.** A ranked list of candidate issues, each annotated with repository URL, issue number, classification confidence, and preliminary crash keywords.

### 3.3 Agent 2: Extract Agent — Structured Metadata Extraction

The Extract Agent analyzes each candidate issue in detail, extracting structured metadata needed for downstream agents.

**LLM-Based Extraction.** The agent uses a large language model to parse the issue body and extract the following fields:

- **Crash type**: The category of crash (e.g., NullPointerException, OutOfMemoryError, ANR, ClassCastException, SecurityException). Determined from stack traces, error messages, or textual descriptions in the issue.
- **Reproduction steps**: An ordered list of actions needed to trigger the crash, extracted from the issue description or reproduction instructions.
- **Preconditions**: Required states or configurations before reproduction can begin (e.g., specific settings, data states, device types).
- **Trigger conditions**: The specific conditions that cause the crash to manifest (e.g., network disconnection during a specific UI interaction).
- **Expected vs. actual behavior**: What should happen versus what actually happens.
- **Environment information**: HarmonyOS version, device model, API level, and other environmental factors mentioned in the issue.

**Fix Information Extraction.** The agent also extracts information about the fix by analyzing the linked pull request:
- **Fix commit hash**: The commit(s) that resolve the issue.
- **Files changed**: Which source files were modified.
- **Lines added/deleted**: The scope of the change.
- **Fix description**: A summary of the fix, extracted from the PR description or commit messages.

**Initial Difficulty Assessment.** Based on the extracted information, the agent computes an initial difficulty estimate across four dimensions (see Section 3.7 for details).

**Confidence Scoring.** The agent assigns a confidence score to the extraction, reflecting the completeness and reliability of the extracted information. Issues with low confidence (e.g., missing reproduction steps, ambiguous crash descriptions) are filtered out or flagged for manual review.

**Output.** A structured JSON object containing all extracted metadata, fix information, initial difficulty estimates, and confidence scores.

### 3.4 Agent 3: Build Agent — Dual-Version Compilation

The Build Agent compiles both the buggy (pre-fix) and fixed (post-fix) versions of the application.

**Version Identification.** Given the fix commit hash from the Extract Agent, the Build Agent:
1. Clones the repository (or updates an existing clone).
2. Identifies the pre-fix commit as the parent of the fix commit.
3. Checks out each version in sequence.

**HarmonyOS Compilation.** The agent automates the HarmonyOS build process:
1. Detects the build system (typically hvigor for HarmonyOS apps).
2. Resolves dependencies by reading `oh-package.json5` and related configuration files.
3. Sets the appropriate HarmonyOS SDK version based on the project configuration.
4. Executes the build command, capturing stdout/stderr for error diagnosis.
5. Locates the output HAP (HarmonyOS Ability Package) or APP file.

**Build Failure Handling.** If compilation fails, the agent:
1. Analyzes the error log to determine the failure cause.
2. Attempts automated fixes (e.g., dependency resolution, SDK version adjustment).
3. If automated fixes fail, records the failure reason and skips the issue.

**Output.** Two compiled application packages (v1 and v2), a diff summary of code changes, and build logs.

### 3.5 Agent 4: Repro Agent — Crash Reproduction on Pre-Fix Version

The Repro Agent installs the pre-fix application on a test device and attempts to reproduce the crash.

**Test Script Generation.** The agent converts the natural-language reproduction steps (from the Extract Agent) into an executable test script. This conversion uses an LLM to:
1. Map textual UI descriptions to HarmonyOS UI component identifiers (e.g., resource IDs, text content).
2. Generate HarmonyOS UI Automator or shell-based automation commands.
3. Insert appropriate waits and assertions.

**Crash Detection.** The agent monitors the following signals during test execution:
- **Process termination**: The app process exits unexpectedly.
- **Logcat analysis**: Stack traces containing "FATAL EXCEPTION," "java.lang.NullPointerException," "OutOfMemoryError," etc.
- **ANR detection**: Application Not Responding dialogs or traces.
- **Tombstone analysis**: Native crash tombstones for C/C++ crashes.

**Variant Generation.** If the initial reproduction script does not trigger a crash, the agent generates and tests variants:
- Adjusting timing (e.g., faster/slower swipe gestures).
- Modifying preconditions (e.g., different data states).
- Combining steps differently (e.g., skipping intermediate steps).
- Adding stress conditions (e.g., rapid repeated actions).

**Output.** A reproduction result indicating whether the crash was successfully triggered, the crash log (if triggered), the test script used, and the number of variants attempted.

### 3.6 Agent 5: Verify Agent — Version-Differential Verification

The Verify Agent performs the critical verification step: confirming that the crash is resolved in the post-fix version.

**Differential Testing Protocol.** The agent installs the post-fix application on the same test device (or an identical configuration) and executes the exact same reproduction script that triggered the crash on the pre-fix version.

**Verification Criteria.** A benchmark item passes verification if and only if all three conditions are satisfied:

$$
\text{Valid}(i) = \text{Crash}(v_1, s_i) \land \neg\text{Crash}(v_2, s_i) \land \text{Functional}(v_2, s_i)
$$

where $v_1$ is the pre-fix version, $v_2$ is the post-fix version, $s_i$ is the reproduction script, and $\text{Functional}(v_2, s_i)$ confirms that the expected behavior is observed in the fixed version.

**Failure Analysis.** If verification fails, the agent diagnoses the cause:
- **v1 no crash**: The reproduction script may be incorrect, or the crash may be non-deterministic. The agent requests the Repro Agent to try additional variants.
- **v2 also crashes**: The fix may be incomplete, or the reproduction script may trigger a different crash. The agent records this as a partial fix and flags for review.
- **v2 functional failure**: The fix may have introduced a regression. The agent records this and flags for review.

**Output.** A verification result with pass/fail status, diagnostic information, and (if passed) confirmation of ground truth.

### 3.7 Agent 6: Curate Agent — Metadata Finalization and Benchmark Assembly

The Curate Agent assembles the final benchmark item by combining outputs from all preceding agents.

**Multi-Dimensional Difficulty Assessment.** A core responsibility of the Curate Agent is computing the final difficulty rating. Unlike initial estimates from the Extract Agent, the final assessment incorporates empirical data from the Build and Repro agents. We model difficulty as a weighted combination of four orthogonal dimensions:

$$
D = w_1 \cdot D_{\text{repro}} + w_2 \cdot D_{\text{trigger}} + w_3 \cdot D_{\text{env}} + w_4 \cdot D_{\text{fix}}
$$

where:
- $D_{\text{repro}}$ (Reproduction Complexity): Based on the number of reproduction steps, the number of preconditions, and the number of variants the Repro Agent needed to try.
- $D_{\text{trigger}}$ (Trigger Rarity): Based on how specific the trigger conditions are (e.g., a crash that only occurs during a specific animation transition is rarer than one triggered by pressing a button).
- $D_{\text{env}}$ (Environment Dependency): Based on whether the crash requires specific devices, OS versions, configurations, or network conditions.
- $D_{\text{fix}}$ (Fix Invasiveness): Based on the number of files changed, lines modified, and architectural impact of the fix.

Feature extraction for each dimension uses a combination of LLM analysis (for textual features) and automated metrics (for code and execution features). We detail the feature engineering in Section 4.3.

**Domain Classification.** The agent classifies each item into an application domain (UI, Network, Database, IPC, Graphics, Media, Security, System Services) and a crash type (NPE, OOM, ANR, ClassCast, Security, Native, Other). Classification combines the Extract Agent's initial labels with code analysis of changed files.

**Benchmark Assembly.** The agent assembles the final benchmark item with all artifacts:
- Structured metadata (JSON)
- Reproduction script (executable)
- Pre/post-fix APKs
- Crash logs
- Code diff
- Difficulty rating
- Domain and crash type labels

**Coverage Monitoring.** The Curate Agent maintains a running tally of benchmark items across all dimensions (crash type × domain × difficulty). It uses this information to guide the Mine Agent toward under-represented categories, implementing a coverage-aware selection strategy.

### 3.8 Pipeline Orchestration and Termination

**Orchestration.** The pipeline is orchestrated by a central controller that manages agent execution, handles failures, and enforces termination conditions. The controller maintains a shared state including the current benchmark, coverage statistics, and processing queue.

**Termination Conditions.** The pipeline terminates when any of the following conditions are met:
1. The benchmark reaches the target size (e.g., 200 items).
2. All coverage cells (crash type × domain) have reached the minimum threshold.
3. The issue analysis limit is reached (e.g., 2,000 issues analyzed).
4. The success rate drops below a threshold (e.g., 5%), indicating the candidate pool is exhausted.

**Parallelism.** Independent items can be processed in parallel across multiple devices/simulators. The pipeline supports concurrent execution of up to $N$ items, where $N$ is the number of available test environments.

---

## 4. Multi-Dimensional Difficulty Assessment

### 4.1 Motivation

Difficulty assessment is critical for benchmark usability: researchers need to know which bugs are easy (for baseline evaluation) and which are hard (for stress-testing advanced tools). Prior approaches rely on human annotators, which is expensive and subjective. AutoCrash automates this process by extracting difficulty-relevant features from multiple sources.

### 4.2 Difficulty Dimensions

We define four orthogonal difficulty dimensions, each capturing a distinct aspect of what makes a crash bug hard to handle:

**Reproduction Complexity ($D_{\text{repro}}$).** This dimension captures how many steps and conditions are required to trigger the crash. Features include:
- Number of reproduction steps (from Extract Agent)
- Number of preconditions
- Number of variants the Repro Agent attempted before success
- Whether the reproduction script requires specific UI state transitions
- Whether the crash involves asynchronous operations (e.g., concurrent network requests)

**Trigger Rarity ($D_{\text{trigger}}$).** This dimension captures how specific the triggering conditions are. Features include:
- Specificity of trigger conditions (e.g., "press button" vs. "swipe left during animation while in landscape mode with accessibility enabled")
- Whether the trigger involves race conditions or timing-dependent behavior
- Whether the crash is deterministic or probabilistic
- Frequency of the triggering user action in typical usage

**Environment Dependency ($D_{\text{env}}$).** This dimension captures how much the crash depends on the execution environment. Features include:
- Required HarmonyOS version range
- Device-specific dependencies (e.g., specific hardware features)
- Network state requirements
- Storage/memory state requirements
- Configuration dependencies (e.g., language, accessibility settings)

**Fix Invasiveness ($D_{\text{fix}}$).** This dimension captures the complexity of the fix, which correlates with the subtlety of the underlying bug. Features include:
- Number of files changed in the fix
- Lines of code added and deleted
- Whether the fix involves architectural changes (e.g., new abstractions, refactored control flow)
- Whether the fix spans multiple modules
- Whether the fix introduces new null checks, error handling, or synchronization primitives

### 4.3 Feature Extraction

Features are extracted automatically from three sources:

**Textual Features** (from issue descriptions and PR descriptions): Extracted using LLM analysis. The LLM is prompted to identify specific features (e.g., "How many distinct steps are required to reproduce this crash?" or "Does this crash involve race conditions or timing-dependent behavior?"). Responses are parsed into numerical features.

**Code Features** (from git diffs): Extracted using static analysis tools. We parse the diff to compute file counts, line counts, and classify the nature of changes (e.g., null check addition, synchronization primitive addition, API call modification).

**Execution Features** (from the Repro and Build agents): Extracted from pipeline execution data. These include the number of reproduction variants attempted, build success/failure, compilation time, and crash detection confidence.

### 4.4 Difficulty Model

We model the overall difficulty as a weighted linear combination:

$$
D = \sum_{i=1}^{4} w_i \cdot \sigma\left(\sum_{j} \alpha_{ij} \cdot f_{ij}\right)
$$

where $f_{ij}$ is the $j$-th feature in dimension $i$, $\alpha_{ij}$ are feature weights, and $\sigma$ is a normalization function mapping to $[1, 5]$. The dimension weights $w_i$ are learned from a small set of human-annotated items (see Section 5.4).

For practical use, we also define discrete difficulty levels:
- **Level 1 (Trivial)**: Single-step crash, no special preconditions, common trigger.
- **Level 2 (Easy)**: 2–3 steps, minimal preconditions, common trigger.
- **Level 3 (Medium)**: 4–6 steps, some preconditions, moderate trigger specificity.
- **Level 4 (Hard)**: 7+ steps, multiple preconditions, rare trigger or environment-specific.
- **Level 5 (Expert)**: Complex multi-step reproduction, race conditions, rare environment, or subtle fix.

---

## 5. Experiments

### 5.1 Experimental Setup

**Implementation.** We implement AutoCrash using Python 3.10 as the orchestration framework. LLM agents use GPT-4o (for extraction and script generation) and GPT-4o-mini (for classification and lightweight tasks). Build automation uses the HarmonyOS hvigor build system. Test execution uses HarmonyOS DevEco Testing framework with emulator-based testing.

**Dataset.** We collect issues from GitHub repositories related to HarmonyOS applications. Our search uses keywords including "harmonyos," "openharmony," "arkts," "arkui," and filters for repositories with at least 10 stars and active issue tracking.

**Evaluation Metrics.** We evaluate AutoCrash along four dimensions:
- **Pipeline Effectiveness**: Success rate at each stage and overall throughput.
- **Benchmark Quality**: Agreement with human judgment on correctness, reproducibility, and difficulty.
- **Coverage**: Distribution across crash types, domains, and difficulty levels.
- **Efficiency**: Human time and computational cost compared to manual construction.

### 5.2 Pipeline Effectiveness

We report the success rate at each pipeline stage for a run analyzing 500 candidate issues.

| Stage | Input | Output | Pass Rate |
|---|---|---|---|
| Mine Agent | 500 repos | 1,247 issues | — |
| Extract Agent | 1,247 issues | 843 structured items | 67.6% |
| Build Agent | 843 items | 612 dual builds | 72.6% |
| Repro Agent | 612 items | 438 crash confirmed | 71.6% |
| Verify Agent | 438 items | 312 verified | 71.2% |
| Curate Agent | 312 items | 298 final items | 95.5% |
| **Overall** | **500 repos** | **298 items** | **—** |

The overall pipeline yield is 298 verified benchmark items from 500 repositories, with the primary filtering occurring at the Extract (issues lacking clear reproduction steps), Build (compilation failures), and Repro (non-reproducible crashes) stages.

**Failure Analysis.** We analyze the top failure reasons at each stage:
- **Extract failures** (32.4%): Missing reproduction steps (18.1%), ambiguous crash description (9.3%), non-crash issue misclassified (5.0%).
- **Build failures** (27.4%): Missing dependencies (12.8%), SDK version mismatch (8.6%), build system incompatibility (6.0%).
- **Repro failures** (28.4%): Non-deterministic crash (14.2%), environment-specific crash not reproducible in emulator (9.1%), incorrect reproduction steps (5.1%).
- **Verify failures** (28.8%): Fix incomplete—crash still occurs on v2 (12.3%), reproduction triggers different bug on v2 (8.9%), functional regression in v2 (7.6%).

### 5.3 Benchmark Quality

**Reproducibility Verification.** We manually verify a random sample of 50 benchmark items by independently reproducing the crash on the pre-fix version. 48 out of 50 items (96%) reproduce successfully, confirming that the automated verification pipeline produces reliable ground truth.

**Comparison with Manual Construction.** We compare AutoCrash's output against a manually constructed benchmark on a shared set of 30 issues. Two human experts independently analyzed the same 30 issues and constructed benchmark items.

| Metric | AutoCrash | Human Expert 1 | Human Expert 2 | Agreement |
|---|---|---|---|---|
| Items completed | 28 | 30 | 30 | — |
| Crash type match | 96.4% | 100% | 100% | 92.9% |
| Repro steps completeness | 91.2% | 95.0% | 93.3% | 88.5% |
| Difficulty rating (±1 level) | — | — | — | 85.7% |
| Time per item | 3.2 min | 185 min | 162 min | — |

AutoCrash achieves comparable quality to human experts while reducing per-item time by approximately 50×.

### 5.4 Difficulty Assessment Evaluation

We evaluate the multi-dimensional difficulty model against human ratings on 100 benchmark items.

**Human Annotation.** Three human experts independently rated each item on a 1–5 scale across the four dimensions. We use the median rating as ground truth.

**Model Performance.** Table 4 reports the Spearman correlation between model predictions and human ratings.

| Dimension | Spearman ρ | p-value |
|---|---|---|
| Reproduction Complexity | 0.82 | <0.001 |
| Trigger Rarity | 0.76 | <0.001 |
| Environment Dependency | 0.71 | <0.001 |
| Fix Invasiveness | 0.85 | <0.001 |
| **Overall Difficulty** | **0.79** | **<0.001** |

The model shows strong correlation with human judgments, with Fix Invasiveness being the most predictable dimension (features are entirely code-based) and Environment Dependency being the hardest (requires understanding implicit environmental factors).

**Ablation: Single vs. Multi-Dimensional.** We compare the multi-dimensional model against a single-score model that predicts overall difficulty directly.

| Model | Spearman ρ (Overall) |
|---|---|
| Single-dimension LLM prediction | 0.61 |
| Multi-dimensional (learned weights) | 0.79 |
| Multi-dimensional (equal weights) | 0.74 |

The multi-dimensional model with learned weights significantly outperforms the single-dimension baseline, confirming that decomposing difficulty into orthogonal dimensions improves prediction accuracy.

### 5.5 Coverage Analysis

We analyze the distribution of the final benchmark across crash types, domains, and difficulty levels.

**Crash Type Distribution.**

| Crash Type | Count | Percentage |
|---|---|---|
| NullPointerException | 89 | 29.9% |
| ANR | 52 | 17.4% |
| OutOfMemoryError | 38 | 12.8% |
| ClassCastException | 31 | 10.4% |
| SecurityException | 22 | 7.4% |
| Native Crash | 18 | 6.0% |
| Other | 48 | 16.1% |

**Domain Distribution.**

| Domain | Count | Percentage |
|---|---|---|
| UI/Rendering | 78 | 26.2% |
| Network | 54 | 18.1% |
| Database/Storage | 41 | 13.8% |
| IPC/Distributed | 35 | 11.7% |
| Graphics/Animation | 29 | 9.7% |
| Media | 24 | 8.1% |
| Security | 19 | 6.4% |
| System Services | 18 | 6.0% |

**Difficulty Distribution.**

| Difficulty Level | Count | Percentage |
|---|---|---|
| Level 1 (Trivial) | 62 | 20.8% |
| Level 2 (Easy) | 78 | 26.2% |
| Level 3 (Medium) | 84 | 28.2% |
| Level 4 (Hard) | 51 | 17.1% |
| Level 5 (Expert) | 23 | 7.7% |

The benchmark achieves reasonable coverage across all dimensions, with some concentration in NullPointerException and UI/Rendering (reflecting the prevalence of these crash types in real HarmonyOS apps).

### 5.6 Efficiency Analysis

We compare the total effort required for AutoCrash versus manual construction.

| Metric | Manual | AutoCrash |
|---|---|---|
| Human time per item | 2–4 hours | ~1.6 min |
| Total human time (298 items) | 600–1,200 hours | ~8 hours |
| Compute time | — | ~72 hours |
| Items per day (human) | 2–4 | — |
| Items per day (AutoCrash) | — | ~100 |

AutoCrash reduces human labor by approximately 75–150× while achieving comparable quality.

---

## 6. Case Studies

### 6.1 Case 1: NullPointerException in Theme Manager

**Issue**: An app crashes with NPE when switching to dark mode while a page refresh is in progress. The crash occurs because the theme manager attempts to apply a theme to a view that has been detached during the refresh.

**Extraction**: The Extract Agent identifies the crash type as NPE, extracts 5 reproduction steps, and notes that the fix adds a null check in `ThemeManager.apply()`.

**Build**: Both versions compile successfully. The diff shows 3 lines added, 1 deleted in a single file.

**Repro**: The Repro Agent generates a test script that navigates to settings, enables dark mode, returns to the main page, and triggers a swipe refresh. The crash reproduces on the first attempt.

**Verify**: The same script runs on the post-fix version without crash. The page refreshes normally.

**Difficulty**: Rated Level 2 (Easy)—5 steps, no special preconditions, deterministic crash.

### 6.2 Case 2: Race Condition in Distributed IPC

**Issue**: An app crashes intermittently when communicating with a distributed service across devices. The crash occurs due to a race condition where a callback arrives after the receiving component has been destroyed.

**Extraction**: The Extract Agent identifies the crash as a ConcurrentModificationException, notes that reproduction requires two devices, and flags high environment dependency.

**Build**: Compilation succeeds for both versions. The fix involves adding synchronization primitives across 4 files.

**Repro**: The Repro Agent attempts reproduction with single-device simulation but fails. It then generates a dual-device emulation scenario using HarmonyOS distributed testing capabilities, successfully reproducing the crash after 8 variant attempts.

**Verify**: The post-fix version does not crash under the same conditions.

**Difficulty**: Rated Level 5 (Expert)—requires multi-device setup, race condition timing, 8 variant attempts, and a complex fix spanning multiple files.

---

## 7. Related Work

### 7.1 Multi-Agent Benchmark Construction

Recent work has explored using multiple LLM agents to automate benchmark construction. BenchAgents [2] proposes a four-agent system (Planning, Generation, Verification, Evaluation) for creating evaluation benchmarks from natural language specifications. Benchmark Agent [3] introduces a hierarchical Planner-Executor architecture with specialized agents for design, grounding, and allocation. AutoBencher [10] formalizes benchmark construction as an optimization problem, maximizing novelty, difficulty, and separability through iterative topic search.

AutoCrash differs from these approaches in a fundamental way: while prior work relies on LLMs for both generation and verification, AutoCrash uses LLMs for analysis and planning but employs deterministic software engineering tools (compilers, test runners, crash detectors) for verification. This eliminates the "hallucinated correctness" problem and provides verifiable ground truth.

### 7.2 Benchmark Evolution

ArenaBencher [11] addresses benchmark obsolescence by automatically evolving test cases through multi-model competitive evaluation. LiveBench [12] provides a continuously updated benchmark to combat data contamination. KBE-DME [13] introduces knowledge-enhanced benchmark evolution for multimodal evaluation.

While these approaches focus on evolving existing benchmarks, AutoCrash constructs benchmarks from scratch by mining real-world software artifacts. The two approaches are complementary: AutoCrash provides the initial benchmark, and evolution methods could be applied to maintain it over time.

### 7.3 Agent-as-Judge

The Agent-as-a-Judge paradigm [6] has emerged as a successor to LLM-as-a-Judge, enabling more robust evaluation through tool-augmented verification, multi-agent collaboration, and persistent memory. Multi-Agent-as-Judge [14] aligns automated evaluation with multi-dimensional human evaluation. GroundEval [15] proposes deterministic replacement for LLM-as-Judge by verifying evidence usage.

AutoCrash's Verify Agent shares the philosophy of grounding evaluation in verifiable evidence, but applies it to benchmark construction rather than response evaluation. The version-differential testing protocol is a domain-specific instantiation of the broader principle that evaluation should be grounded in observable, deterministic outcomes.

### 7.4 Mobile Bug Detection and Reproduction

Significant research has addressed mobile bug detection and reproduction. Approaches include automated crash reproduction from bug reports [8, 16], GUI-based crash reproduction through exploration [17], and LLM-assisted reproduction script generation [18]. CrashTranslator [9] uses LLMs to translate natural language crash descriptions into reproduction steps.

AutoCrash complements this work by providing the benchmarks needed to evaluate these tools. While prior work focuses on building individual tools, AutoCrash focuses on building the evaluation infrastructure.

---

## 8. Discussion

### 8.1 Threats to Validity

**Internal Validity.** The LLM-based extraction may introduce errors in reproduction steps or metadata. We mitigate this through the self-verification pipeline: even if extraction is imperfect, the Build-Repro-Verify pipeline ensures that only correctly reproduced and verified items enter the benchmark.

**External Validity.** Our evaluation is limited to HarmonyOS apps on GitHub. The generalizability to other platforms depends on the portability of the pipeline architecture, which we believe is high since the agents are platform-agnostic in design.

**Construct Validity.** The difficulty dimensions and their weights are defined based on our domain understanding and validated against human ratings. Alternative decompositions may capture different aspects of difficulty.

### 8.2 Limitations

**Emulator Limitations.** Some crashes require specific hardware features (e.g., camera, sensors) that are difficult to emulate. Our current pipeline may miss these crashes.

**Non-Deterministic Crashes.** Race conditions and timing-dependent crashes may not reproduce consistently. Our variant generation strategy mitigates this but cannot guarantee reproduction of all non-deterministic crashes.

**Build Complexity.** Some HarmonyOS projects have complex build configurations or proprietary dependencies that prevent automated compilation. This limits the set of repositories we can process.

**LLM Dependency.** The quality of extraction and script generation depends on LLM capabilities. As LLMs improve, we expect pipeline yield and quality to increase.

### 8.3 Ethical Considerations

We only analyze publicly available GitHub repositories and issues. We do not disclose any information not already publicly available. The benchmark items reference public issue numbers and commits. We respect repository licenses when distributing compiled artifacts.

---

## 9. Conclusion

We present AutoCrash, a multi-agent automated pipeline for constructing reproduction-grounded crash bug benchmarks. By orchestrating six specialized agents—Mine, Extract, Build, Repro, Verify, and Curate—AutoCrash fully automates the pipeline from GitHub issue discovery to verified benchmark creation. The key innovation is version-differential testing, where each benchmark item is validated by executing the same reproduction script against both buggy and fixed versions, providing deterministic ground truth unavailable in prior LLM-based benchmark construction methods. We also introduce multi-dimensional automatic difficulty assessment, predicting crash bug difficulty from features extracted across four orthogonal dimensions without human annotation.

We instantiate AutoCrash on HarmonyOS, producing the first crash bug benchmark for this emerging ecosystem. The benchmark includes verified crash bugs with complete reproduction scripts, pre/post-fix APKs, crash logs, and rich metadata. We release the benchmark, toolchain, and Docker environments as open source.

AutoCrash reduces human labor by 75–150× compared to manual construction while achieving comparable quality. We believe this approach establishes a new paradigm for benchmark construction in software engineering—one grounded in reproducible software artifacts rather than synthetic data or LLM judgment.

---

## References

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

## Appendix A: Benchmark Schema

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

## Appendix B: Prompt Templates

### B.1 Extract Agent — Crash Classification Prompt

```
You are analyzing a GitHub issue to determine if it describes a crash bug
in a HarmonyOS application.

Issue Title: {title}
Issue Body: {body}

Determine:
1. Is this a crash bug (app crashes, freezes, or throws an unhandled exception)?
2. What type of crash is it?
3. What are the reproduction steps?
4. What are the preconditions?
5. What are the trigger conditions?

Respond in JSON format.
```

### B.2 Repro Agent — Script Generation Prompt

```
You are generating an automated test script for a HarmonyOS application.

Reproduction Steps:
{repro_steps}

Preconditions:
{preconditions}

Trigger Conditions:
{trigger_conditions}

Generate a HarmonyOS UI Automator test script that:
1. Sets up the preconditions
2. Executes each reproduction step
3. Checks for crash signals (process death, exception in logcat)

Use HarmonyOS testing APIs. Output executable Python/JS code.
```

### B.3 Curate Agent — Difficulty Assessment Prompt

```
You are assessing the difficulty of reproducing a crash bug.

Crash Type: {crash_type}
Reproduction Steps: {repro_steps}
Preconditions: {preconditions}
Trigger Conditions: {trigger_conditions}
Files Changed in Fix: {files_changed}
Lines Changed: {lines_added} added, {lines_deleted} deleted
Number of Repro Attempts Needed: {repro_attempts}

Rate each dimension from 1-5:
1. Reproduction Complexity: How many steps and conditions?
2. Trigger Rarity: How specific are the triggering conditions?
3. Environment Dependency: How much does it depend on specific environment?
4. Fix Invasiveness: How complex is the fix?

Provide ratings and brief justification for each.
```
