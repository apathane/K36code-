# t3 redo

**A blunt, code-level review of [pingdotgg/t3code](https://github.com/pingdotgg/t3code)**

Reviewed 2026-11-28 against `main` (stable v0.1.13, 0.1.14 nightlies shipping several times a day). Method: shallow clone of the full source tree (~2.25 million lines of TypeScript across `apps/` and `packages/`), direct reading of source — not just docs — plus live issue-tracker data from the GitHub API and a look at the shipped UI. Every claim below is tied to a file and line where possible.

---

## TL;DR — the honest verdict

T3 Code is an **impressively engineered product with an aggressively unfriendly surface area**. The backend concurrency design, security model, and test discipline are genuinely top-tier. The UI has real accessibility and localization work that almost no Electron app bothers with. The mobile app has an offline outbox that is a masterclass in distributed-state handling.

And yet: it is a 10-month-old codebase with **17,812-line source files**, **3,874 open issues**, a first-run screen that shows **nothing for four seconds**, telemetry that was default-on and undocumented for months, a contributor policy that literally says *"Don't"*, and a phone app whose headline feature — approving agent actions from your pocket — **does not work at all for self-hosted / OSS builds** without the vendor cloud.

It is not a toy. It is also not a project you should casually contribute to, and it is not quite the "open control plane for everyone" the README implies.

**Overall: 7/10** — technically excellent, product-complete, trust-damaged, and structurally intimidating.

### Scorecard

| Area | Score | One-line verdict |
| --- | --- | --- |
| Desktop / web UI & UX | **7/10** | Beautiful and accessible, but bloated and one blank-screen defect away from infuriating. |
| Mobile app | **7/10** | Code is excellent; the product promise is only half-delivered outside the vendor cloud. |
| Backend / core functionality | **7.5/10** | Top-tier concurrency and security, dragged down by monoliths and platform gaps. |
| Code maintainability | **5/10** | Brilliant code trapped in files no normal human can safely edit. |
| Trust / governance / culture | **4/10** | Telemetry history and "we don't want your PRs" posture are real liabilities. |
| **Overall** | **7/10** | Use it. Think hard before depending on it or contributing to it. |

---

## 1. What the thing actually is

The [architecture doc](/tmp/opencode/t3code/docs/internals/01_architecture.md:1) describes the right boundary: the **server owns** agents, terminals, Git, checkpoints, and durable state; clients (web, desktop, mobile) talk to it over authenticated RPC; no remote client substitutes its own filesystem or credentials. The desktop app bundles a server but its renderer obeys the same boundary.

Concretely:

- **Electron desktop** (`apps/desktop`, Electron 44.10.1), renderer is the shared React web app.
- **React web app** (`apps/web/src`, 2,227 TS files / ~524k lines) — routing via TanStack Router, Tailwind 4, Radix-style primitives, Tiptap-based composer.
- **React Native / Expo mobile** (`apps/mobile`, 1,529 files / ~245k lines) with 10 native modules and iOS/Android home-screen widgets.
- **TypeScript server** (`apps/server`, 1,614 files / ~810k lines) using Effect, SQLite (WAL), DPoP auth, and an event-sourced orchestrator.
- **34 packages** (`packages/`) including 11 provider integrations, 12 source-control integrations, shared contracts, and generated protocol schemas.
- Native helpers in Rust/C/Swift/Kotlin (`native/`), 85 scripts, and a ~1 MB `pnpm-lock.yaml`.

Repo stats as of review: **82.1k stars, 14.5k forks, ~14.5k commits, 3,874 open issues** (249 labeled `bug`, 150 `needs-triage`), created 2026-02-08. Top contributor has **5,973 commits**; the founder has 1,194 — a serious bus factor.

---

## 2. What it gets genuinely right

These are not compliments; they are engineering facts that earn their place.

- **Transactional event log + projection + receipt + outbox with publish-after-commit.** [EventSink.ts:330](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:330) takes a `Semaphore(1)` inside an `uninterruptibleMask` so subscribers never see sequence N+1 before N; [commitCommand](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:788) persists events, projections, receipts, and effects in one SQL transaction and records outcomes before publication.
- **Real optimistic concurrency**, not just locks: `writeIfRunCurrent`, `writeIfProviderThreadOwner`, `writeIfProviderThreadUnchanged`, `writeIfTurnItemUnchanged`, `writeIfSubagentUnchanged` re-check expected state inside the write transaction ([EventSink.ts:137](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:137), [:545](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:545)).
- **Compressed, wide-spanning test suite.** ~466k lines of server tests (58% of server TS) and 206k lines of package tests, with provider replay fixtures for Claude, Codex, Cursor, Fx, Grok, Kiro, Muse, OpenCode, Pi, and ACP.
- **Security that is clearly designed, not sprinkled.** Exhaustive RPC-scope map that makes adding an unscoped RPC a compile error ([RpcAuthorization.ts:33](/tmp/opencode/t3code/apps/server/src/auth/RpcAuthorization.ts:33)); DPoP with strict `typ`/`alg`, P-256 verification and one-time `jti` ([dpop.ts:38](/tmp/opencode/t3code/packages/shared/src/dpop.ts:38)); 0700/0600 secret store with fsync and atomic publish ([ServerSecretStore.ts:174](/tmp/opencode/t3code/apps/server/src/auth/ServerSecretStore.ts:174)); HMAC webhook verification over raw bytes with constant-time compare ([webhookVerification.ts:12](/tmp/opencode/t3code/apps/server/src/scheduledTasks/webhookVerification.ts:12)); sandbox CSP and signature sniffing for guest shares.
- **A candid threat model.** [SECURITY.md:9](/tmp/opencode/t3code/SECURITY.md:9) plainly states an environment is "not a sandbox" and a full-scope session equals a shell as the server's OS user. Refreshing honesty.
- **Best-in-class web focus management.** VS Code-style F6 area cycling, focus restoration after panel remount, recovery from hidden/inert elements, mouse-vs-keyboard focus-ring disambiguation ([workspaceFocus.ts:99](/tmp/opencode/t3code/apps/web/src/lib/workspaceFocus.ts:99)).
- **Real localization.** 10 locales, 10,325 keys each in the web app; non-English catalogs are 0.2–2.4% identical to English (i.e. actually translated), lazy-loaded with English fallback and retry ([i18n/runtime.ts:33](/tmp/opencode/t3code/apps/web/src/i18n/runtime.ts:33)); mobile ships 5,119 keys per locale and even localizes the desktop native menu.
- **Error states are designed, not accidental.** Root error view shows version, path, timestamp, stack, copy and chunk-aware retry ([__root.tsx:253](/tmp/opencode/t3code/apps/web/src/routes/__root.tsx:253)); first-run failure has an explicit retry screen ([FirstRunGate.tsx:184](/tmp/opencode/t3code/apps/web/src/components/onboarding/FirstRunGate.tsx:184)); toasts are mounted above route branches so they survive navigation.
- **The mobile offline outbox is exceptional.** One fiber per thread, CAS revisions, durable confirmation before send, retry ladders reset on reconnect, restore-to-draft with rollback ([threadOutboxDelivery.ts:783](/tmp/opencode/t3code/apps/mobile/src/state/threadOutboxDelivery.ts:783), [:1419](/tmp/opencode/t3code/apps/mobile/src/state/threadOutboxDelivery.ts:1419)).
- **Restore safety that refuses to destroy user work.** [CheckpointRestoreSafety.ts:23](/tmp/opencode/t3code/apps/server/src/orchestration-v2/CheckpointRestoreSafety.ts:23) blocks file restore when another live thread, side chat, native subagent, provider session, or task folder overlaps the checkout.

---

## 3. Desktop & web: user experience and UI

### The visual impression

The shipped [hero screenshot](/tmp/opencode/t3code/.github/readme/hero.webp) shows a dense, dark, Linear-esque developer tool: thread sidebar with project badges and status glyphs, a wide conversation canvas with result tables and diff chips, a right-hand project panel, and a phone showing an approval card with **"Allow once / Allow session / Decline"**.

It looks polished and it is clearly designed — but it is also **small-text, low-contrast, icon-heavy, and assumes you already know what every glyph means**. There is no visible light-mode story in the hero. This is a tool for people who live in it, not a gentle introduction for a newcomer. The design language says "power user" louder than the README says "any computer or phone".

### Major

**M1 — First-run gate shows a completely blank screen for up to 4 seconds.**
[FirstRunGate.tsx:178](/tmp/opencode/t3code/apps/web/src/components/onboarding/FirstRunGate.tsx:178): `if (decision !== "app") return stalled ? <FirstRunRecovery reason="connection" /> : null;` and `stalled` only flips after `FIRST_RUN_DECISION_TIMEOUT_MS = 4_000` ([firstRun.logic.ts:62](/tmp/opencode/t3code/apps/web/src/onboarding/firstRun.logic.ts:62)). On a cold start with a slow or unreachable server the user stares at an empty window for four full seconds; even the wizard path renders one blank frame before redirecting to `/welcome`.
**Impact:** Looks like a crashed app. This is the single worst user-facing defect in the whole review. Fix: render a branded skeleton while `pending`.

**M2 — Four 3,000–4,000-line React components with effectively zero memoization.**
[ChatView.tsx:477](/tmp/opencode/t3code/apps/web/src/components/ChatView.tsx:477) is one component spanning **4,348 lines** with ~100 hooks and no `useMemo`/`useCallback`/`memo`; its `environmentById` Map is rebuilt every render ([:532](/tmp/opencode/t3code/apps/web/src/components/ChatView.tsx:532)). [Sidebar.tsx:947](/tmp/opencode/t3code/apps/web/src/components/Sidebar.tsx:947) is **3,870 lines** with 92 hook calls; typing in thread search re-runs the whole body. [ChatComposer.tsx](/tmp/opencode/t3code/apps/web/src/components/chat/ChatComposer.tsx) is 4,230 lines; [CommandPalette.tsx](/tmp/opencode/t3code/apps/web/src/components/CommandPalette.tsx) is 3,229; [SettingsPanels.tsx](/tmp/opencode/t3code/apps/web/src/components/settings/SettingsPanels.tsx) is 2,620.
**Impact:** Keystrokes in search/composer and settings toggles re-execute enormous hook graphs. Downstream rows are memoized, which limits the damage, but on mid-range hardware this is a re-render storm waiting to happen — and no single human can safely reason about a 100-hook component.

**M3 — Settings surface is over-engineered for the user.**
27 separate `/settings/*` route files, a device-vs-server scope system with notices and route validation ([_chat.settings.tsx:44](/tmp/opencode/t3code/apps/web/src/routes/_chat.settings.tsx:44)), a 1,361-line live CSS theme editor, theme import/VS Code import, typography "advanced" mode, contrast, glass opacity, panel animation duration, and sidebar backdrop art variants.
**Impact:** A settings search box exists for a reason. Casual users will be overwhelmed; power users get real control. Defensible, but most of this benefits the 5% who like tuning UI and it inflates bundle and test surface enormously.

### Moderate

**M4 — Desktop startup splash is untranslated and ignores reduced-motion.** [DesktopWindow.ts:280](/tmp/opencode/t3code/apps/desktop/src/window/DesktopWindow.ts:280) hardcodes `"Upgrading database (…)"` and `"Connecting to WSL…"` into a `data:` URL with an infinite CSS spinner and no `prefers-reduced-motion` guard — while the app menu *is* localized. Non-English users get English text on every launch; motion-sensitive users get an unavoidable spinner before i18n boots.

**M5 — Terminal drawer resize is mouse-only.** [ThreadTerminalDrawer.tsx:1884](/tmp/opencode/t3code/apps/web/src/components/ThreadTerminalDrawer.tsx:1884) is a bare `<div>` with pointer handlers, no `role="separator"`, `tabIndex`, `aria-valuenow`, or `onKeyDown`. [RightPanelResizeHandle.tsx:14](/tmp/opencode/t3code/apps/web/src/components/preview/RightPanelResizeHandle.tsx:14) does all of those correctly. No keyboard command exists for terminal sizing and no height is persisted. Keyboard and screen-reader users simply cannot resize the terminal.

**M6 — Command palette auto-executes the top result on Enter, always.** [CommandPalette.tsx:2607](/tmp/opencode/t3code/apps/web/src/components/CommandPalette.tsx:2607) computes `autoHighlightsFirstRow` for all normal queries and [:3113](/tmp/opencode/t3code/apps/web/src/components/CommandPalette.tsx:3113) passes `autoHighlight="always"`. In a palette containing destructive thread actions (archive/delete), a stray Enter can act without explicit selection.

**M7 — Welcome page navigation blocker can trap users during a slow finish.** [WelcomePage.tsx:168](/tmp/opencode/t3code/apps/web/src/components/onboarding/WelcomePage.tsx:168) returns `true` from `useBlocker` whenever `holdPageRef.current` is set, showing only an informational toast — no cancel control — and `enableBeforeUnload: false` silently cancels desktop quit. If an import hangs, the user cannot navigate away and Cmd+Q appears broken.

### Minor but real

- **`aria-description` used in 14 places** despite poor assistive-technology support — including approval warnings on buttons ([ComposerPendingApprovalActions.tsx:68](/tmp/opencode/t3code/apps/web/src/components/chat/ComposerPendingApprovalActions.tsx:68)) and merge-blocked reasons ([PullRequestDetailActions.tsx:284](/tmp/opencode/t3code/apps/web/src/components/pullRequest/PullRequestDetailActions.tsx:284)). Screen-reader users effectively do not hear those warnings. Use `aria-describedby` or visible text.
- **Empty-state title and description are both `<div>`** ([empty.tsx:90](/tmp/opencode/t3code/apps/web/src/components/ui/empty.tsx:90)), losing heading and paragraph semantics in the primary empty states.
- **"Always allow this session" is buried in an ellipsis menu** next to a prominent "Approve", with Approve as `default` and Decline as `outline` ([ComposerPendingApprovalActions.tsx:27](/tmp/opencode/t3code/apps/web/src/components/chat/ComposerPendingApprovalActions.tsx:27)). A mild dark pattern nudging one-click approval.
- **GitHub star nag** after 5 prompts on 30s idle with confetti ([GitHubStarPrompt.tsx:145](/tmp/opencode/t3code/apps/web/src/components/GitHubStarPrompt.tsx:145)); it asks once per session until permanently dismissed, and its idle listeners are never removed if focus never returns.
- **Render-phase state updates as a pattern** in [FirstRunGate.tsx:136](/tmp/opencode/t3code/apps/web/src/components/onboarding/FirstRunGate.tsx:136) (oxlint-suppressed) and [useDelayedStatus.ts:15](/tmp/opencode/t3code/apps/web/src/hooks/useDelayedStatus.ts:15).
- **Snapshot setup can force-redirect at startup** to `/settings/snap-shot` ([__root.tsx:100](/tmp/opencode/t3code/apps/web/src/routes/__root.tsx:100)); guarded, but still an unexplained startup interruption.

### UI verdict — 7/10

Stronger than most Electron apps: real focus management, real i18n, real error/loading states, a design system with WCAG-aware scrollbar contrast and reduced-motion blocks ([index.css:148](/tmp/opencode/t3code/apps/web/src/index.css:148), [:2536](/tmp/opencode/t3code/apps/web/src/index.css:2536)). But it is a cautionary tale of complexity. Fix the blank first run, add keyboard resizing to the terminal, replace `aria-description`, and it becomes an 8.

---

## 4. Backend & core functionality

### Major weaknesses

**W1 — Monolithic files at a scale that defeats review and safe change.**
[Orchestrator.ts](/tmp/opencode/t3code/apps/server/src/orchestration-v2/Orchestrator.ts) is **17,812 lines**; [ClaudeAdapterV2.ts](/tmp/opencode/t3code/apps/server/src/orchestration-v2/Adapters/ClaudeAdapterV2.ts) **16,203**; [ProjectionStore.ts](/tmp/opencode/t3code/apps/server/src/orchestration-v2/ProjectionStore.ts) **10,120**; [CodexAdapterV2.ts](/tmp/opencode/t3code/apps/server/src/orchestration-v2/Adapters/CodexAdapterV2.ts) **9,824**; [GitVcsDriverCore.ts](/tmp/opencode/t3code/apps/server/src/vcs/GitVcsDriverCore.ts) **7,916**; [ws.ts](/tmp/opencode/t3code/apps/server/src/ws.ts) **3,999**. A single `switch` in the orchestrator spans ~500 lines ([Orchestrator.ts:16117](/tmp/opencode/t3code/apps/server/src/orchestration-v2/Orchestrator.ts:16117)).
**Impact:** Any change to turn lifecycle requires navigating a 17k-line file with deep implicit invariants. Code review becomes theatre; onboarding takes months; conflicts are constant. This is a structural blocker, not a style nit.

**W2 — The Effect complexity tax is paid in full.**
[EventSink.ts:330](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:330) (`uninterruptibleMask` + semaphore lane + `Effect.ensuring`), [:1068](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:1068) (`Context.Reference` + `barrier` + conditional transaction nesting), [:1089](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:1089) (savepoint rollback manually restoring four pieces of mutable batch state). Invariants are encoded in control-flow combinators rather than readable code. Debugging a stuck run requires understanding Fiber interruption, Ref/Deferred semantics, and the batch coordinator at once. The 26 KB provider replay harness exists largely because the runtime cannot be exercised simply.

**W3 — Leaky provider abstraction.** 11 `provider-*` packages; [provider-acp adapter](/tmp/opencode/t3code/packages/provider-acp/src/server/adapter.ts) is **12,104 lines**, provider-opencode 5,705, provider-pi 4,973. The "generic" interface must model provider-native sessions, thread refs, pending background tasks, and capabilities, and the policy layer enumerates 11 provider-dependent capabilities ([CommandPolicy.ts:22](/tmp/opencode/t3code/apps/server/src/orchestration-v2/CommandPolicy.ts:22)). The abstraction does not hide provider differences — it catalogues them. Fixing a normalization bug (todos, plan steps, usage, subagents) means fixing it N times.

**W4 — Durability tradeoff silently loses recent commits on power loss.** [Sqlite.ts:80](/tmp/opencode/t3code/apps/server/src/persistence/Sqlite.ts:80) sets `PRAGMA synchronous = NORMAL`, with a comment explicitly acknowledging that OS crashes or power loss can roll back post-checkpoint commits. Defensible for performance, but the UI never surfaces the risk and there is no `FULL` opt-in. For a tool whose entire value is conversation/work history, that deserves a choice.

**W5 — Unbounded internal PubSub channels.** [EventSink.ts:294](/tmp/opencode/t3code/apps/server/src/orchestration-v2/EventSink.ts:294) and [OrchestrationEventStore.ts:306](/tmp/opencode/t3code/apps/server/src/persistence/OrchestrationEventStore.ts:306) use `PubSub.unbounded`. A bounded path with a 1,000-item / 8 MB budget exists but is only enabled for RPC subscribers. A stalled internal worker (hung MCP call) accumulates events without limit — a slow memory leak that can take down the server.

**W6 — IPv6 hole in the private-network gate.** [startupAccess.ts:71](/tmp/opencode/t3code/apps/server/src/startupAccess.ts:71) strips only `::ffff:` and then requires `isIPv4`; both endpoints must satisfy it ([startupAccess.ts:87](/tmp/opencode/t3code/apps/server/src/startupAccess.ts:87)), yet the server advertises `http://[::1]:3773` for host `::` ([startupAccess.test.ts:75](/tmp/opencode/t3code/apps/server/src/startupAccess.test.ts:75)) and the shared classifier already knows `::1`, ULA, and link-local are private ([hostClassification.ts:78](/tmp/opencode/t3code/packages/shared/src/hostClassification.ts:78)). With `--private-network-only` on a dual-stack host, connections to the very URL printed are destroyed. Correct on security, broken on usability.

**W7 — Hand-rolled Windows `cmd.exe` escaping verified only as strings.** [shell.ts:36](/tmp/opencode/t3code/packages/shared/src/shell.ts:36) implements `^`-escaping and [:1219](/tmp/opencode/t3code/packages/shared/src/shell.ts:1219) spawns with `shell: true`; the test at [shell.test.ts:1435](/tmp/opencode/t3code/packages/shared/src/shell.test.ts:1435) only asserts the produced string, never executes a real `.cmd` shim. Provider CLI launchers on Windows receive paths and prompts containing `&`, `!`, `%`, quotes, or trailing backslashes through an escaping scheme whose `^`/quote/`CommandLineToArgvW` interaction is notoriously subtle. Wrong arguments at best; injection surface at worst.

**W8 — 119 migrations, nine of them data-repair.** [Migrations.ts:134](/tmp/opencode/t3code/apps/server/src/persistence/Migrations.ts:134) enumerates IDs 1–119, including `CanonicalizeModelSelections`, `CleanupInvalidProjectionPendingApprovals`, `RepairAutomaticSettlementTimestamps`, `RepairClientSettlementTimestamps`, `RepairBooleanSettledOverride`, and `RepairStaleTitleRegeneration`. Divergent recorded names are only logged; V2-ID collisions hard-fail. Repeated repair migrations are direct evidence that earlier application logic wrote corrupt rows more than once. The schema has not converged.

**W9 — Prompt dedup couples an in-memory `Map` to persisted payload representation.** [OrchestrationEventStore.ts:307](/tmp/opencode/t3code/apps/server/src/persistence/OrchestrationEventStore.ts:307) and [:469](/tmp/opencode/t3code/apps/server/src/persistence/OrchestrationEventStore.ts:469) encode repeated subagent prompts as `prompt: ""` plus sequence anchors with a hardcoded 4,096-entry cap, reconstructed via correlated SQL. A future pruning/retention change can silently blank out prompts in old threads.

**W10 — Small issues worth naming:** guest sharing is beta-gated off by default and silently 403s if settings are unreadable ([GuestShareService.ts:284](/tmp/opencode/t3code/apps/server/src/guest/GuestShareService.ts:284)); DPoP tolerance is a generous ±300s ([dpop.ts:19](/tmp/opencode/t3code/packages/shared/src/dpop.ts:19)); forward-compatible arrays silently drop unrecognized elements on decode ([baseSchemas.ts:140](/tmp/opencode/t3code/packages/contracts/src/baseSchemas.ts:140)); guest token signing uses `Effect.orDie` converting secret-store failure into a 500; each WebSocket connection rebuilds a ~25-layer RpcServer graph ([ws.ts:3877](/tmp/opencode/t3code/apps/server/src/ws.ts:3877)).

### Backend verdict — 7.5/10

The orchestration core, concurrency discipline, and security posture are genuinely top-tier and would stand up in a much larger product. The score is dragged down by extreme structural size, a provider abstraction that leaks almost everything, an Effect complexity tax that compounds over time, and a few concrete platform/durability gaps. I would trust it to run my agents today; I would be cautious about contributing to it without a long ramp-up.

### Specific functionality bugs from the live tracker

- **[#26227](https://github.com/pingdotgg/t3code/issues/26227) — open, unlabeled, disk-filling checkpoint bug.** In large workspaces, `git add -A` during checkpoint capture hits the 30s default timeout ([GitVcsDriverCore.ts:65](/tmp/opencode/t3code/apps/server/src/vcs/GitVcsDriverCore.ts:65)), leaving `tmp_objdir-bulk-fsync-*` directories behind; one reporter extrapolated ~23 million files / 150 GB, another reported disk falling to 0.5 GiB free. Multiple macOS and Windows reproductions on stable 0.1.2/0.1.4/0.1.5. This is a data/disk-loss-class issue and it is still open with no labels.
- **[#11458](https://github.com/pingdotgg/t3code/issues/11458) — OpenCode Auto ignores user permission patterns.** The adapter injects its own ruleset, overriding `opencode.jsonc`; commenters report explicit `deny` entries being **silently bypassed under Full access**. That is security-relevant, not merely annoying.
- **[#695](https://github.com/pingdotgg/t3code/issues/695) — 3–4× slower than native Codex for the same read-only task** (15+ min vs 4m35s), with multiple confirmations on Claude too. The README calls performance "a feature here"; the tracker disagrees.
- Other recurring themes: linked-environment threads hidden from sidebar (#27004), pairing only producing `http://` URLs (#26840), context indicator hidden by default (#9352), auto-scroll while reading earlier output (#3925).

---

## 5. Mobile app

### The central problem

The README sells "start a thread at your desk, then approve the next step from your phone". In code, that promise is **conditional on vendor cloud config**:

- [SettingsNotificationsRouteScreen.tsx:190](/tmp/opencode/t3code/apps/mobile/src/features/settings/SettingsNotificationsRouteScreen.tsx:190) renders a dead-end "Notifications require T3 Connect in this app build" when `hasCloudPublicConfig()` is false; [publicConfig.ts:59](/tmp/opencode/t3code/apps/mobile/src/features/cloud/publicConfig.ts:59) requires build-time Clerk keys and an HTTPS relay; [capabilities.ts:5](/tmp/opencode/t3code/apps/mobile/src/features/agent-awareness/capabilities.ts:5) gates all agent push behind it; the Android notification module only handles relay FCM (`AgentNotifications.kt:22`).
- **Impact:** For an OSS fork or self-hosted user pairing over LAN/Tailscale, there are **zero notifications**. No local notification is scheduled for pending approvals anywhere in `src/`. The phone must be open and watching. That guts the core use case for exactly the audience most likely to build from source.

### Major

**M1 — Home-screen widget cannot show live state.** [agentActivityWidgetTimeline.ts:8](/tmp/opencode/t3code/apps/mobile/src/widgets/agentActivityWidgetTimeline.ts:8) says "The widget only refreshes while the app is open"; after 10 minutes it repaints in-flight rows as "Out of date" ([:101](/tmp/opencode/t3code/apps/mobile/src/widgets/agentActivityWidgetTimeline.ts:101)), and [remoteRegistration.ts:1032](/tmp/opencode/t3code/apps/mobile/src/features/agent-awareness/remoteRegistration.ts:1032) confirms "no push path of its own". Glance at the widget later and it claims an agent is still working when it finished long ago. A snapshot with a stale label, not a live view.

**M2 — iOS on-device dictation requires iOS 26; deployment target is iOS 18.** [T3VoiceTranscriptionModule.swift:9](/tmp/opencode/t3code/apps/mobile/modules/t3-voice-transcription/ios/T3VoiceTranscriptionModule.swift:9) gates AppleSpeech behind `#available(iOS 26, *)` while [app.config.ts:468](/tmp/opencode/t3code/apps/mobile/app.config.ts:468) targets 18.0. Android gets on-device Google transcription on API 31+ ([voiceTranscription.android.ts:48](/tmp/opencode/t3code/apps/mobile/src/native/voiceTranscription.android.ts:48)). Offline voice input is effectively Android-only.

**M3 — Entire connection catalog is one SecureStore value; Android caps values at ~2 KiB.** [catalog-store.ts:18](/tmp/opencode/t3code/apps/mobile/src/connection/catalog-store.ts:18) writes the whole document under one key, with credentials, DPoP tokens, profiles and registrations inside ([storage.ts:116](/tmp/opencode/t3code/apps/mobile/src/connection/storage.ts:116)) mapped straight to `expo-secure-store` ([mobile-secure-storage.ts:38](/tmp/opencode/t3code/apps/mobile/src/persistence/mobile-secure-storage.ts:38)). A handful of environments with long JWTs can exceed the cap; the write fails as a generic `ConnectionTransientError` with no hint that storage is full. No sharding, no mitigation.

**M4 — No app lock, no background privacy screen, secrets in React state.** No privacy-screen or biometric plugin in [app.config.ts:138](/tmp/opencode/t3code/apps/mobile/app.config.ts:138) and no `AppState`-driven blur overlay. Secret values sit in component state until a request closes ([SecretRequestCard.tsx:105](/tmp/opencode/t3code/apps/mobile/src/features/threads/SecretRequestCard.tsx:105)). Thread content is cached in **unencrypted** SQLite ([mobile-database.ts:145](/tmp/opencode/t3code/apps/mobile/src/persistence/mobile-database.ts:145)). Anyone with the unlocked phone sees approval prompts, code, and possibly secrets in the app switcher. For an app whose purpose is remote code control, a glaring omission.

### Moderate

- **Android "Approve"/"Answer" notification buttons only open the thread** ([AgentActivityPresentation.kt:23](/tmp/opencode/t3code/apps/mobile/modules/t3-agent-notifications/android/src/main/java/expo/modules/t3agentnotifications/AgentActivityPresentation.kt:23), wired at [AgentNotifications.kt:321](/tmp/opencode/t3code/apps/mobile/modules/t3-agent-notifications/android/src/main/java/expo/modules/t3agentnotifications/AgentNotifications.kt:321)). You tap "Approve", wait for launch, navigate, find the card, and tap again — friction at exactly the wrong moment.
- **Native notification copy is hardcoded English** in Kotlin/Swift while the app ships 10 locales with 5,119 keys each.
- **Plain-HTTP pairing accepted; token may travel in query string.** [remote.ts:10](/tmp/opencode/t3code/packages/shared/src/remote.ts:10) allows `http:`/`ws:` and [:148](/tmp/opencode/t3code/packages/shared/src/remote.ts:148) reads tokens from hash *or* query; [pairing.ts:9](/tmp/opencode/t3code/apps/mobile/src/features/connection/pairing.ts:9) builds `http://` for IP literals. There is a good mitigation against cross-transport token reuse ([routes.ts:364](/tmp/opencode/t3code/packages/client-runtime/src/connection/routes.ts:364)), but no warning UI and a same-Wi-Fi attacker can capture the one-time token.
- **Corrupt connection catalog is silently deleted** ([catalog-store.ts:99](/tmp/opencode/t3code/apps/mobile/src/connection/catalog-store.ts:99)): decode failure logs, deletes the key, and falls back to empty. Every saved environment and credential disappears with no explanation.
- **iOS WebSocket accepts 128 MiB frames** ([T3WebSocketModule.swift:46](/tmp/opencode/t3code/apps/mobile/modules/t3-web-socket/ios/T3WebSocketModule.swift:46)); a buggy host can OOM the app with one frame.
- **Only one pending approval per thread is surfaced** ([use-selected-thread-requests.ts:220](/tmp/opencode/t3code/apps/mobile/src/state/use-selected-thread-requests.ts:220)) — no "1 of 3" queue indication.
- **No offline approval queue** ([PendingApprovalCard.tsx:44](/tmp/opencode/t3code/apps/mobile/src/features/threads/PendingApprovalCard.tsx:44)) while messages get a fortress-grade outbox. If the phone is offline, the approval cannot be answered from the phone at all — the opposite of the app's purpose.
- **Broad WebView permissions** with `originWhitelist={["*"]}`, `mixedContentMode="always"`, universal file access ([PreviewStreamWebView.tsx:370](/tmp/opencode/t3code/apps/mobile/src/features/browser/PreviewStreamWebView.tsx:370)) and Android MCP navigation gate returning `true` for all requests ([McpAppWebView.tsx:578](/tmp/opencode/t3code/apps/mobile/src/features/threads/McpAppWebView.tsx:578)). Mitigated by iframe sandbox and a shared secret, but broader than necessary.
- **SSH environments explicitly unsupported on mobile** ([platform.ts:219](/tmp/opencode/t3code/apps/mobile/src/connection/platform.ts:219)).
- **Widget is iOS-only**, and personal-team iOS builds lose widgets entirely ([app.config.ts:200](/tmp/opencode/t3code/apps/mobile/app.config.ts:200), [:481](/tmp/opencode/t3code/apps/mobile/app.config.ts:481)).
- **Notification-type preferences hardcoded** to all-on in relay registration ([registrationPayload.ts:49](/tmp/opencode/t3code/apps/mobile/src/features/agent-awareness/registrationPayload.ts:49)); only a coarse Live Activities toggle exists.

### What is excellent on mobile

Offline outbox; native FCM handling that survives a dead JS bridge with 64-entry dedup and route sanitization; approval cards that hide the middle of long commands with a character count; scope checks at read time in every delivery/response path; pairing that checks expected environment identity *before* redeeming the one-time code; native P-256 DPoP keys; committed i18n catalogs; sandboxed MCP relay HTML; preview tunnel bound to 127.0.0.1 that refuses non-loopback CONNECT targets; per-phase connection errors with trace IDs and jittered backoff; 44 px (48 on Android) minimum hit targets and 735 `accessibilityLabel` occurrences.

### Mobile verdict — 7/10

Very well engineered at the code level; deductions are almost entirely product and parity decisions. It behaves like a polished **remote console you must have open**, not a reliable **pocket approval device**. Fix cloud-independent notifications and honest widget state and it jumps to 8.5.

---

## 6. Trust, governance, and project culture

This is where the review gets uncomfortable, and it has nothing to do with TypeScript.

**Telemetry history.** Issue [#4123](https://github.com/pingdotgg/t3code/issues/4123) ("Why promise no opt-out telemetry while telemetry has been on the whole time?") accumulated a long, ugly thread: telemetry was on by default for months before being documented in September 2026; opt-out was an undocumented environment variable; an enterprise user described a potential compliance breach discovered only through SSL cert errors to PostHog; a maintainer reply was signed "🤖 Claude Opus 5.5 responding on behalf of Theo"; the issue was closed after fixing an unrelated part while default-on consent, in-app control, disclosure and policy remained open; a user reported a 700k-view tweet about it and claimed the poster was blocked. Current state is better — [docs/user/telemetry.md](/tmp/opencode/t3code/docs/user/telemetry.md:1) documents events, `T3CODE_TELEMETRY_ENABLED=false`/`DO_NOT_TRACK=1`, CI defaults, managed policy, mobile toggles, and an OTLP export path — but **desktop/server still have no in-app toggle**, and the preference only exists as an env var. For an app handling source code and credentials, default-on analytics with env-var-only control is a trust mistake, and the way the issue was handled makes it worse.

**Contributor posture.** [CONTRIBUTING.md:1](/tmp/opencode/t3code/CONTRIBUTING.md:1) opens with: *"We are much more bottlenecked by review capacity than we are creativity... If you're looking for things to contribute, here's my advice: Don't."* It auto-closes new features, UI overhauls, new providers, architecture overhauls, new auth methods, additional platforms ("I already regret Windows ARM"), and PRs whose author says a Gemini model or Muse Wonder wrote any of the code. There is a 3-open-PR limit and a 7-day rebase window. This is honest and arguably rational for a small team, but it means "open source" here means **source-available for inspection and self-hosting**, not a community project in any meaningful contribution sense. It also explains why 3,874 issues are open: the bottleneck is deliberate.

**Velocity vs stability.** The repo is ~10 months old with ~14.5k commits and nightlies cut roughly every 6–7 hours ([releases API](https://api.github.com/repos/pingdotgg/t3code/releases)). 249 open bugs, 150 `needs-triage`, and several high-impact unlabeled issues (#26227) suggest a project shipping faster than it can stabilize.

**Bus factor.** One contributor has 5,973 commits; the founder has 1,194; no one else exceeds 612. Combined with 17k-line core files and an Effect-heavy codebase, the knowledge concentration is extreme. If the top contributor disappears, this codebase becomes effectively unmaintainable by outsiders.

---

## 7. Priority fix list — what I would change first

1. **Render a skeleton in the first-run pending state** (M1). Four seconds of blank screen on first launch is unacceptable and trivial to fix.
2. **Fix or explicitly gate the checkpoint Git timeout** (#26227). No user should lose 150 GB to `tmp_objdir-*` leftovers. Pass an explicit timeout, clean up temp object dirs on kill, and back off.
3. **Make permission rules authoritative over provider config** (#11458), especially `deny` under Full access. Silent bypass of a user's explicit deny is a security bug.
4. **Cloud-independent push notifications + honest widget state** on mobile. Without this the phone app's headline use case is fiction for self-hosters.
5. **Add an in-app telemetry toggle for desktop/server**, default off for new installs, and close the loop on #4123 with a real apology and policy.
6. **Split the orchestrator and provider adapters.** Start by extracting dispatch cases from [Orchestrator.ts:16117](/tmp/opencode/t3code/apps/server/src/orchestration-v2/Orchestrator.ts:16117) and shared normalization from the 12k-line ACP adapter. This is the only way to make the project survivable long-term.
7. **Keyboard-accessible terminal resize** (M5) and replace all 14 `aria-description` uses (m1).
8. **Add an app lock / background privacy screen** on mobile and shard the SecureStore catalog.
9. **Offer `synchronous = FULL` as an opt-in** and bound internal PubSub channels.
10. **Triage the unlabeled high-impact bugs.** #26227 having zero labels after months is a process failure.

---

## 8. Who should use it — and who should not

**Use it if:** you already pay for Claude Code / Codex / OpenCode subscriptions, want one interface across several agents, want per-thread worktrees and phone-based approvals, and are comfortable with beta software and nightly cadence. The security architecture is thoughtful enough that I would trust it with a real codebase.

**Think twice if:** you self-host and expect phone notifications without the vendor cloud (you won't get them); you need rock-solid large-workspace checkpointing; you require a GUI toggle for telemetry; you want to contribute a feature (you can't); or you need a low-drama, stable tool. This is a fast-moving, founder-driven, high-opinion product wearing open-source clothing — which is fine, as long as you know that's what you're installing.

**Final line:** the engineering is better than the governance, the code is better than the UX, and the promise on the box is slightly better than what ships. 7/10, with a clear path to 8 if they fix the blank screen, the checkpoint disk leak, and the phone notification story.
