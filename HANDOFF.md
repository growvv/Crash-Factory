# Handoff: Android Crash Factory — move to 5090

This repo is being handed off from local Windows dev to the `5090` server for
all further development, builds, and pipeline runs. This doc captures what's
done, what's pending, and exactly how to pick it up on the new machine.

## What this repo is

- `android-crash-factory/` — the active project. A six-phase multi-agent
  pipeline (Miner → Generator → Builder → Repro → Curator → Checker) that
  mines Android crash/fix commit pairs from GitHub and turns them into
  verified, reproducible crash benchmark tasks. Ported from `CVE-Factory-main/`
  (the CVE reproduction system this is modeled on — kept in-repo as reference,
  untouched).
- `dataset/` — HarmonyOS crash benchmark data from earlier related work
  (`harmony_crash_work_batch*`), including binary `.hap` APK-equivalents.
  Tracked via **Git LFS** (`*.hap`, `*.pdf`, `*.svg`, `*.bin`).
- `materials/`, `paper/` — paper drafts and research notes, not code.

## Environment: what's already set up on 5090

**5090** (SSH alias `5090` → `10.134.48.74`, user `farong`):
- Docker 29.1.3, 4× RTX 5090 (32GB each), `/dev/kvm` present.
- **Docker data-root was migrated** from `/var/lib/docker` (root disk, was at
  98% / 12GB free) to `/sata16T/farong/docker-data` (13TB free) on 2026-07-07.
  This is done and verified — `docker info` confirms the new root, and the
  3 pre-existing containers (`GUI_Owl_8B`, `Qwen3_5_35B`, `paperx-postgres`,
  all vLLM/postgres serving other work on this shared box) were restarted
  and are healthy. **Do not repeat this migration.**
- No system Gradle/Android SDK/adb — by design, these live inside the
  `android-crash-factory/dev-env/Dockerfile` image (not yet built — see
  Pending below).
- `codex` CLI is installed (`~/.local/bin/codex`, npm global under nvm) but
  is **not on PATH** in non-interactive/login shells yet, and this project
  path isn't in `~/.codex/config.toml`'s trusted-projects list. Needs a PATH
  export in `.bashrc`/`.zshrc` (whichever this account's non-interactive
  shell sources) and a `[projects."<path-to-this-repo-on-5090>"]
  trust_level = "trusted"` entry.

**API access**: use the `mimo` Claude Code profile (already present at
`~/.claude/profiles/mimo/settings.json` locally, and should be copied or
recreated on 5090) — it points `ANTHROPIC_BASE_URL` at a custom endpoint
(`token-plan-cn.xiaomimimo.com`) with model `mimo-v2.5-pro`, so there's no
need for a real Anthropic API key. `orchestrator/agent_runner.py`'s
`ClaudeAgentOptions` currently defaults to `claude-sonnet-4-5-20250929` model
strings from `config.yaml` — these need to be swapped to `mimo-v2.5-pro` (or
whatever this endpoint actually serves) once verified in `settings.json`.
**Do not commit the token** — it should live in the profile's `settings.json`
or an env var on the target machine, never in `config.yaml` or a script.

## Pending tasks (tracked, pick up where left off)

1. Fix `codex` CLI PATH + add this project to codex's trusted-projects list
   on 5090.
2. ~~Sync project to 5090 over SSH~~ — superseded by this GitHub handoff;
   just `git clone` on 5090 instead.
3. Wire the `mimo` profile's base URL/model into `agent_runner.py` /
   `config.yaml`'s `models:` section (currently placeholder Anthropic model
   IDs).
4. Write `orchestrator/run.py` — a CLI entrypoint mirroring CVE-Factory's
   `orchestrator/run.py`, needed to actually kick off an end-to-end run.
   Not yet ported since it wasn't in scope for initial scaffolding.
5. Build the `dev-env/Dockerfile` image on 5090 (Android SDK cmdline-tools +
   platform-tools + emulator + Gradle 8.7 + JDK 17 + gh CLI). Untested —
   written against CVE-Factory's Dockerfile conventions but never built,
   since Docker wasn't available in the original dev shell.
6. Stand up a self-hosted emulator pool as the `DeviceFarmClient` backend
   (decided: **self-hosted emulator pool**, not Firebase Test Lab / AWS
   Device Farm, as the starting approach — see `device_farm_client.py`'s
   `MockDeviceFarmBackend` for the interface shape to fill in with real
   emulator-pool job dispatch). Runs on 5090's 4 GPUs behind `/dev/kvm`
   acceleration.
7. Delegate well-scoped coding subtasks to `codex exec` from the main
   session, review results before merging.

## What's already built and verified (syntax-checked, not integration-tested)

- `orchestrator/`: full pipeline — `async_orchestrator.py`,
  `agent_runner.py` (Claude Agent SDK session management, ported near-verbatim
  from CVE-Factory), `crash_signature_matcher.py` (exception/ANR matching;
  native crash matching stubbed per plan), `local_emulator_client.py` (fast
  AVD iteration), `device_farm_client.py` (pluggable backend, mock working),
  `script_executor.py` (Gradle build + two-tier verification wiring),
  `tool_controller.py`, `file_access_controller.py`, `file_state_manager.py`,
  `feedback_processor.py`, `models.py`.
- `agents/`: all 6 prompts (`miner.md`, `generator.md`, `builder.md`,
  `repro.md`, `curator.md`, `checker.md`).
- `scripts/`: `check_local_smoke.py`, `check_differential.py`,
  `difficulty_scorer.py`, `check_task_ready.py`.
- `mining/wide_issue_search.py`: ported from HarmonyOS batch_2 mining script,
  retargeted to Android crash/ANR/fix search terms.
- `dev-env/`: `Dockerfile` + `docker-compose.yaml` (untested build).

**No end-to-end smoke test has been run yet.** That requires: the Docker
image built, `ANTHROPIC_*` env resolved (mimo profile), one real Android
crash+fix commit pair, and `orchestrator/run.py` (task #4, not yet written).

## Quick start on 5090

```bash
git clone <this-repo-url> android-crash-factory-repo
cd android-crash-factory-repo
git lfs pull   # fetch the .hap/.pdf/.svg/.bin files tracked via LFS
cd android-crash-factory
# then: build dev-env image, wire mimo profile, write run.py — see Pending above
```
