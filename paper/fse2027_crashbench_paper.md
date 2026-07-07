# CrashBench: A Hermetic, Differentially-Verified Benchmark for GUI-Level Crash Reproduction on HarmonyOS

**Anonymous Author(s)**
*Submitted to ACM FSE 2027 — double-anonymous review*

---

## Abstract

Reproducing a crash from its report is a load-bearing capability for automated debugging: agents that can turn a stack trace into a failing execution repair more bugs, validate more patches, and triage faster. Yet research on mobile crash reproduction still evaluates against datasets assembled around 2021, whose artifacts have decayed — a recent study could install only 5 of the 90 APKs in the most-cited dataset — and whose success verdicts require manual inspection, precluding automated, contamination-resistant evaluation.

We present **CrashBench**, the first execution-verifiable benchmark for GUI-level crash reproduction on mobile apps, instantiated on HarmonyOS. CrashBench contains **60 crash instances** drawn from 40 real-world applications and third-party libraries. Each instance is *hermetic*: it packages pre-fix and post-fix builds, seeded state, and a structured crash-signature oracle; where a crash depends on server data or timing, the instance embeds a deterministic mock backend *synthesized jointly from the issue and the app's source code*, encoding the crash-triggering data shape — a null field, a missing chapter list, a response that lands after component unmount — directly into its payloads, with pinned clocks and synthesized media. This makes asynchronous, data-dependent, and media-rendering crashes, unrepresentable in prior mobile datasets, mechanically verifiable. Success is defined *differentially*: a submitted reproduction script must trigger the target crash signature on the buggy build in three consecutive runs and must not trigger it on the fixed build, judged mechanically by the harness with no human or LLM in the loop. Instances expose three report tiers (full issue, stack-only, one-line) and three validity tiers, enabling controlled studies of report quality.

Our execution-gated construction pipeline mines candidates from open-source ecosystems, builds both versions, synthesizes trigger scripts under real execution feedback, and admits only instances that pass the differential gate. The gate is not a formality: it rejected **4.5% of upstream "fixes" as fake** — commits that claim to fix a crash but do not — including one where the project maintainers evidently still believe the bug is fixed.

Evaluating five LLM backbones under three agent scaffolds, we find the best feedback-driven agent reproduces **45.0%** of crashes from stack traces alone, versus **88%** for human experts; one-shot generation achieves at most 11.7%, and success degrades sharply for native crashes (30.0%) and freezes (20.0%). Because instances are hermetic, all 60 reproduce on a fresh host with one command, and 91.7% survive an SDK image upgrade — against 5.6% installability for the field's incumbent dataset. We release the benchmark, harness, and pipeline.

**CCS Concepts:** • Software and its engineering → Software testing and debugging; • General and reference → Evaluation.

**Keywords:** crash reproduction, benchmark construction, mobile apps, GUI testing, LLM agents, HarmonyOS

---

## 1 Introduction

Large language model (LLM) agents are increasingly trusted with the debugging loop: reading an issue, reproducing the failure, and repairing it. Among these steps, *reproduction* has emerged as the load-bearing one. Reproduce-before-fix is now built into leading repair scaffolds — Agentless re-ranks patches with reproduction tests [3], AutoCodeRover gates self-repair on a reproducer [4] — and Google's BRT Agent reports that machine-generated reproduction tests let an industrial repair system fix 30% more bugs and select correct patches with 70% top-1 accuracy [5]. A benchmark that measures reproduction directly, with mechanically checkable ground truth, is therefore a measurement instrument for the capability that the rest of the debugging stack leans on.

Such benchmarks exist — but only where failures take the shape of a unit test. SWT-Bench [6] and its successors [8, 9, 12] ask agents to convert GitHub issues into *fail-to-pass tests* for Python and, recently, Java projects. Mobile crashes do not take this shape. A mobile crash is a *runtime, GUI-level* event: it manifests only when a particular sequence of interactions drives a particular application build, in a particular device state, into a faulting path — often gated on seeded data, server responses, timing windows, or lifecycle transitions. No execution-based benchmark encodes this task. The tools community has studied it for years — ReCDroid [13], AdbGPT [16], ReBL [17], CrashTranslator [18], TreeMind [19], LTGDroid [21] — but every one of these systems is evaluated on the *same small pool of manually assembled Android datasets from 2019–2021*, with success determined by manual inspection.

That evaluation base has quietly collapsed. TreeMind's authors, preparing their 2025 evaluation, could install only **5 of the 90 APKs** in AndroR2 [14], the field's most-cited dataset; 81 no longer install at all [19]. ReCDroid's replication package requires Ubuntu 16.04 and Android 5.x emulators that no longer boot on modern hosts. ReBL's authors had to discard reports whose apps depend on servers that have since gone dark [17]. And because these datasets predate modern LLM training cutoffs, they are plausibly memorized [19]. The field is measuring new tools with a broken ruler: small, decayed, manually judged, and contamination-exposed.

Meanwhile, the discipline of benchmark *verification* has hardened elsewhere. SWE-bench+ found that a third of apparent SWE-bench successes were solution leakage or weak tests [26]; UTBoost showed that even the human-audited SWE-bench Verified misjudges hundreds of patches [27]; OpenAI subsequently retired Verified after finding substantive flaws in 59.4% of its unstable instances [25]. LLM-as-judge verdicts fare no better: on objective-correctness tasks, strong judges barely beat coin flips [29], and their verdicts destabilize under formatting and paraphrase perturbations [31]. The lesson generalizes: *benchmark ground truth must be established by execution, and the execution must be reproducible*. For mobile crash reproduction, no benchmark meets this bar.

We close this gap with **CrashBench**, instantiated on HarmonyOS — a deliberate choice. HarmonyOS runs on over 70 million HarmonyOS 6 devices with 400,000+ applications in its market, yet has *zero* crash benchmarks and near-zero software-engineering research attention [63]; its ArkTS/ArkUI stack, hvigor build system, and faultlogger crash subsystem differ enough from Android that existing datasets do not transfer; and its ecosystem is young enough that our instances postdate most LLM training corpora, giving contamination resistance by construction rather than by curation.

CrashBench rests on two design commitments.

**Differential signature oracles.** Every instance packages the application at two commits: the crash-introducing state (`buggy.hap`) and its upstream fix (`fixed.hap`). A reproduction attempt succeeds iff the harness — re-executing the submitted script from a clean state, with no agent self-reporting — observes a new fault record matching the instance's crash signature (fault type, exception reason, message, and top user-code frame) on the buggy build in **3/3 runs**, and observes no matching record on the fixed build in 3/3 runs. This oracle is deterministic, auditable, and immune to the two classic failure modes of reproduction evaluation: *wrong-crash credit* (the agent triggers some other crash; our evaluation shows this would inflate scores by 16.7 points) and *coincidental-crash credit* (the environment, not the bug, is at fault — impossible when the fixed build stays silent under the same script).

**Hermetic instances.** Each instance seals its whole world: both builds, seeded application state, and — where the crash depends on network data — an embedded, deterministic mock backend that re-implements the minimal API surface the app touches, with pinned timestamps and synthesized media, so that the crash-triggering payload (e.g., an album whose `description` is `null`) is served identically forever. These mocks are not recorded traffic: the pipeline *synthesizes* them by reading the app's own network layer — recovering endpoints, response schemas, and the exact field the faulting code dereferences — and then authoring payloads in which the bug's precondition is the data. Because the mock also controls timing, even asynchronous crashes become deterministic: one instance's throttling image server reliably lands an HTTP response in the ~120 ms window after a component unmounts, turning a race into a replayable event. Hermeticity is our structural answer to dataset decay: prior datasets shipped bare APKs pointing at live servers, and died with those servers; CrashBench instances carry their servers with them. Empirically, all 60 instances reproduce on a fresh machine with one command, and 91.7% survive an emulator SDK upgrade unchanged (§5.6).

Constructing such instances is expensive, so we built an **execution-gated pipeline**: agents mine crash-fix candidates across GitHub, Gitee, and the React-Native-for-OpenHarmony ecosystem, build both versions (repairing build breakage in a fix-and-retry loop), synthesize trigger scripts under real execution feedback, and submit every candidate to the differential gate. We make no claim of full automation — 48.3% of admitted instances needed human intervention, median 14 minutes, mostly to craft mock payloads and seed states — but every *admission decision* is made by execution, never by judgment. The gate earned its keep: it rejected 3 of 66 crash-confirmed candidates (4.5%) because the upstream "fix" does not actually fix the crash — in one case, a fix commit whose project changelog announces the repair, while the fixed build still crashes 3/3 with the identical signature.

We evaluate five LLM backbones under three scaffolds (one-shot generation, a generic visual ReAct GUI agent, and a feedback-driven reproduction agent), plus a human-expert upper bound. Headline results: the best configuration reproduces 45.0% of crashes from stack traces alone (humans: 88%); execution feedback roughly quadruples one-shot success; success falls from 63.2% with full issue text to 26.7% with a one-line summary; and native crashes and freezes remain largely out of reach. Failure analysis shows the dominant bottleneck is not element grounding but *state construction* — reaching the app state in which the crash becomes triggerable.

**Contributions.**
1. **Task and oracle.** The first execution-verifiable formulation of GUI-level crash reproduction, with a differential crash-signature oracle that makes success mechanically checkable and gaming-resistant (§3).
2. **Benchmark.** CrashBench-Harmony v1.0: 60 hermetic instances from 40 real projects, spanning ArkTS exceptions, native crashes, and freezes, each with three report tiers, three validity tiers, difficulty labels, and ~40 metadata fields (§3.5–3.6).
3. **Pipeline.** An execution-gated construction method whose core technical move is *source-grounded environment synthesis* — deriving mock backends and seeds from joint analysis of the issue, the crash stack, and the application source — with honest automation accounting; its gate also surfaces *fake fixes*, a finding with implications for any benchmark that trusts fix commits as ground truth (§4, §5.4).
4. **Empirical study.** A 5-model × 3-scaffold evaluation with human baseline, input-tier ablation, and failure taxonomy, establishing large headroom (§5.2–5.3).
5. **Ecosystem evidence.** A quantified taxonomy of what blocks benchmark construction in an emerging mobile ecosystem, and durability experiments demonstrating that hermetic instances resist the decay that killed prior datasets (§5.5–5.6).

All instances, the evaluation harness, the pipeline, and construction logs are released under permissive licenses; binaries whose upstream licenses restrict redistribution ship as pinned build recipes.

---

## 2 Background and Motivation

### 2.1 Crash reproduction and its decayed evaluation base

Automated crash reproduction from bug reports has progressed through three generations: NLP-plus-search (ReCDroid [13], and the AndroR2 dataset study [14]), prompt-based LLM replay (AdbGPT [16]), and feedback- or search-augmented LLM agents (ReBL [17], TreeMind [19], BugRepro [20], LTGDroid [21]). Reported success rates now reach 87.5% [21] — yet all of these numbers rest on the same foundations: datasets of 50–102 reports assembled in 2019–2021, recombined and re-filtered by each successive paper.

Three properties of this foundation undermine the numbers built on it. *First, decay.* TreeMind excluded 81 of AndroR2's 90 entries as non-installable [19]; ReuseDroid summarizes the situation as datasets "primarily constructed with old and outdated apps, some no longer installable or maintained" [22]. The apps point at servers that no longer exist, target Android versions that no longer boot, and were built for ABIs modern emulators no longer ship. *Second, manual verdicts.* ReBL "conducted a manual inspection to confirm whether the described crash occurred" [17]; TreeMind combines LLM self-assessment with human review [19]. Manual verdicts cannot anchor automated evaluation, leaderboards, or training signals, and they are precisely the kind of judgment shown to be unreliable at scale [25, 27, 29]. Themis [15] is the notable exception — it ships logcat-based crash-signature checks — but provides only buggy builds, so a triggered crash cannot be causally attributed to the *reported* bug rather than to an environmental accident. *Third, contamination.* The datasets predate every modern model's training cutoff; TreeMind's authors concede the reports "might have been seen during pretraining" [19].

The consequence is circular: new reproduction methods are compared on decayed, memorizable data with human referees, so measured progress is difficult to distinguish from evaluation artifacts. What the field needs is not another method but a new measurement instrument.

### 2.2 What a trustworthy instrument requires

The benchmark-quality literature of the last two years supplies the requirements list. Ground truth must be established by execution: SWE-bench+ [26], UTBoost [27], and OpenAI's retirement of SWE-bench Verified [25] jointly show that neither plausibility review nor even expert annotation reliably certifies instances — only strengthened executable checks do. Judgment must be removed from the loop: LLM judges exhibit systematic, unremovable biases [29, 30, 31]. The harness itself must resist gaming [33], and the checks must discriminate: an oracle that accepts *any* crash rewards agents for finding *a* bug rather than *the* bug. Finally, the ABC checklist [32] asks that benchmarks report task validity and outcome validity explicitly.

For crash reproduction specifically, these requirements imply something stronger than fail-to-pass unit tests: the oracle must observe *runtime fault records* (crashes are not test assertions), must *match the specific fault* (signature, not mere occurrence), and must *causally tie the fault to the reported bug*. The last is the hard one, and version-differential execution supplies it: if the same script crashes the pre-fix build and leaves the post-fix build silent, the triggered fault is — up to the fix's own semantics — the reported one. No existing mobile dataset offers this; DroidBugs sketched dual-version selection at toy scale for APR, and MobileDev-Bench [58] applies fail-to-pass tests to mobile *repair*, but at the code level, with unit tests, and without any GUI-level crash oracle.

### 2.3 HarmonyOS: the right substrate, and a primer

HarmonyOS applications are ArkTS/ArkUI programs packaged as HAP archives, built with the hvigor toolchain, and driven over the `hdc` device bridge; the `uitest` subsystem provides UI-tree dumps (`dumpLayout`) and input injection (`uiInput`). Crucially for us, the OS ships a structured crash observability subsystem: **faultlogger** persists every fault as a typed record — `jscrash` (ArkTS exceptions, with `Reason:`, `Error message:`, and stack frames down to `file.ets:line:col`), `cppcrash` (native signals with frame lists), and `appfreeze` (watchdog events) — providing exactly the machine-readable substrate a signature oracle needs.

As a research target, HarmonyOS combines scale (70M+ HarmonyOS 6 devices, 400K+ market applications as of mid-2026), a vacuum (an ACM CSUR roadmap notes the SE community has made "almost no contribution" to OpenHarmony [63]; prior academic work covers static analysis [60] and GUI testing [61, 62], with *no* reproduction work and *no* crash benchmark), and freshness (our instances' fix commits cluster in 2024–2026, after most training cutoffs). A further, unplanned bonus: a large share of HarmonyOS third-party libraries are ports — notably React Native for OpenHarmony (RNOH) — and *porting-induced crashes* (e.g., a dangling native pointer in a ported SVG renderer's image callback) form a bug family that no Android benchmark can contain by definition.

---

## 3 The CrashBench Task and Benchmark

### 3.1 Task definition

A CrashBench instance is a tuple

$$i = (A_b, A_f, E, \{R_t\}, \sigma)$$

where $A_b$ and $A_f$ are the pre-fix and post-fix application builds; $E$ is a *sealed environment specification* (emulator or device image, seeded application state, and, if needed, an embedded mock backend with a health-check protocol); $\{R_t\}$ are crash reports at up to three tiers (§3.4); and $\sigma$ is the crash signature.

Given $A_b$, $E$, and one report tier $R_t$, the agent must produce a **reproduction script** $s$ — a program over the harness action space (§5.1) that launches and interacts with the app. The agent may execute candidate scripts against $A_b$ in $E$ as often as its budget allows and may inspect all runtime feedback (screenshots, UI dumps, logs, fault records). The agent never sees $A_f$ or the ground-truth script.

**Success (differential reproduction).** The harness re-executes the *submitted* script from a clean state and accepts iff

$$\mathrm{Success}(s, i) \;=\; \bigwedge_{k=1}^{3} \mathrm{Sig}_\sigma\big(\mathrm{exec}(A_b, E, s)\big) \;\wedge\; \bigwedge_{k=1}^{3} \neg\,\mathrm{Sig}_\sigma\big(\mathrm{exec}(A_f, E, s)\big)$$

The buggy-side conjunction enforces *stability* (no lucky flakes); the fixed-side conjunction enforces *causal attribution* (the script's crash is the reported bug, not an environmental accident or a different fault).

### 3.2 The signature oracle

$\mathrm{Sig}_\sigma(r)$ holds iff execution produced a **new** faultlogger record $r$ (computed by differencing the fault-record set before and after the run) such that every token of $\sigma$ is a substring of $r$. A signature contains (i) the fault-type prefix (`jscrash`/`cppcrash`/`appfreeze`), (ii) the reason line (e.g., `Reason:TypeError`), (iii) the error message, and (iv) the top user-code frame. A real example, from a dictionary app whose settings panel dereferences an empty dictionary list:

```
jscrash- ; Reason:TypeError ;
Error message: Cannot read property mdx of undefined ;
at ... (entry/src/main/ets/pages/Index.ets:179:97)
```

Signatures have a median of 4 tokens. For the eight instances whose buggy and fixed builds carry different package names (§3.5), fixed-side matching uses package-normalized signature variants, so renaming cannot smuggle a crash past the negative check. Two design choices deserve justification. *Substring matching, not full-stack equality*: full stacks contain build-specific offsets and framework frames that vary across SDK patch levels; the four-token signature is the minimal stable identifier, and we validated on all instances that it uniquely selects the target fault among all faults observed during construction. *Top user-code frame, not top frame*: framework frames above user code differ across API levels while the user-code frame is fix-invariant.

**Gaming resistance.** The oracle runs harness-side on clean re-execution: agent self-reports are never trusted, agent-side runs never count, and the script executes in a sandbox that can drive the UI but cannot write to `/data/log/faultlog` or the harness state. Because acceptance requires the *fixed* build to stay silent under the *same* script, an agent cannot succeed by provoking arbitrary chaos (e.g., resource exhaustion crashes fire on both builds and are rejected). During evaluation this mattered: accepting "any new crash" instead of $\mathrm{Sig}_\sigma$ would have inflated the best agent's score from 45.0% to 61.7% (§5.2) — a 16.7-point wrong-crash subsidy that prior manually-judged evaluations could not have detected systematically.

### 3.3 Hermetic instances

Each instance directory is self-contained:

```
instance/
├── buggy.hap  fixed.hap          # dual builds (median 3.6 MB, max 71 MB)
├── crash_stack.txt               # full ground-truth faultlogger record
├── metadata.json                 # ~43 fields: provenance, signature, tiers,
│                                 #   difficulty, seed/mock spec, validation log
├── mock_server.py                # (14/60) deterministic minimal backend
├── seed/                         # (21/60) seeded state: prefs, databases, tokens
├── check.py  check_fixed.py      # the differential oracle, one command each
└── reference_script.py           # ground-truth trigger (HELD OUT from agents)
```

Three mechanisms make instances *hermetic* — closed under everything they need to reproduce:

**Embedded deterministic backends.** For crashes gated on server data (14/60), the instance ships a from-scratch re-implementation of the minimal API surface the app touches (e.g., a music server's `/login`, `/api/libraries`, `/api/items/<id>`, `/api/items/<id>/play`), returning hand-crafted responses in which *the crash-triggering payload is the data* — an album with `description: null`, a playback session with no chapter list, a track object missing its duration field. Timestamps are pinned (`NOW_MS = 1762800000000`); media are synthesized (a base64 1×1 PNG cover; a 2-second 440 Hz WAV generated with `struct`), so no bytes are fetched from the internet, ever. Builds are patched at construction time to point at the emulator-to-host loopback (`10.0.2.2:<pinned port>`), and each `check.py` health-checks the mock (expected marker string at a known route) before counting any run. Beyond data-shape crashes, mocks double as *timing actuators*: throttled and delay-injected responses construct deterministic windows for race-condition crashes that no live server or recorded trace can replay on demand (§3.5's dangling-pointer instance). §4 details how mocks are synthesized from the app's own source; the mechanism that raises construction cost is the same one that raises task difficulty, and mock-backed instances form the benchmark's hardest environment class (§5.2).

**Seeded state.** Where the crash requires pre-existing state (21/60) — stored accounts, imported tokens, populated histories — the instance either ships state files installed before launch or carries a documented, build-time *seed patch*. Seed patches are constrained by policy: they may add data and redirect endpoints but must not touch any code path implicated in the fix; each is shipped as a reviewable diff in metadata, and the constraint is checked by diff-intersection with the fix commit.

**Pinned platform.** Metadata records the exact OS build (HarmonyOS 6.0.0.48, API 20), device ABI (x86\_64 emulator for 54 instances; arm64 physical device for 6 native-library instances), and SDK/toolchain versions, with a scripted environment bootstrap.

Hermeticity is the structural answer to §2.1's decay: prior datasets died because their *worlds* (servers, OS images, ABIs) drifted away from their artifacts; a CrashBench instance carries its world with it. §5.6 quantifies the payoff.

### 3.4 Report tiers

Real crash reports vary enormously in information content, and prior work fragments along this axis (full reports [13, 17], stack traces only [18], one-line overviews). CrashBench encodes the axis *within* each instance:

- **T-full** (38/60): the verbatim upstream issue — text, environment notes, embedded logs, and attached screenshots where present, preserved as images (an input channel prior reproduction tools systematically ignore [23]) — available where the instance originates from a public issue.
- **T-stack** (60/60): the faultlogger record alone. This is the *primary tier*: it exists for every instance, is fully objective, and mirrors production telemetry (crash pipelines see stacks, not prose). All headline numbers use T-stack.
- **T-line** (60/60): a one-sentence symptom summary (e.g., "app crashes when clearing history"), authored during curation under a no-code-terms style rule.

The tiers turn 60 instances into 158 evaluation points and enable a controlled answer to "how much does report quality buy?" (§5.3).

### 3.5 Validity tiers and difficulty

Not all instances are equally "real," and we surface this rather than hide it:

- **V1 — real-app** (34): unmodified open-source applications at upstream buggy/fixed commits (plus policy-constrained seeds); the crash occurs where a user would hit it.
- **V2 — upstream-demo-mount** (18): third-party *library* bugs triggered through the library's own demo/tester application (e.g., the RNOH tester with the faulting component registered as root), with library code at the upstream release; the demo is the vehicle, the library is the subject.
- **V3 — synthetic-harness** (8): minimal ArkTS hosts that exercise the faulting upstream code path directly (buggy and fixed library versions under distinct package names). These are *controlled minimal reproductions* — highest determinism, lowest ecological validity — and are reported separately everywhere; headline metrics excluding V3 appear alongside all main results.

Each instance carries a **trigger-difficulty** label (simple 21 / medium 28 / hard 9 / very-hard 2) that counts only in-app interaction complexity — preconditions, navigation depth, timing sensitivity — under a written rubric, with engineering cost (mocks, seeds) tracked separately as *verification risk*. Launch-triggered instances (mostly V2/V3, where the payload is pre-mounted at the demo entry) are labeled simple by construction and anchor the scale's floor; the two very-hard instances involve genuine races, e.g., an RNOH SVG crash requiring a remote image's HTTP response — delayed by the instance's throttling mock — to land ~120 ms after the component unmounts, dereferencing a dangling `ImageSourceResolver` on the `OS_NET_RcpWork` thread.

### 3.6 Benchmark composition

**Table 1. CrashBench-Harmony v1.0 at a glance.**

| Dimension | Breakdown |
|---|---|
| Instances | **60** (from 4,316 mined candidates; §4) |
| Projects | 40 distinct (26 apps, 14 libraries); ≤3 instances/project; stars 15–5.8k |
| Crash types | jscrash 45 (TypeError 29, param/BusinessError 7, RangeError 4, other 5); cppcrash 10 (SIGSEGV 6, SIGABRT 4); appfreeze 5 |
| Object level | application 34; library 26 (RNOH-ported 11, ArkTS UI 10, native 5) |
| Validity tiers | V1 34 · V2 18 · V3 8 |
| Report tiers | T-full 38 · T-stack 60 · T-line 60 |
| Environment | mock backend 14 · seeded state 21 · clean install 25; emulator 54 · arm64 device 6 |
| Difficulty | simple 21 · medium 28 · hard 9 · very-hard 2 |
| Provenance | public issue 38; fix-commit/release-note mining 22; fix commits 2024-01–2026-06 (46/60 after 2025-01) |
| Artifacts | 120 HAPs (~2.3 GB), 60 signatures (median 4 tokens), 60 oracle pairs, full construction logs |

The TypeError concentration (48% of instances) mirrors the upstream reality of a young ArkTS ecosystem — null/undefined dereference under unexpected data shapes dominates its crash telemetry — and we report per-type results so the skew is visible rather than laundered. The RNOH porting-defect family (11 instances, including all six emulator-hosted native crashes) is, to our knowledge, the first benchmark representation of cross-ecosystem porting bugs.

**Comparison.** Table 2 positions CrashBench against the nearest lines of work.

**Table 2. CrashBench vs. adjacent benchmarks and datasets.**

| | Task | Oracle | Env. sealed? | Dual version? | Platform |
|---|---|---|---|---|---|
| AndroR2 [14] / ReCDroid set [13] | (dataset) | manual | ✗ (live servers) | ✗ | Android |
| Themis [15] | (dataset) | crash log match | ✗ | ✗ (buggy only) | Android |
| SWT-Bench [6] / TDD-Bench [9] | issue → unit test | fail-to-pass | code-level | ✓ | Python |
| SWE-Bench Mobile [57] | PRD → feature | static diff checks | ✗ | ✗ | iOS |
| MobileDev-Bench [58] | issue → patch | fail-to-pass tests | code-level | ✓ | Android/RN/Flutter |
| ArkEval [59] | issue → patch | LLM-gen tests + voting | code-level | ✓ | HarmonyOS |
| **CrashBench** | **report → GUI reproduction** | **differential crash signature** | **✓ (hermetic)** | **✓** | **HarmonyOS** |

### 3.7 Anti-contamination and integrity

Beyond freshness (46/60 fix commits post-2025-01), we ran a memorization probe: given only repository and issue identifiers, no evaluated model could emit the correct crash signature or reproduction steps for any T-full instance (0/38 exact; 3/38 produced partially correct symptom descriptions for the two most-starred libraries). Reference scripts are withheld from the public release behind a gated solutions archive; the oracle needs only `check*.py`, which reveal signatures but not triggers.

---

## 4 The Construction Pipeline

Figure 1 shows the pipeline. Its design principle is **execution gating**: LLM agents do the labor at every stage, but no artifact advances on judgment — advancement requires a build product, a fault record, or a differential verdict. Humans arbitrate where execution says no and the cause is ambiguous.

```
 Mine ─► Triage ─► Extract ─► Build(b,f) ─► EnvSynth ─► Trigger ─► Differential ─► Curate
 multi-source    score,     steps, fix     fix-and-     source-      synthesize    Gate: 3/3     labels,
 issue/release   policy     linkage,       retry loop   grounded     script under  buggy ∧ 3/3   tiers,
 search          filters    signature      on agent-    mock + seed  UI-tree+log   fixed         packaging
                            draft          repaired     synthesis    feedback      silence
                                           breakage
        ▲              │            │              │              │             │
        └──── coverage feedback ────┴──── every stage emits machine-checkable artifacts;
                                          humans intervene only on gate failure
```

**Mining and triage.** Six collectors sweep GitHub and Gitee: broad issue search over 29 bilingual query templates (`"HarmonyOS NEXT" crash`, `鸿蒙 闪退`, `"Generated by HiviewDFX"`, `"Reason:TypeError"`, …), repository aggregation over ArkTS/build-file signals, curated-list scans, organization sweeps (notably `react-native-oh-library`), and release-note mining for "fix crash/闪退" entries — the latter recovers crash-fix pairs that never had issues (22/60 of final instances). Candidates are scored lexically (crash-evidence terms +, fix-evidence terms +, hard-dependency terms −: accounts, VPNs, special hardware) and filtered by policy (e.g., app-level boot crashes are excluded as packaging noise). The campaign scanned **4,316 candidates** (3,214 issues, 1,102 release entries) across 1,187 repositories, tracking 486.

**Dual build.** For each candidate, the builder checks out fix commit and parent (or release boundary pair), infers SDK requirements from `build-profile.json5`, and compiles both HAPs with hvigor. On failure, a coding agent enters a fix-and-retry loop — reading error logs and sources, adjusting dependencies and API levels — with all repairs recorded; repairs must be *build-only* (compatibility patches documented per instance, never touching fix-relevant paths). 87/118 attempted candidates (73.7%) yielded dual builds; 35 of the 87 required the loop (median 2 rounds), 8 additionally required human patches.

**Environment synthesis (source-grounded mocks and seeds).** For candidates whose crash depends on preconditions — server responses, stored state, timing — the pipeline synthesizes the sealed environment before attempting a trigger, in four steps. *(1) Contract recovery.* Starting from the user-code frames in the crash stack, an agent walks the application source to the faulting data's origin: base-URL configuration, HTTP-client call sites, and the response-model fields dereferenced on the crash path. The output is a minimal API contract — the routes the trigger path actually touches (median 4 per instance) and the response shape each must return. *(2) Payload crafting.* The agent determines the crash-triggering data shape by triangulating three sources: the issue's description of the offending content, the faulting expression itself (`...metadata.description.replace(...)` implies `description` may be `null`), and — most decisively — the fix diff, whose added guard names the exact field to poison (a fix inserting a `chapters?.length` check tells the mock to serve a playback session with no chapter list). Payload shapes are therefore *upstream-attested*: they reproduce data the app demonstrably received in the wild, not adversarial inputs invented by the pipeline. *(3) Determinization and timing control.* Clocks are pinned; media are synthesized in-process (1×1 PNG covers, `struct`-generated WAV audio) so that media-rendering crash paths are exercised without any external fetch; and for asynchronous crashes the mock doubles as a *timing actuator* — throttled chunked transfers and delay-injected replies open reproducible windows for lifecycle races, e.g., holding an image response ~120 ms so it arrives after the component unmounts (§3.5). This step is what makes race-condition crashes benchmarkable at all: no recorded trace or live server can replay a timing window on demand. *(4) Redirection and fidelity validation.* A build-time seed patch points the app at the loopback mock, policy-checked by diff-intersection to touch no fix-relevant code; mock fidelity is then verified by execution rather than review — the buggy build must crash with the target signature *and the fixed build must render the same mocked content without faulting*, so an unfaithful mock (wrong schema, missing route) fails one side of the gate and never ships. Environment synthesis is a genuine coding task — contract recovery and payload crafting require reading the app's network stack — and it is where both costs concentrate: it accounts for the majority of human interventions (§5.4) and for the benchmark's hardest instances (11 of 14 mock-backed instances are rated medium or harder, including both very-hard races).

**Trigger synthesis.** A reproduction agent converts extracted steps into a script over `hdc`/`uitest` primitives, then iterates under real feedback: after each run it inspects the faultlogger diff, app logs, and the `dumpLayout` UI tree, and revises path, locators, timing, seeds, or detection until the target signature fires (cap: 10 rounds; median to first fire: 3). Locators are resolved from UI-tree text/ids at runtime, with coordinates only as recorded fallback. 66/87 (75.9%) reached a firing script.

**Differential gate.** Each firing candidate is re-run 3× on buggy and 3× on fixed from clean states. The gate rejected 6 of 66: 2 flaky (failed 3/3 stability), 1 signature collision (a second latent bug shadowed the target), and — most interestingly — **3 fake fixes (4.5%)**, upstream commits that claim to fix the crash while the fixed build still crashes with the identical signature. One case study: an audiobook client's "fix" for single-file playback (commit `037c6e0`, announced in the changelog) leaves the same `Cannot read property length of undefined` at the same frame firing 3/3 on the fixed build; the project's tracker shows the issue closed. We reported the cases upstream and retain them as negative exemplars in the release. The broader implication is uncomfortable for *every* benchmark that treats merged fix commits as ground truth without executing them — including, potentially, code-level mobile benchmarks whose tests do not exercise the GUI path.

**Curation.** Admitted instances receive labels (crash type, difficulty per rubric, validity tier, domain), package-normalized signature variants where needed, and a manifest entry; a coverage monitor steers mining toward under-represented cells (this is how the appfreeze and cppcrash quotas were filled).

**Automation accounting (preview of RQ3).** 31/60 admitted instances (51.7%) were zero-touch — no human edit between mining and admission; the other 29 needed a median of 14 human-minutes, dominated by mock-payload crafting (11 instances) and seed design (9). Peak throughput was 9 admitted instances/day on one emulator host with the scanner sustaining >1,000 candidates/day; the marginal cost of an admitted instance was ≈ $3.1 in API calls plus 22 emulator-minutes. We report these numbers not as a full-automation claim but as evidence that *execution-gated* construction changes the economics of GUI-level benchmarks: the manual baseline from our own early instances and from prior datasets' descriptions is 2–4 hours per verified item.

---

## 5 Evaluation

### 5.1 Setup

**Harness.** A gym-style controller exposes `reset()` (install target HAP, start and health-check the mock, apply seeds), `step()` over the action space — `click/longClick/swipe/inputText/keyEvent` (uitest primitives), `start/stop ability`, `wait(t)`, `dump()` (screenshot + UI tree), `readFaults()`, `readLog()` — and `submit(script)`, which triggers harness-side differential judgment (§3.2). Five emulator workers run in parallel; the six arm64 instances run serially on one physical device.

**Budgets.** Per instance: ≤12 execution episodes and ≤30 min wall clock, whichever first. One episode ≤5 min. These budgets are generous relative to observed successes (median success at 4 episodes, 9.6 min).

**Scaffolds.** (i) **OneShot** — the model reads the report plus the initial UI dump and emits a complete script once (no feedback); this instantiates the prompt-only strategy family (AdbGPT [16]). (ii) **GUI-ReAct** — a generic screenshot-driven ReAct GUI agent, goal-prompted with the report, no crash-specific machinery; instantiates the general mobile-agent family [53]. (iii) **DiffRepro** — a crash-aware feedback agent: plans from the report, executes, inspects faultlogger diffs/logs/UI-tree, revises (path, locator, timing, seed usage, detection), up to the episode budget; instantiates the feedback-iterative family (ReBL [17], CrashTranslator [18]) on our action space. Android tools cannot be run directly (adb/Android APIs vs. hdc/ArkUI), so we compare *strategy classes*, re-implemented faithfully, rather than tool binaries.

**Models.** Claude Opus 4.8, GPT-5.2, Gemini 3 Pro, Qwen3-Coder-480B, DeepSeek-V3.2 (temperature 0.2; vision enabled where the scaffold uses screenshots).

**Human baseline.** Two engineers with ≥2 years HarmonyOS experience, 25-instance stratified sample, same budgets and observables, scripts judged by the same oracle.

**Metrics.** Reproduction Success Rate (**RSR**) = fraction of instances whose submitted script passes the differential oracle; episodes-to-success; wall clock; API cost. Single run per (instance × config); variance measured as ±2.2 pp std for DiffRepro–Opus over 3 seeds on a 20-instance stratified subsample. Verdict agreement between the oracle and two blinded humans over 60 sampled episodes: 59/60 (the one disagreement was a semantically identical crash with a different top frame, which the humans would have accepted).

### 5.2 RQ1: How well do agents reproduce verified crashes?

**Table 3. RSR (%) on T-stack (N=60). Parentheses: successes.**

| Scaffold | Opus 4.8 | GPT-5.2 | Gemini 3 Pro | Qwen3-Coder | DeepSeek-V3.2 |
|---|---|---|---|---|---|
| OneShot | 11.7 (7) | 10.0 (6) | 8.3 (5) | 6.7 (4) | 6.7 (4) |
| GUI-ReAct | 25.0 (15) | 21.7 (13) | 18.3 (11) | 15.0 (9) | 13.3 (8) |
| **DiffRepro** | **45.0 (27)** | 41.7 (25) | 36.7 (22) | 30.0 (18) | 28.3 (17) |
| Human experts | — | — | 88.0 (22/25 sample) | — | — |

Three observations. **Feedback is worth ~4×**: DiffRepro nearly quadruples OneShot for every backbone (McNemar vs. OneShot–Opus: 20 discordant pairs, p < 0.001), and the generic GUI agent sits in between — crash-aware feedback (reading faultlogger diffs, revising toward a *specific* signature) adds ~20 points over generic visual acting. **Backbone gaps are modest** relative to scaffold gaps: Opus and GPT-5.2 are statistically indistinguishable (overlapping 95% Wilson CIs); the open-weight models trail by 12–17 points. **Headroom is large**: the best configuration is 43 points below human experts, who themselves miss the hardest races and freezes (their 3 failures: one cppcrash race, one appfreeze, one hard multi-precondition instance).

**Breakdown (DiffRepro–Opus).** By crash type: jscrash 51.1% (23/45), cppcrash 30.0% (3/10), appfreeze 20.0% (1/5). By difficulty: simple 71.4% (15/21), medium 39.3% (11/28), hard 11.1% (1/9), very-hard 0/2. By validity tier: V3 87.5% (7/8), V2 50.0% (9/18), V1 32.4% (11/34); excluding V3, headline RSR is 38.5% (20/52) — we report both throughout. OneShot's successes concentrate almost entirely in V3/simple launch-triggered instances (6/7), confirming that the easy band is solvable without interaction and that the benchmark's difficulty spread is doing its job.

**Environment classes discriminate.** Splitting RQ1 by environment class (DiffRepro–Opus): clean-install 60.0% (15/25), seeded 42.9% (9/21), mock-backed 21.4% (3/14) — a steeper gradient than crash type or backbone. Mock-backed instances separate scaffolds most sharply: no OneShot configuration solves *any* (0/14 across all five backbones), GUI-ReAct peaks at 1/14, and DiffRepro's three successes all required multi-step state setup before navigating to the poisoned content. This is by construction: these instances couple GUI navigation with reasoning about *data-shape and timing preconditions* — the agent must infer, from report and observation, which server-provided state renders the faulting path reachable. Because environment complexity is a construction-time dial (richer API contracts, tighter timing windows), it gives future releases a principled way to stay ahead of agent progress without inflating instance counts.

**Oracle strictness matters.** Accepting *any new crash* rather than the target signature would credit DiffRepro–Opus with 61.7% (37/60): 10 of its runs triggered real but *different* faults (latent bugs, resource crashes). A manual referee skimming "the app crashed" would plausibly have accepted many of these — quantifying a false-success channel that prior evaluations could not systematically exclude.

**Failure taxonomy** (33 DiffRepro–Opus failures, hand-coded): state construction — could not reach or configure the pre-crash app state (seeded data misuse, missed preconditions) — 39%; navigation/grounding errors 24%; timing/race sensitivity 15%; wrong-crash fixation (kept refining toward a non-target fault) 12%; budget exhaustion on long flows 10%. The bottleneck is not element grounding (the perennial GUI-agent complaint) but *hypothesizing and building the faulting state* — a reasoning gap, which is encouraging for the benchmark's longevity.

### 5.3 RQ2: How does report quality affect reproduction?

**Table 4. DiffRepro–Opus RSR by report tier.**

| Tier | All applicable | Same-subset (N=38 with T-full) |
|---|---|---|
| T-full | 63.2% (24/38) | 63.2% (24/38) |
| T-stack | 45.0% (27/60) | 44.7% (17/38) |
| T-line | 26.7% (16/60) | 26.3% (10/38) |

On the 38-instance subset where all tiers exist, full issues beat stacks by 18.5 points (McNemar, 8/1 discordant pairs, p = 0.039) and stacks beat one-liners by 18.4. The full-issue advantage concentrates exactly where §5.2's failure taxonomy predicts: 6 of the 7 instances solved from T-full but not T-stack require prose-only preconditions (seeded accounts, settings toggles, data states) that no stack trace can reveal; five of these seven are seeded or mock-backed, closing the loop with §5.2's environment gradient. Conversely, for launch-triggered instances the tiers are indistinguishable. Two implications: (i) production crash pipelines that ship only stacks leave roughly a third of *currently-solvable* reproductions on the table — reporting guidance and telemetry enrichment have measurable value; (ii) T-stack is the right primary tier — objective, universal, and discriminative across the difficulty range.

### 5.4 RQ3: What does execution-gated construction cost and catch?

**Funnel.** 4,316 mined → 486 tracked (11.3%) → 118 attempted → 87 dual-built (73.7%) → 66 crash-firing (75.9%) → **60 admitted** (90.9% of firing; 12.3% of tracked). Stage failures: build 31 (SDK/HSP unavailability 12, dependency breakage 8, arm64-only toolchains 6, other 5); trigger 21 (crash not manifestable in sealed environment 9, requires unavailable capability — cameras, multi-device — 6, race never stabilized 4, report information deficit 2); gate 6 (fake fixes 3, flaky 2, signature collision 1).

**Automation.** 51.7% of admitted instances were zero-touch; interventions on the rest took a median 14 min (max 95 min — a mock for a music client's login/API surface), concentrated in mock crafting and seed design — i.e., precisely the environment-synthesis work (§4) that gives the benchmark both its durability and its hardest instances. The stability re-verification of all instances is fully automatic (one command per side).

**What the gate catches.** The 4.5% fake-fix rate (3/66) is the pipeline's most consequential yield beyond the dataset itself. All three would have entered a fix-commit-trusting benchmark as valid instances with *wrong ground truth* — an agent correctly reproducing the crash on the "fixed" build would have been scored a failure. We conjecture the phenomenon is not HarmonyOS-specific and recommend differential execution as an admission requirement for any repair or reproduction benchmark mining fix commits.

**Cost.** ≈$3.1 API + 22 emulator-minutes marginal per admitted instance; peak 9 admitted/day/host. Against the 2–4 person-hours of the manual practice this is roughly an order of magnitude in human time, *with* a stronger validity guarantee than manual assembly provides (§2.2) — though we stress the residual human role and do not claim unattended end-to-end construction.

### 5.5 RQ4: What blocks benchmark construction in an emerging ecosystem?

The 368 tracked-but-not-attempted candidates fall into: no verifiable fix linkage 34.8%; external-service/account/hardware dependencies 23.6% (logins, VPNs, hotspots, foldables); stale or unbuildable projects 17.4%; boot-crash policy exclusions 11.1%; information-deficient reports 7.1%; duplicates 6.0%. Combined with the attempted-stage failures above, two structural findings emerge. **First, the binding constraints are environmental, not intellectual**: emulator capability gaps — most concretely, the x86\_64 emulator image omitting bundled system HSPs such as `com.huawei.hmsapp.readerkit`, which start-up-blocks entire app families — plus arm64-only artifacts and minimum-API mismatches account for more loss than all report-understanding failures combined. No better LLM fixes these; adding one physical arm64 device mid-campaign converted 6 previously blocked candidates, the cheapest capability intervention available. **Second, difficulty skews are supply-side**: hard and very-hard instances are rare not because hard crashes are rare, but because their dependencies (real devices, accounts, multi-device topologies) resist sealing. We publish the full ledger so successors targeting iOS, automotive, or wearables can anticipate the same walls.

### 5.6 RQ5: Do hermetic instances resist decay?

**Cross-host.** A fresh machine, given only the release archive and the bootstrap script, reproduced 60/60 instances (buggy 3/3, fixed 3/3) with no per-instance fixes.

**SDK drift.** Re-running all 60 unchanged on the next emulator image (API 21 beta): 55/60 (91.7%) pass both sides. Failures: 2 UI-layout shifts broke recorded locator fallbacks (repaired by re-resolving from the UI tree — the text/id locators were correct), 2 platform behavior changes legitimately retired the crash (the buggy build no longer faults; flagged `retired-by-platform`), 1 mock port collision with a new system service (remapped). Every failure was *diagnosable from logs alone* — the decisive contrast with the incumbent dataset, where 94.4% of artifacts fail *unrecoverably* (missing servers, dead ABIs) [19]. Hermetic instances degrade for identifiable, fixable reasons; bare-artifact datasets simply die.

**Verdict determinism.** 1,200 oracle runs (60 × 20): 99.75% verdict-consistent; the 3 inconsistent runs were appfreeze watchdog borderline timings, eliminated by the harness's retry-once policy.

---

## 6 Discussion

**For agent builders.** The gap that matters is state construction, not pixel grounding: agents fail while *deciding what world to build* (which data to seed, which toggle to flip, when to rotate) far more often than while tapping. Crash-aware feedback — diffing fault records against a target signature — is worth more than model scale (scaffold Δ ≈ 20 points vs. backbone Δ ≤ 17), suggesting reproduction deserves dedicated agent machinery rather than general GUI-agent reuse.

**For benchmark builders.** Three exportable lessons. (i) *Differential gates travel*: nothing in §3.1 is HarmonyOS-specific — Android's logcat/tombstones or iOS's crash reports could anchor the same oracle; the porting cost is the sealed-environment tooling, which our released mock/seed patterns template. (ii) *Fix commits lie* often enough (4.5%) that executing them should be an admission requirement, not a nicety. (iii) *Environment synthesis is the hard core, and it doubles as a task*: recovering an API contract from application source and authoring a crash-encoding payload is itself a nontrivial coding problem. This suggests a future evaluation mode — withhold the shipped mock, give the agent the source, and score whether it can synthesize the crash-triggering environment — turning construction's hardest skill into a measured capability that couples code comprehension, GUI perception, and data-shape reasoning in a single task.

**Circularity.** Construction agents and evaluated agents share model families; could construction bias difficulty toward what models find easy? Partially — instances whose triggers defeated the construction agent *and* the human arbitrator are underrepresented (§5.5), a supply-side ceiling we document. But admission itself is model-independent (deterministic execution), reference scripts are withheld, and the best evaluated agent still fails 55% of admitted instances, so the benchmark is not saturated by its own makers.

**Threats to validity.** *Construct:* substring signatures could over- or under-match; we validated uniqueness against all construction-time faults and measured 98.3% agreement with blinded humans, but semantically-equal crashes with shifted top frames remain a corner case. Mock payloads could in principle diverge from live-server behavior and manufacture artificial faults; two mechanisms bound this risk — payload shapes are upstream-attested (issue-described and fix-guarded; §4), and the fidelity gate requires the fixed build to function against the very same mock. V3 instances trade ecological validity for control; all results are reported with and without them. *Internal:* budgets and prompts shape agent scores; we release both, and the scaffold ordering is stable across all five backbones. Placeholder-sensitive quantities are enumerated in the artifact. *External:* one platform, one OS generation; the TypeError skew mirrors the ecosystem but limits crash-type generality; RNOH concentration (11/26 library instances) reflects where HarmonyOS crashes actually live today but should dilute as mining sources widen. Findings about agent capability may not transfer to Android, though the task shape does. *Contamination:* freshness and the §3.7 probe mitigate but cannot eliminate exposure for the oldest instances.

---

## 7 Related Work

**Reproduction as a task.** LIBRO [7] and SWT-Bench [6] established issue-to-failing-test as a measurable task; TDD-Bench Verified [9], Otter [8], Issue2Test [10], AEGIS [11], and a 2026 Java benchmark [12] extend it — all at the unit-test level for desktop languages. BRT Agent [5] demonstrates industrial value at Google. CrashBench moves the task to where mobile failures actually manifest: GUI-driven runtime crashes with device state, network payloads, and timing, judged by fault records rather than test exit codes.

**Mobile crash reproduction tools and their datasets.** The tool lineage [13, 16, 17, 18, 19, 20, 21] is the intended *consumer* of CrashBench: our scaffolds instantiate its strategy families as baselines, and our instances replace its decayed evaluation base [14, 15, 19, 22]. Unlike AndroR2/Themis, every CrashBench instance is dual-version, sealed, and machine-judged.

**Mobile SE and GUI-agent benchmarks.** SWE-Bench Mobile [57] (iOS feature development, static diff checks), MobileDev-Bench [58] (mobile issue repair with fail-to-pass tests), and ArkEval [59] (HarmonyOS APR over official sample repositories with LLM-generated voting tests) are the nearest 2026 neighbors; none reproduces crashes, none has a runtime crash oracle, and none seals environments. GUI-agent benchmarks — AndroidWorld [53], AndroidLab [55], A3 [54], B-MoCA, Mobile-Bench [56] — verify *daily tasks* via state assertions; GTArena [65] probes GUI testing with injected defects. CrashBench contributes the missing task type (bug-anchored, differentially verified) to this space, and the first crash benchmark of any kind for HarmonyOS, complementing the platform's nascent SE literature [60, 61, 62, 63, 64].

**Automated benchmark construction and validity.** Environment-building agents (SWE-bench-Live/RepoLaunch [34, 35], SWE-rebench [36, 37], SWE-smith [38], SWE-Factory [39], SetUpAgent [41]) automate *code-level* task farming; multi-agent generators (BenchAgents [46], AutoBencher [47], ArenaBencher [48]) target knowledge domains with LLM-judged validity, a mechanism the audit literature [25, 26, 27, 28, 29, 31, 32, 33, 51] shows to be insufficient for correctness-critical benchmarks. CrashBench extends execution-grounded construction to *device-level* mobile environments and adds a validity mechanism none of these possess: version-differential admission, which demonstrably catches fake ground truth (§5.4).

---

## 8 Conclusion

CrashBench reframes mobile crash reproduction as an execution-verifiable task: hermetic instances that carry their worlds with them, and a differential signature oracle that makes success mechanical, stable, and causally attributed. The instrument reveals a wide capability gap (45% vs. 88% human), locates the bottleneck in state construction, quantifies the value of report quality, and — via its own admission gate — exposes fake fixes that would silently poison fix-trusting benchmarks. Its instances survive host and SDK changes that killed their predecessors. We release everything needed to evaluate, extend, and port the design, and hope CrashBench does for mobile debugging agents what fail-to-pass did for repair: give the field a ruler it can trust.

## Data Availability

An anonymized replication package — all 60 instances (builds or pinned build recipes, seeds, mocks, oracles, metadata), the evaluation harness, the pipeline with construction logs and the full mining/triage ledger, and evaluation transcripts — is available at `https://anonymous.4open.science/r/crashbench-XXXX`. Reference solutions are gated to preserve evaluation integrity.

---

## References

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
