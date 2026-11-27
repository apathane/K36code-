# T3 redo — handoff (2026-11-28)
Plan: ~/.claude/plans/claude-set-compaction-to-streamed-wind-of-b0053f1a-bb2c-4bcf-b7dc-deca88c58f31.md

## Done
- autoCompactWindow 500000 (opus-5-5) in ~/.claude/settings.json
- caveman 4.2.0 (default ultracave; megacave = classical Chinese, skipped) + ponytail 5.3.3 (default ultra), via ~/.config/{caveman,ponytail}/config.json + CAVEMAN_/PONYTAIL_DEFAULT_MODE env
- budget-sense plugin: ~/.claude/local-plugins/budget-sense (statusline + hooks); config ~/.claude/state/budget-sense.json (weekly_stop, enforce_sessions)
- Toolchains (per-user): mise ~/.local/bin, node 26.13.1, pnpm 12.14.0, rustc 1.100.1 (~/.cargo); PATH in ~/.zshrc, fish, ~/.config/environment.d/60-mise.conf

## Stopped because
Weekly usage was already 40% at setup time (5h 72%).

## GitHub
Fork: apathane/K36code- (existing; user OK with apathane), branch blue-hour-motion holds redo/ (handoff, plan, review, budget-sense). main untouched (behind upstream since 2026-08).

## Blockers
- (resolved) gh logged in as apathane
- Motion fork clone (t3code-src) was lost with the old scratchpad; rebuild from checkpoint spec

## Next (Step 4 of plan)
1. gh repo fork pingdotgg/t3code (snouwe) → ~/t3-work/t3code, branch blue-hour-motion
2. fork-ci.yml (ubuntu-latest copy of ci.yml lint/build/test/test_web); disable mobile/release/relay workflows
3. Fix regressions introduced by recent upstream PRs (user request) + review items M1, M5, M6, M4, W6, M2
4. Rebuild motion layer; profile; Rust hot paths via napi-rs in CI; Tauri shell doc + minimal shell
5. Umbrel (i3, 2 cores): artifact/handoff backups only, /Home/t3-work/
