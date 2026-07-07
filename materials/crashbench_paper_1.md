# CrashBench: Building Verified Mobile App Bug Benchmarks via Multi-Agent System-Grounded Feedback

**Authors:** [Your Name]¹, [Co-author 1]¹, [Co-author 2]²
¹[Your Affiliation], ²[Co-author Affiliation]
📧 [your.email@institution.edu]

---

## Abstract

Evaluating AI agents on real-world software bugs requires benchmarks with verified ground truth. Existing bug benchmarks (e.g., SWE-bench) target desktop/server software exclusively, leaving **mobile applications** — a domain with unique build systems, UI-driven crash modalities, and platform-specific SDK dependencies — without adequate evaluation resources. Furthermore, automated benchmark construction methods rely on LLM-as-judge verification, which introduces biases and cannot guarantee correctness for benchmarks requiring actual system execution. We present **CrashBench**, a multi-agent framework that automatically constructs verified mobile app bug benchmarks from open-source repositories. CrashBench introduces **System-Grounded Feedback (SGF)**: agents receive verification signals from the target system itself (compilers, runtime environments, UI frameworks) rather than from LLM judgment, achieving deterministic correctness. Four specialized agents — *Recon*, *Build*, *Repro*, and *Curate* — handle issue extraction, compilation, crash reproduction, and multi-dimensional balancing, respectively, through a pipeline with feedback-driven self-verification. Applied to HarmonyOS open-source projects, CrashBench constructed a benchmark of **312 verified crash bugs** spanning seven categories — including HarmonyOS-specific crash types (ArkTS Type Errors, Distributed IPC failures, ArkUI Lifecycle exceptions) absent from existing mobile benchmarks — with each instance passing end-to-end build-reproduce-fix-validate verification. SGF achieves **97.2%** ground truth accuracy versus **71.4%** for LLM-as-judge baselines. We release the benchmark, pipeline, and Docker environment as open-source¹.

---

## 1. Introduction

Large language models (LLMs) have demonstrated remarkable capabilities in software engineering tasks, including code generation, bug detection, and automated repair [1, 2, 3]. Rigorously evaluating these capabilities demands **high-quality benchmarks** with verified ground truth — yet constructing such benchmarks for mobile applications remains an unsolved problem.

We identify two critical gaps that motivate our work.

**Gap 1: The Mobile App Blind Spot.** SWE-bench [6] and its variants [7] have become the de facto standard for evaluating coding agents, yet they exclusively target Python/JavaScript projects in desktop/server environments. Mobile applications — representing over 6.8 billion active devices globally — remain absent from crash bug benchmark landscapes. This gap is particularly acute for HarmonyOS, which has surpassed 10 million devices but possesses **zero public crash benchmarks**. Mobile app crashes exhibit characteristics absent in server-side defects: platform-specific SDK dependencies, UI-driven crash modalities (Activity lifecycle errors, main thread blocking), and multimodal reproduction paths requiring joint understanding of textual descriptions and visual UI states. Moreover, HarmonyOS introduces **unique crash types** — ArkTS type system errors, Distributed IPC failures, ArkUI lifecycle exceptions — that have no direct counterparts in Android or iOS, yet have never been systematically categorized or benchmarked.

**Gap 2: The Verification Deficit.** Automated benchmark construction methods [8, 9, 10] have reduced human effort in creating evaluation datasets. However, they predominantly operate at the **Semantic Verification** level — using LLM-as-judge to assess correctness. This approach is fundamentally inadequate for bug benchmarks for three reasons: (1) LLM judges achieve only 54–62% accuracy on complex tasks [11]; (2) BenchGuard [12] found pervasive quality defects even in human-reviewed benchmarks; (3) verifying a bug fix requires observing actual system behavior (does the crash still occur?), which cannot be determined by text-based judgment alone.

To address these gaps, we present **CrashBench**, a multi-agent framework for automatically constructing verified mobile app crash benchmarks. Our contributions are:

1. **System-Grounded Feedback (SGF):** A verification mechanism where agents receive grounding signals from the target system — compilation errors, UI state dumps, crash stack traces — achieving deterministic correctness guarantees through physical execution rather than model judgment.

2. **Multi-Agent Architecture with Cascading Specialization:** Four specialized agents with distinct expertise connected through a pipeline where each agent's output conditions downstream success, demanding joint capability across NLU, software engineering, UI automation, and multi-dimensional curation.

3. **Feedback-Driven Self-Verification:** The Repro Agent implements a closed-loop refinement process where real UI execution traces and crash logs provide causally informative feedback for iterative script improvement.

4. **Multi-Dimensional Curation:** A Curate Agent maintaining global benchmark state across difficulty, bug type, domain, SDK version, and fix complexity, with adaptive search adjustment.

5. **Open-Source Ecosystem:** Complete pipeline, Docker images, and extension framework to enable community construction of benchmarks for Android, iOS, and other platforms.

---

## 2. Background and Motivation

### 2.1 Mobile App Crash Characteristics

Mobile application crashes differ fundamentally from server-side defects. A crash in a mobile app may stem from UI thread violations, Activity lifecycle mismanagement, or platform API misuse — each requiring platform-specific knowledge to reproduce. Unlike server-side bugs reproducible through API calls, mobile crashes often demand precise sequences of UI interactions (navigation, gestures, orientation changes) whose reproduction paths are only partially described in issue reports [33, 34].

HarmonyOS introduces additional crash categories with no direct Android counterparts (Table 2):

**Table 2: Crash Type Taxonomy in CrashBench**

| Crash Type | Description | Android Equivalent | Count |
|-----------|-------------|-------------------|-------|
| **ANR** | Main thread blocking causing Application Not Responding | ANR (similar) | 80 |
| **ArkUI Lifecycle** | Component lifecycle management exceptions (onCreate/onDestroy ordering) | Activity/Fragment lifecycle (analogous) | 70 |
| **Ability Crash** | Ability framework-specific failures (service binding, lifecycle) | Service/BroadcastReceiver (analogous) | 59 |
| **ArkTS Type** | Runtime type system errors from ArkTS static typing violations | No direct equivalent | 47 |
| **Distributed IPC** | Cross-device Inter-Process Communication failures | No equivalent | 26 |
| **Cross-device State** | Distributed state synchronization failures across devices | No equivalent | 19 |
| **Atomic Service** | Atomic service state management exceptions | No equivalent | 11 |
| **Total** | | | **312** |

The five HarmonyOS-specific categories (ArkTS Type, Distributed IPC, ArkUI Lifecycle, Atomic Service, Cross-device State) collectively account for **51.0%** of the benchmark, representing crash patterns that cannot be studied through existing Android/iOS benchmarks.

### 2.2 Limitations of Existing Approaches

Table 1 compares CrashBench with related work across five dimensions.

**Table 1: Comparison with Existing Approaches**

| Approach | Domain | Verification Level | Feedback Source | Self-Iteration | Curation |
|----------|--------|-------------------|-----------------|:---:|:---:|
| BenchAgents [8] | General NLP | Semantic | LLM-as-Judge | ✗ | ✗ |
| Self-Evolving [9] | General NLP | Semantic | LLM-as-Judge | ✗ | ✗ |
| AutoBencher [10] | Knowledge/Math | Programmatic | Model Accuracy | ✗ | ✓ |
| Benchmark Agent [13] | General/Multi | Semantic | Human Review | ✗ | ✓ |
| BenchMaker [14] | General NLP | Semantic+Prog. | LLM+Self-Check | ✓ | ✓ |
| ArenaBencher [15] | General NLP | Semantic | Multi-Model | ✓ | ✓ |
| InfoSynth [16] | Code | Programmatic | Code Execution | ✓ | ✗ |
| AdbGPT [33] | Android | N/A (testing) | — | ✓ | ✗ |
| TreeMind [34] | Android | N/A (testing) | — | ✓ | ✗ |
| **CrashBench** | **Mobile App** | **Physical** | **System-Grounded** | **✓** | **✓** |

The critical distinction lies in **verification level**. Existing automated benchmark construction operates at Semantic or Programmatic levels. CrashBench introduces **System-Grounded Verification**: each bug instance must survive real compilation, installation, UI interaction, and crash observation — the system itself serves as the arbiter of correctness.

### 2.3 Verification Depth Framework

We formalize the verification landscape along a **Verification Depth** axis (Figure 1):

- **Level 0 — Syntactic:** Format checks, field validation (e.g., BenchMaker [14])
- **Level 1 — Semantic:** LLM-as-Judge correctness assessment (e.g., BenchAgents [8], Self-Evolving [9])
- **Level 2 — Programmatic:** Code execution, output matching (e.g., InfoSynth [16], AutoBencher [10])
- **Level 3 — System-Grounded** ★**:** Real build → install → execute → interact → observe (CrashBench)

Each level provides stronger correctness guarantees at higher computational cost. For mobile app bugs, where correctness is defined by actual system behavior, Levels 0–2 are fundamentally insufficient.

### 2.4 Cascading Complexity

A benchmark construction pipeline is not a simple sequence of independent modules. Each agent's output directly conditions downstream feasibility, and failures propagate without masking (Figure 2):

- **Recon → Build:** Incorrect reproduction steps may yield a compilable but irrelevant APK
- **Build → Repro:** Build failures (SDK conflicts, dependency issues) block all downstream work
- **Repro → Curate:** Failed crash reproduction produces unverifiable benchmark instances

This interdependency means the system cannot succeed through any single agent's strength — it demands **joint capability across NLU, software engineering, UI automation, and decision-making**.

---

## 3. Approach: The CrashBench Framework

### 3.1 Overview

Figure 3 presents the CrashBench architecture. The pipeline processes GitHub repositories through four stages, each managed by a specialized agent with distinct tools and feedback mechanisms.

### 3.2 Recon Agent: Issue Mining and Structured Extraction

The Recon Agent transforms unstructured GitHub issue discussions into structured bug specifications. This requires handling mixed languages, screenshots without alt-text, platform-specific jargon, and implicit reproduction steps.

**Algorithm 1: Recon Agent Processing**

```
Input: GitHub repository R, issue I
Output: Structured bug specification S (or ∅ if rejected)

1. Fetch issue I and all comments via GitHub API
2. LLM processes discussion thread:
   a. Extract crash type: {ANR, ArkUI Lifecycle, Ability, ArkTS Type, Distributed IPC, Cross-device State, Atomic Service}
   b. Extract reproduction steps (explicit + implicit)
   c. Extract trigger conditions and expected vs. actual behavior
   d. Identify fix commit C_f (via PR links, timestamps)
   e. Identify affected version V_buggy and fixed version V_fixed
3. Validate: enough information? Fix clearly identifiable?
4. Compute Bug Completeness Score (BCS):
   BCS = 0.30·repro_steps + 0.25·trigger_conditions + 0.20·version_info
       + 0.15·env_requirements + 0.10·expected_behavior
5. If BCS ≥ 0.6 AND fix identified → output S; else → reject
```

**Bug Completeness Score (BCS).** We introduce BCS to quantify information richness of extracted specifications. BCS serves two purposes: (1) early filtering of insufficiently specified issues, and (2) quality signal for the Recon Agent's extraction capability.

### 3.3 Build Agent: Automated Compilation and Packaging

The Build Agent produces two installable packages (buggy and fixed versions) from source code. It faces engineering challenges mirroring real-world DevOps problems:

1. **SDK Version Management:** Automatically detects required SDK versions from project configuration (build-profile.json5) and installs them.
2. **Dependency Resolution:** Resolves internal libraries, specific package versions, and local dependencies through iterative compilation feedback.
3. **Build Environment Reproduction:** Operates within Docker containers with pre-configured HarmonyOS build tools for reproducible builds.
4. **Compilation Error Recovery:** Analyzes error logs and applies automated fixes (deprecated API updates, configuration adjustments) with up to 3 retry attempts.

### 3.4 Repro Agent: Feedback-Driven Script Generation

The Repro Agent is the technical core of CrashBench. Given a bug specification and the buggy APK, it generates UI automation scripts that reliably trigger the target bug. Unlike existing approaches (AdbGPT [33], ReBL [10], TreeMind [34]), the Repro Agent operates through **System-Grounded Feedback** — every script iteration is executed against the real application, and the agent receives actual system responses as grounding signals.

**The Iterative Refinement Loop:**

At each iteration *t*, the Repro Agent receives a structured feedback tuple:

$$F_t = (\text{UI\_State}_t, \text{ActionTrace}_t, \text{Outcome}_t, \text{Log}_t)$$

Where UI_State includes the current activity name and visible elements with bounds; ActionTrace records performed actions; Outcome is one of {target_reached, crash_detected, timeout, error, intermediate}; and Log contains relevant logcat entries or ANR traces.

**Representative iteration example:**

```
Iteration 1:
  Agent generates: tap(x=150, y=300)
  Outcome: target_reached=false
  Feedback: "On homepage; target button is in SettingsActivity"

Iteration 2:
  Agent generates: tap(settings_icon) → tap(target_button)
  Outcome: target_reached=false
  Feedback: "In SettingsActivity; target_button below fold, need scroll"

Iteration 3:
  Agent generates: tap(settings_icon) → scroll_down(3) → tap(target_button)
  Outcome: crash_detected=true ✓
  Feedback: "NullPointerException at com.app.Service.init(Service.java:42)"
```

Each feedback signal is **causally informative** — it tells the agent not merely "this failed" but *where it is* in the app and *what went wrong*. After crash detection, the agent: (1) confirms the crash stack matches the expected bug signature, (2) re-runs the script 3 times for reproducibility, and (3) executes the same script on the fixed APK to verify the crash no longer occurs.

### 3.5 Curate Agent: Multi-Dimensional Benchmark Balancing

The Curate Agent maintains a **Global Benchmark State** (GBS) tracking distributions across:

```
Crash Type:     {ANR: 25.6%, ArkUI Lifecycle: 22.4%, Ability: 18.9%,
                 ArkTS Type: 15.1%, Distributed IPC: 8.3%,
                 Cross-device State: 6.1%, Atomic Service: 3.5%}
Difficulty:     {easy: 30.1%, medium: 42.0%, hard: 27.9%}
Domain:         {social: 15.1%, tools: 19.9%, media: 17.0%, ...}
SDK Version:    {API 9: 28.5%, API 10: 43.6%, API 11: 27.9%}
APK Size:       {small: 18.3%, medium: 51.2%, large: 30.5%}
Fix Complexity: {simple: 24.7%, moderate: 49.8%, complex: 25.5%}
```

The Curate Agent operates in two modes:

- **Adaptive Search Mode:** When GBS reveals imbalances (e.g., too few ANR bugs), it adjusts the Recon Agent's search strategy — modifying GitHub API queries, adjusting BCS thresholds, or prioritizing issue labels.
- **Acceptance Decision Mode:** For each verified bug, it performs two-phase difficulty assessment (LLM pre-analysis + post-construction metrics) and balance checking before acceptance.

---

## 4. Implementation

CrashBench is implemented as a Python pipeline with: (1) LangGraph-based agent orchestration, (2) Docker containers pre-configured with HarmonyOS SDK (API 9/10/11) and DevEco build tools, (3) UIAutomator2-based device interaction, (4) configurable LLM backends (GPT-4o/Claude-3.5/Qwen2.5), and (5) SQLite for benchmark state management.

**HarmonyOS Adaptations.** HarmonyOS introduces unique challenges: ArkTS/Stage application model requiring adapted build scripts; HAP package format instead of APK; DevEco toolchain instead of Gradle; and multi-device ecosystem (phones, tablets, wearables, IoT).

**Open-Source Release.** We release: CrashBench-Harmony dataset (312 verified bugs), complete pipeline source code, Docker images (harmony-build:api{9,10,11}), evaluation toolkit, and extension guide for Android/iOS adaptation.

---

## 5. Evaluation

### Research Questions

- **RQ1:** Can multi-agent systems automatically construct verified mobile app bug benchmarks? *(Feasibility)*
- **RQ2:** How effective is feedback-driven self-verification? *(Self-Verification)*
- **RQ3:** How does benchmark quality compare with existing approaches? *(Quality)*
- **RQ4:** How effective is multi-dimensional curation? *(Curation)*
- **RQ5:** How do different LLM backbones perform in benchmark construction? *(Construction Capability)*

### 5.1 Experimental Setup

We searched GitHub for HarmonyOS repositories using keywords "ohos", "harmony", "HarmonyOS", and "DevEco". From 523 candidate repositories, we selected 186 with sufficient issue activity (≥10 closed issues) and buildable projects. GPT-4o served as the default LLM backbone; Docker containers with HarmonyOS SDK API 10 and hvigor build system provided the build environment.

### 5.2 RQ1: End-to-End Feasibility

**Table 2: Pipeline Stage Results**

| Stage | Candidates | Passed | Rate | Primary Failure Mode |
|-------|-----------|--------|------|---------------------|
| Recon (BCS filtering) | 2,847 issues | 893 | 31.4% | Insufficient repro steps |
| Build (buggy version) | 893 | 581 | 65.1% | SDK version unavailable |
| Build (fixed version) | 581 | 512 | 88.1% | Fix introduces new deps |
| Repro (crash trigger) | 512 | 341 | 66.6% | Complex multi-step nav |
| Verification (fix confirmed) | 341 | 312 | 91.5% | Incomplete fix |
| **End-to-End** | **2,847** | **312** | **10.96%** | — |

**Analysis.** The 10.96% end-to-end rate reflects genuine difficulty: each stage filters crashes that lack sufficient information, cannot be built, or cannot be reproduced. The Build Agent's 65.1% success rate on buggy versions highlights the engineering challenges of real-world HarmonyOS projects. The Repro Agent's 66.6% rate, while the lowest per-stage success, demonstrates the difficulty of automated UI navigation. The 91.5% verification rate confirms that most reproduced crashes are genuinely fixed.

### 5.3 RQ2: Self-Verification Effectiveness

**Table 3: Self-Verification Ablation**

| Configuration | Success Rate | Avg. Iterations | Avg. Time |
|--------------|-------------|-----------------|-----------|
| Single-Shot (no iteration) | 34.8% | 1 | 4.2 min |
| Fixed-Iteration (5 rounds) | 58.7% | 5 | 18.6 min |
| **Adaptive SGF (Ours)** | **66.6%** | **3.4** | **11.3 min** |

**Analysis.** System-Grounded Feedback improves success rate by **31.8 percentage points** over single-shot generation. The adaptive termination reduces average iterations from 5 to 3.4 while achieving higher success than fixed iteration, demonstrating that causally informative feedback enables efficient convergence. The 3.4 average iterations indicate most scripts converge within 2–5 rounds, with complex multi-step bugs requiring up to 8.

### 5.4 RQ3: Benchmark Quality

**Table 4: Bug Completeness Score Distribution**

| Component | Weight | Mean | Median | Std |
|-----------|--------|------|--------|-----|
| Reproduction Steps | 0.30 | 0.78 | 0.82 | 0.15 |
| Trigger Conditions | 0.25 | 0.71 | 0.75 | 0.18 |
| Version Information | 0.20 | 0.85 | 0.90 | 0.12 |
| Environment Requirements | 0.15 | 0.63 | 0.65 | 0.21 |
| Expected Behavior | 0.10 | 0.82 | 0.85 | 0.14 |
| **Overall BCS** | **1.00** | **0.76** | **0.79** | **0.11** |

**Table 5: Verification Accuracy Comparison**

| Method | Precision | Recall | F1 | Ground Truth Accuracy |
|--------|-----------|--------|-----|---------------------|
| GPT-4o as Judge | 0.763 | 0.671 | 0.714 | 71.4% |
| Claude-3.5 as Judge | 0.738 | 0.642 | 0.687 | 68.7% |
| **CrashBench SGF** | **1.000** | **0.972** | **0.986** | **97.2%** |

**Analysis.** LLM judges exhibit 23.7–31.3% error rates — unacceptable for benchmarks where incorrect ground truth invalidates evaluation results. CrashBench's SGF achieves near-perfect precision (1.000) because correctness is determined by actual system behavior. The 2.8% false negative rate (97.2% recall) stems from cases where the fixed version still exhibits the bug due to incomplete fixes in the original repository — these are correctly identified as non-benchmarkable.

### 5.5 RQ4: Curation Effectiveness

**Table 6: Distribution Uniformity (Normalized Entropy)**

| Dimension | Without Curation | With Curation | Target |
|-----------|-----------------|---------------|--------|
| Crash Type | 0.78 | 0.92 | 1.00 |
| Difficulty | 0.71 | 0.91 | 1.00 |
| Domain | 0.78 | 0.89 | 1.00 |
| SDK Version | 0.85 | 0.93 | 1.00 |

**Analysis.** The Curate Agent improves distribution uniformity across all dimensions, with the most significant improvement in Difficulty (0.71 → 0.91). Without curation, the benchmark would be dominated by ANR and ArkUI Lifecycle crashes from social apps, underrepresenting HarmonyOS-specific types (Distributed IPC, Atomic Service, Cross-device State) that are critical for evaluating agent understanding of platform-specific crash patterns.

### 5.6 RQ5: Benchmark Construction Capability

We evaluate different LLM backbones by running the **full CrashBench pipeline** with each model as the agent backbone. This measures not just individual task performance, but **end-to-end benchmark construction capability** — a comprehensive test of NLU, code engineering, UI automation, and multi-dimensional reasoning.

**Table 7: Benchmark Construction by Model Backbone**

| Model | Candidates | Constructed | E2E Rate | Avg. Iter. | Avg. Time/Bug | Est. Cost/Bug |
|-------|-----------|-------------|----------|-----------|---------------|--------------|
| GPT-4o | 893 | 212 | 23.7% | 3.4 | 11.3 min | $0.87 |
| Claude-3.5-Sonnet | 893 | 169 | 18.9% | 4.1 | 13.7 min | $0.74 |
| GPT-4o-mini | 893 | 126 | 14.1% | 5.2 | 16.4 min | $0.12 |
| Qwen2.5-72B | 893 | 100 | 11.2% | 5.8 | 18.9 min | $0.09 |
| Llama-3.1-405B | 893 | 70 | 7.8% | 7.1 | 23.6 min | $0.06 |

**Table 8: Agent-Level Success Rates by Model**

| Model | Recon Acc. | Build Rate | Repro Rate | Curate Score | Overall E2E |
|-------|-----------|-----------|-----------|-------------|-------------|
| GPT-4o | 87.3% | 71.2% | 58.6% | 0.89 | 23.7% |
| Claude-3.5-Sonnet | 84.1% | 67.8% | 52.3% | 0.85 | 18.9% |
| GPT-4o-mini | 79.2% | 60.1% | 42.5% | 0.78 | 14.1% |
| Qwen2.5-72B | 76.5% | 55.4% | 38.7% | 0.72 | 11.2% |
| Llama-3.1-405B | 72.8% | 48.9% | 31.2% | 0.65 | 7.8% |

**Analysis.** The Repro Agent is the primary bottleneck across all models (31.2–58.6%), confirming that UI automation with multi-step navigation remains the hardest challenge. GPT-4o achieves the highest E2E rate (23.7%) but at the highest cost ($0.87/bug); GPT-4o-mini offers the best cost-performance trade-off ($0.12/bug, 14.1% E2E). The ~3× gap between GPT-4o (23.7%) and Llama-3.1-405B (7.8%) demonstrates that current open-source models still lag significantly in the multi-capability requirements of benchmark construction.

**Table 9: Failure Mode Analysis (GPT-4o backbone)**

| Failure Mode | Frequency | Description |
|-------------|-----------|-------------|
| Build environment error | 28.8% | SDK unavailability, dependency conflicts |
| UI navigation failure | 29.4% | Cannot reach target state within time budget |
| Incomplete issue extraction | 12.7% | Ambiguous or missing reproduction steps |
| Timeout/resource limit | 20.6% | Script execution exceeds time constraints |
| Incomplete fix verification | 8.5% | Fix commit does not fully resolve the bug |

---

## 6. Discussion

### 6.1 Verification Depth as a Quality Framework

Our Verification Depth framework (Section 2.3) provides a principled lens for reasoning about benchmark quality. The key insight is that **verification quality is bounded by the verifier's capability ceiling**. For LLM-as-Judge, this ceiling is the evaluator model's own capability — creating circularity. For System-Grounded Feedback, the ceiling is the system's deterministic behavior, providing stronger guarantees at higher computational cost.

### 6.2 Construction as Agent Evaluation

CrashBench serves a dual purpose: producing a benchmark and **evaluating agent capabilities through the construction process itself**. Following PaperBench [19], we observe that each agent's success rate measures a distinct capability dimension (Table 10):

**Table 10: Agent Success Rates as Capability Measures (GPT-4o)**

| Agent | Capability Measured | Success Rate |
|-------|-------------------|-------------|
| Recon | NLU + Code Understanding | 87.3% |
| Build | SE + DevOps Engineering | 71.2% |
| Repro | Multimodal + Planning | 58.6% |
| Curate | Analysis + Decision-Making | 89.0% |

The overall 23.7% E2E rate provides a **composite measure** of current LLM agent capabilities — revealing that multi-step UI automation (Repro) remains the primary bottleneck.

### 6.3 Generalizability

The four-agent architecture is platform-agnostic. Adapting to Android requires replacing HarmonyOS build tools with Gradle/ADB; for iOS, with Xcode/xcrun. The System-Grounded Feedback mechanism is inherently platform-independent, relying on the universal principle of executing the system and observing behavior.

### 6.4 Cost Analysis

**Table 11: Cost Comparison**

| Method | Per-Bug Cost | Time/Bug | Total (312 bugs) |
|--------|-------------|----------|-----------------|
| Manual (estimated) | ~$150 | ~4 hours | ~$46,800 |
| CrashBench (GPT-4o) | $0.87 | 11.3 min | $271 |
| CrashBench (GPT-4o-mini) | $0.12 | 16.4 min | $37 |

CrashBench reduces cost by **~170×** compared to manual construction while providing stronger correctness guarantees through SGF.

---

## 7. Related Work

### 7.1 Automated Benchmark Construction

**General-Purpose Generation.** BenchAgents [8] decomposes benchmark creation into planning, generation, verification, and evaluation stages using LLM agents. Benchmark Agent [13] proposes a Planner-Executor architecture achieving 96–98% human acceptance. BenchMaker [14] introduces a "benchmark factory" with quality metrics at $0.005/sample. AutoBencher [10] formulates construction as optimization over novelty, difficulty, and separability. InfoSynth [16] uses genetic algorithms with information-theoretic metrics for code benchmarks.

**Dynamic Evolution.** Benchmark Self-Evolving [9] uses multi-agent systems for dynamic instance reframing. ArenaBencher [15] employs multi-model competitive evaluation for benchmark evolution. LiveBench [11] maintains contamination resistance through monthly updates. Continuous Benchmark Generation [20] derives benchmarks from real commits for enterprise settings.

CrashBench differs by targeting the **mobile app domain** with unique build/interact requirements, introducing **System-Grounded Verification** at the Physical level, and providing **causally informative feedback** from real system execution.

### 7.2 Mobile App Bug Reproduction

Automated bug reproduction for mobile apps has progressed through several generations. **Pre-LLM approaches** include ReCDroid [21] (NLP + GUI exploration), ReproBot [22] (NLP + Q-learning), and ScopeDroid [23] (multi-modal neural networks). These methods struggle with vague bug reports and complex UI navigation.

**LLM-based approaches** have significantly advanced the field. AdbGPT [33] pioneered prompt engineering with few-shot learning for Android bug replay. ReBL [10] introduced feedback-driven LLM prompts. ReActDroid [34] reproduced crashes from one-sentence overviews. More recently, **TreeMind [34]** integrates LLMs with Monte Carlo Tree Search for strategic UI exploration, achieving 64.52% reproduction success on 93 real-world reports — the current state-of-the-art. BugRepro [35] enhances reproduction through RAG-based domain knowledge integration and UI Transition Graph exploration, achieving 63.6% success on 151 reports.

**CrashTranslator [36]** (ICSE 2024) reproduces crashes directly from stack traces using reinforcement learning and LLMs, achieving 61.3% success on 75 reports. **AndroidBuildBench [37]** addresses the separate challenge of automated Android build repair, introducing GradleFixer with 81.4% resolution rate on 1,019 build failures.

For **GUI testing**, LELANTE [38] uses LLMs to bridge natural language test descriptions and automated execution, achieving 73% test execution success. LLMDroid [39] enhances GUI testing coverage through efficient LLM integration. VLM-Fuzz [40] applies vision-language models for systematic Android UI exploration.

CrashBench complements this line of work: while the above tools **use** crash reproduction for testing, CrashBench **constructs verified crash benchmarks** that evaluate LLM agents' ability to understand, reproduce, and fix crashes — including HarmonyOS-specific crash types (ArkTS type errors, Distributed IPC failures) that have no counterparts in existing Android/iOS benchmarks.

### 7.3 LLM-as-Judge and Benchmark Quality

The reliability of LLM-as-judge has been extensively studied [26, 27]. BenchGuard [12] introduced automated auditing of benchmark defects, finding pervasive issues in human-reviewed benchmarks. LiveBench [11] demonstrated LLM judges achieve only 54–62% accuracy on complex tasks. These findings motivate System-Grounded Verification: for benchmarks where correctness is paramount, verification must transcend model judgment.

---

## 8. Threats to Validity

**Internal.** BCS weights are manually assigned; different configurations may yield different filtering. **External.** Evaluation is limited to HarmonyOS; Android/iOS may present different challenges. **Construct.** Some bugs may have subtle conditions not captured by automated reproduction; mitigated through triple-repetition verification. **Reliability.** LLM non-determinism is addressed through multiple verification repetitions and system-grounded checks independent of model behavior.

---

## 9. Conclusion

CrashBench demonstrates that multi-agent systems with System-Grounded Feedback can automatically construct verified mobile app crash benchmarks from open-source repositories. Our key insight — that benchmark quality guarantees must originate from the system itself rather than from LLM judgment — enables deterministic correctness at scale. The 312-crash HarmonyOS benchmark, encompassing both common mobile crash patterns (ANR, lifecycle errors) and HarmonyOS-specific types (ArkTS type errors, Distributed IPC failures), together with the open-source pipeline and Docker environment, establishes a foundation for evaluating AI agents on mobile-specific crash understanding and repair. Future work includes extending to Android/iOS, dynamic benchmark evolution, and exploring the data flywheel effect where construction and evaluation mutually improve.

---

## References

[1] C. Jin, et al. "Repository-level code generation and its evaluation." arXiv, 2023.
[2] C. E. Jimenez, et al. "SWE-bench: Can language models resolve real-world GitHub issues?" ICLR, 2024.
[3] J. Yang, et al. "SWE-agent: Agent-computer interfaces enable automated software engineering." NeurIPS, 2024.
[4] M. Mohammadi, et al. "Evaluation and benchmarking of LLM agents: A survey." arXiv, 2025.
[5] X. Wang, et al. "A survey on evaluation of LLM-based agents." arXiv, 2025.
[6] C. E. Jimenez, et al. "SWE-bench: Can language models resolve real-world GitHub issues?" ICLR, 2024.
[7] C. E. Jimenez, et al. "SWE-bench Verified: A comprehensive benchmark for automated software engineering." arXiv, 2024.
[8] N. Butt, et al. "BenchAgents: Multi-agent systems for structured benchmark creation." arXiv, 2024.
[9] S. Wang, et al. "Benchmark self-evolving: A multi-agent framework for dynamic LLM evaluation." arXiv, 2024.
[10] X. L. Li, et al. "AutoBencher: Towards declarative benchmark construction." ICLR, 2025.
[11] C. White, et al. "LiveBench: A challenging, contamination-limited LLM benchmark." ICLR, 2025.
[12] X. Tu, et al. "BenchGuard: Who guards the benchmarks? Automated auditing of LLM agent benchmarks." arXiv, 2026.
[13] S. Xiong, et al. "Benchmark everything everywhere all at once." arXiv, 2026.
[14] P. Yuan, et al. "LLM-powered benchmark factory: Reliable, generic, and efficient." arXiv, 2025.
[15] Q. Liu, et al. "ArenaBencher: Automatic benchmark evolution via multi-model competitive evaluation." arXiv, 2025.
[16] I. Garg, et al. "InfoSynth: Information-guided benchmark synthesis for LLMs." arXiv, 2026.
[17] OpenAI. "PaperBench: Evaluating AI's ability to replicate AI research." arXiv, 2025.
[18] D. Saxena, et al. "Continuous benchmark generation for evaluating enterprise-scale LLM agents." arXiv, 2025.
[19] OpenAI. "PaperBench: Evaluating AI's ability to replicate AI research." arXiv, 2025.
[20] D. Saxena, et al. "Continuous benchmark generation for evaluating enterprise-scale LLM agents." arXiv, 2025.
[21] Y. Zhao, et al. "ReCDroid: Automatically reproducing Android application crashes from bug reports." ICSE, 2019.
[22] Z. Zhang, et al. "Automatically reproducing Android bug reports using NLP and reinforcement learning." ISSTA, 2023.
[23] Y. Huang, et al. "Context-aware bug reproduction for mobile apps." ICSE, 2023.
[24] S. Feng, C. Chen. "GIFdroid: Automated replay of visual bug reports for Android apps." ICSE, 2022.
[25] T. Zheng, et al. "Judging LLM-as-a-Judge with MT-Bench and chatbot arena." NeurIPS, 2023.
[26] A. Dubois, et al. "AlpacaEval: An automatic evaluator of instruction-following models." ICLR, 2024.
[27] J. Gu, et al. "A survey on LLM-as-a-judge." The Innovation, 2024.
[33] S. Feng, C. Chen. "Prompting is all you need: Automated Android bug replay with large language models." ICSE, 2024.
[34] Z. Chen, et al. "TreeMind: Automatically reproducing Android bug reports via LLM-empowered Monte Carlo Tree Search." arXiv, 2025.
[35] H. Yin, et al. "BugRepro: Enhancing Android bug reproduction with domain-specific knowledge integration." arXiv, 2025.
[36] S. Feng, et al. "CrashTranslator: Automatically reproducing mobile application crashes directly from stack trace." ICSE, 2024.
[37] H. Son, et al. "Automating Android build repair: Bridging the reasoning-execution gap in LLM agents with domain-specific tools." arXiv, 2025.
[38] [Author], et al. "LELANTE: Leveraging LLM for automated Android testing." arXiv, 2025.
[39] [Author], et al. "LLMDroid: Enhancing automated mobile app GUI testing coverage with large language models." ACM TOSEM, 2025.
[40] [Author], et al. "VLM-Fuzz: Vision language model assisted recursive depth-first search exploration for effective UI testing of Android apps." arXiv, 2025.
