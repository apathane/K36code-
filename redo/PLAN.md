# Plan: token-aware unattended T3 Code redo

## Context
The user wants me to keep working on the T3 Code fork unattended, spend tokens carefully, and stop on my own once weekly usage reaches 40–50%. Before that work can start, four things are needed:
- a larger compaction window;
- the caveman and ponytail token-saving plugins, enabled at max (`ultra`) and started automatically;
- a small plugin that keeps me aware of my session and weekly limits;
- a CI-based build setup, because this laptop is a weak machine for compiling.

GitHub publishing goes under the account **snouwe**. The work follows two documents: `~/Documents/t3 redo.md` (a code review of T3 with defects M1–M7 and W1–W10) and the checkpoint the user pasted.

**What I found (read-only):**
- **Claude Code:** 2.1.332. `~/.claude/settings.json` already sets `modelSettings.claude-opus-5-5.autoCompactWindow: 400000`.
- **Status line data:** the status line receives `rate_limits.five_hour` and `rate_limits.seven_day`, each with `used_percentage` and `resets_at`, plus `context_window.used_percentage`. That gives the plugin a reliable source.
- **Plugins:** caveman is `JuliusBrussee/caveman` and ponytail is `DietrichGebert/ponytail`. Each has its own marketplace and lite/full/ultra levels; "max" means `ultra`.
- **GitHub CLI:** `gh auth status` in my shell still says *not logged in*, and there is no `~/.config/gh`. Your login may have happened in another shell or keyring, so step 0 re-checks.
- **Motion fork lost:** the clone `t3code-src` with the motion changes no longer exists, because the old session's scratchpad was cleared. A clean review clone sits at `/tmp/opencode/t3code` (b70db32d, unmodified). The motion layer has to be rewritten from the checkpoint's spec, which is detailed enough to do that.
- **Missing tools:** Node 26.13.1, pnpm 12.14.0, rustup and mise. Bun is present.
- **T3's CI** (`.github/workflows/ci.yml`) runs on paid `blacksmith-*` runners that a fork cannot use. Its jobs are changes, lint (`vp check`, knip, i18n), build (`vp run build:desktop`), test and test_web.
- **Umbrel** is an i3-1115G4 with 2 cores and 12 GB of RAM, with no VMs. That is weaker than this laptop's 12 cores, so it is not a build box. I'll use it for off-machine backups of build artifacts and checkpoints only.

## Step 0: preflight
- Run `gh auth status`. If it is not logged in as snouwe, ask you to run `! gh auth login` (this is the only blocking prompt). After that I work unattended.

## Step 1: compaction
- In `~/.claude/settings.json`, set `modelSettings.claude-opus-5-5.autoCompactWindow` to `500000`.
- 500K is about half of the 1M window. That is the common choice: it leaves room for big tool results and keeps the cost of each turn down.

## Step 2: caveman + ponytail at ultra, auto-started
- Install:
  - `claude plugin marketplace add JuliusBrussee/caveman`, then `claude plugin install caveman@caveman`.
  - The same for ponytail, using `DietrichGebert/ponytail`.
- Read each README to find its default-level setting (env var, config file or settings key). Set both to `ultra` so every session starts at ultra; both already activate at session start.
- If a plugin has no persistent level setting, add a `SessionStart` hook in settings.json that injects `/caveman ultra` and `/ponytail ultra` as context.
- **Verify:** `claude plugin list` shows both plugins, and a fresh `claude -p "hi"` session reports ultra for both.

## Step 3: plugin `budget-sense` (local marketplace at `~/.claude/local-plugins/budget-sense`)
- **`statusline.sh`:** reads the status line JSON from stdin and saves it to `~/.claude/state/budget.json` with a timestamp. It prints a one-line status: `5h 23% · 7d 31% · ctx 18%`, followed by caveman's and ponytail's badges if they provide them. It is wired in through the `statusLine` setting in settings.json, because a plugin can't set the status line itself.
- **Hooks** (in `hooks/hooks.json`, implemented as Python scripts):
  - **`UserPromptSubmit` and `SessionStart`:** inject a short line, e.g. `budget: 7d 31% (stop at 40), 5h 23%, ctx 18%`.
  - **`PostToolUse` (throttled):** injects the same line only when a value has crossed a 5-point step since the last injection, so it costs very few tokens.
  - **Weekly at 40% or more, `PreToolUse`:** blocks every tool except writes to `~/t3-work/HANDOFF.md`, git commit/push, and Umbrel uploads. The block reason says "weekly budget reached, write the handoff, push, then stop."
  - **Weekly at 45% or more, `Stop`:** always allows the stop.
  - **5-hour window at 90% or more:** inject "pause; schedule a wakeup after `resets_at`".
- **Thresholds:** stored in `~/.claude/state/budget-sense.json` (`weekly_stop: 40`), so they are easy to change.
- **Safety rule:** if `budget.json` is older than 10 minutes, the hooks say "budget unknown, run `/usage`" and never block.
- **Verify:** feed fake JSON into `statusline.sh` and into each hook, check the output and the block/allow decisions, then watch the real status line.

## Step 4: T3 redo (unattended, inside the budget)
Work dir: `~/t3-work/t3code`, which is durable and not in the scratchpad.

**1. Fork and branch:**
- `gh repo fork pingdotgg/t3code --clone` as snouwe, then work on branch `blue-hour-motion`.

**2. Toolchains** (per-user, no sudo; agreed in the checkpoint):
- mise goes in `~/.local/bin`; through it, Node 26.13.1 and pnpm 12.14.0.
- rustup with the minimal profile goes in `~/.cargo`.
- Verify each one by checking its version.

**3. CI in the fork** (`.github/workflows/fork-ci.yml`):
- A copy of the lint, build, test and test_web jobs from ci.yml, with `runs-on: ubuntu-latest`. Free runners on a public repo cover this.
- Mobile, release, relay and vouch workflows are disabled in the fork.
- Heavy builds (desktop bundle, and later Tauri and Rust) run there. Locally I only run `vp run check:changed` and targeted tests.
- Watch with `gh run watch` and `gh run view --log-failed`.
- Upload artifacts and `HANDOFF.md` to Umbrel `/Home/t3-work/` using its file upload URL.

**4. Rebuild the motion layer** from the checkpoint spec:
- `apps/web/src/motion/{spring.ts,rowArrival.ts,threadHandoff.ts}`.
- `installMotionTokens()` called in `main.tsx`.
- Changes to `Sidebar.tsx`, `SidebarThreadRow.tsx`, `Sidebar.motion.ts`, `MessagesTimeline.tsx` and the `index.css` rules.
- Rules from AGENTS.md: short comments, React Compiler clean, no animations that repaint continuously.
- Commit it as one change.

**5. Fixes from the redo review** (cheap and high value, one commit each):
- **M1:** a branded skeleton instead of the blank first-run screen. This also fits the "nothing from nowhere" rule.
- **M5:** make the terminal drawer separator keyboard-accessible.
- **M6:** stop the command palette from running the top result on Enter for free-text queries.
- **M4:** respect reduced motion on the splash screen.
- **W6:** close the IPv6 hole in the private-network gate.
- **M2:** move the `environmentById` map in ChatView into `useMemo`, plus similar hot spots found by profiling.

**6. Speed:**
- Profile web bundle size (`vite build --mode analyze`) and server startup.
- Port only the measurably hot pure functions to Rust, via napi-rs built in CI.

**7. Tauri shell:**
- Design document first (`docs/tauri-shell.md`): a Tauri 2 window, with the Node server as a sidecar.
- Then a minimal shell that boots the existing web build, built in CI.
- This is the most likely item to be cut off by the budget, and the handoff will say where it stopped.

## Unattended working rules
- Keep going without questions.
- After every commit, push and update `~/t3-work/HANDOFF.md` with what was done, what's next, and the CI state.
- When budget-sense reaches the stop threshold: final handoff, push, upload to Umbrel, short summary, stop.
- Keep my own output short; send big logs to files and read them with grep or tail.
- No sudo. Anything that truly needs root gets queued for you in HANDOFF.md.

## Verification
- `claude plugin list` shows caveman, ponytail and budget-sense.
- A new session shows ultra for both plugins and the budget line.
- Running the hooks with fake budget JSON produces the expected block and allow decisions.
- `gh run list -R snouwe/t3code` passes for the fork CI.
- `vp run check:changed` passes locally.
- One real-app pass (web dev server plus a screenshot) after the motion work and M1.
