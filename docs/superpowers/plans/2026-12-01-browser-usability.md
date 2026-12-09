# Browser usability and answer usefulness implementation plan

> **For agentic workers:** Use superpowers:executing-plans after the user approves this design. Steps use checkbox syntax for tracking. This document authorizes no implementation, commits, deployment or model changes by itself.

**Goal:** Make Emergency AI understandable and recoverable for a first-time user under pressure, while retaining offline functionality, source transparency and action conditions.

**Architecture:** Keep the existing dependency-free HTML/CSS/JavaScript UI and Python HTTP/SSE backend. Introduce explicit request and navigation states in the UI, request-scoped cancellation in the backend, and a separately evaluated improvement to preparedness-question relevance. Keep the current visual language; do not rewrite the app or introduce a frontend framework.

**Tech stack:** Existing Python standard library services, browser Fetch/AbortController and semantic HTML, Node regression tests, Playwright browser checks, existing model-backed answer-quality evaluator.

**Status:** Proposed design for user review. No production implementation has started.

**Preview:** [Clickable desktop/phone preview](../designs/2026-12-01-browser-usability-preview.html). Open the standalone HTML in a browser. Every screen uses sample data; none connects to the app. The sample checklist is illustrative, not a verified answer or new knowledge content.

## 1. Evidence and boundaries

Reviewed the running installation on port 8090 at 1366×900 and 390×844, with AI and ten Kiwix libraries available. Findings:

- Desktop and phone layouts were readable and had no observed horizontal overflow.
- Guide search found the requested bleeding section; guide navigation and citation highlighting worked.
- Simulated answer HTTP 503 produced only `Error: HTTP 503`.
- Simulated guide-search network failure left bleeding results under a new `shelter` query, with an unhandled fetch error.
- Source/backend terminology is exposed in routine controls and answer text.
- No Stop or New conversation control exists in the current interaction flow.
- Source inspection found no dedicated chat completion announcement and no Escape handling for the mobile sidebar.
- One live packing-list question produced food rules and narrow solar-equipment discussion before the useful packing checklist. This is a specific regression candidate, not a claim that all answers have that problem.

The existing startup-polish edits are a separate, uncommitted change. Preserve them and the unrelated untracked `mcp-server.log`. Record the actual deployed revision when evaluating: API version/model names do not establish which checkout is running.

Constraints:

- Preserve one hostname/port, offline operation, Kiwix navigation/scripts/media and existing source links.
- Preserve terminal CUDA, full GPU name, memory and platform output.
- Retain model filenames and technical details in the browser's AI details panel; do not invent hardware fields absent from the API.
- Preserve citations, source applicability, conflict handling, action conditions and withholding checks. Do not make unsafe answers look simpler by removing conditions.
- Keep all current guide and source content available. Reorganising navigation is not deleting knowledge.
- Keep EN/PT/ES support. Language does not imply country.
- No hosted fonts, analytics, CDN assets, external judge or production browser-test dependencies.
- Preview and plan live under export-ignored `docs/superpowers`; tests/evals remain in Git but excluded from installation archives.

## 2. Proposed screens and navigation

### A. Home: three clear tasks

Keep the cream/brown palette, readable typography and existing identity. The main flow becomes:

1. Compact immediate-danger notice: **Someone in immediate danger? Contact local emergency services if you can.** Action: **Open urgent help guides**.
2. **What do you need help with?** Explain: **Ask a question, or read an included guide without waiting for AI.**
3. Visible **Your question** label, example placeholder and text **Ask question** button. Put this before long lists of suggested topics, especially on phones.
4. **Read urgent help guides**: clear guide-opening cards for relevant reviewed sections.
5. **Prepare and learn**: planning cards, explicitly labelled as asking a question or opening a guide.

Desktop sidebar: Ask a question / Read a guide / Urgent help guides / New conversation. Guide contents move into Read a guide rather than dominating the initial screen. Phone navigation exposes Ask and Guides as visible controls, rather than relying entirely on a hamburger icon. A compact menu can hold secondary actions.

Retain the existing labelled emergency-number information in an expandable country list accessible from the urgent notice. No geolocation or country inference from EN/PT/ES. This task does not change the numbers; any future changes require verification against authoritative sources.

### B. Urgent help guides: direct access

Cards open the exact section of an included guide; they never silently submit a generic AI prompt. Candidate topics: severe bleeding, unresponsive/CPR, choking, fire/smoke, burns, seizure, severe allergic reaction and snakebite.

Before adding each card, verify its target exists, is readable, and includes the applicable conditions. If a target is missing or inadequate, complete a separately reviewed guide-content change before showing the card. Do not invent clinical text during UI implementation. The preview intentionally uses a content placeholder for guide bodies.

Use **Start a campfire** for intentional fire-making in Prepare and learn. Reserve **Fire / smoke** for immediate-danger guidance. Maintain access to all existing preparation topics, including alcohol and food preservation, through their relevant categories.

### C. Guide search and reading

- Persistent label: **Search included guides**.
- Scope explanation: **This searches the included guides. Offline libraries are searched when you ask a question.** No implication that this box searches all ZIM content.
- Results heading echoes the completed query: **Results for “bleeding”**.
- Loading: **Searching included guides…**. Old query results disappear immediately when a new search begins.
- Empty: **No matching guides. Try a shorter phrase or browse a topic.**
- Failure: **Could not search the guides. Check your connection to Emergency AI.** Buttons: **Retry search**, **Browse topics**.
- A failed guide load gets its own error panel and Retry/Back actions; an old guide must not be presented as the requested guide.
- Guide view retains title, selected section, Print and all existing content. Back returns to the prior guide/search/chat context, including scroll where practical.
- Use real history entries for user navigation; initialise/deep-link with replacement only when appropriate. Browser Back/Forward should traverse in-app views rather than unexpectedly leave the app.
- The app is offline with respect to the internet, not magically available after losing its local server. If the server is unreachable, clearly say so; do not promise uncached guides will load.

### D. Asking, waiting, stopping and retrying

States: idle → submitting → searching references → writing answer → completed / stopped / interrupted / failed. Do not derive writing solely from the first arbitrary token: existing early source-limit notices are not necessarily generated answer content. Add server stage events when needed.

- Waiting copy: **Searching offline references…** then **Writing your answer…**.
- Show elapsed time, not a fabricated percentage or completion estimate.
- After a long wait, say **This is taking longer than usual. You can stop or read a guide while you wait.** Use a configurable UI threshold initially 30 seconds; do not automatically resend or replace the request.
- **Stop answer** remains available while working. Browsing guides does not cancel a request; a visible status/action returns the user to the pending answer.
- Stop keeps displayed partial text, marks it **Answer stopped. This response is incomplete. Do not treat it as a complete procedure.** It does not become successful conversation context.
- Retry is explicit, preserves the original question, language and source selection, and sends one request. It does not silently substitute newly changed settings.
- Errors use a plain explanation and a recovery action. Raw HTTP codes/errors stay in Technical details. Keep private prompts and answer text out of new production diagnostic logs.

Error mapping:

| Condition | Visible text | Actions |
|---|---|---|
| Connection/network failure | Connection to Emergency AI was lost. Check that the launcher is still running and your device is connected to it. | Try again; connection details |
| Busy / temporary service failure | The app could not answer right now. | Try again; Browse guides |
| Stream ended without completion | The response was interrupted and may be incomplete. | Try again; Browse guides |
| AI unavailable, app reachable | AI is unavailable. You can still read guides; a search may return reference passages instead of a generated answer. | Read a guide; AI details |
| Libraries unavailable, app reachable | Offline libraries are unavailable. Included guides can still be searched. | Continue with guides; Details |
| Unsupported/unclassified failure | The request could not be completed. | Try again; Technical details |

Never label user-initiated Stop as a connection failure. Never announce success because a stream simply closed.

Cancellation is a backend task too. Browser AbortController alone does not prove generation stopped or release the model lease. Add a request-scoped cancellation signal and bounded cleanup for active retrieval/LLM streams. See Task 4 for the contract. Do not claim that unrelated model switching or all users' requests were stopped.

### E. Answer and reference presentation

- Directly answer the requested task first, with the required conditions attached to the relevant steps.
- Preserve partial/unverified answer markers and unresolved-conflict warnings in the main answer area.
- Replace **Retrieved references** with **References found for this answer**. This does not imply every retrieved source supports every claim.
- Replace **Source search and coverage** with **Search details**.
- Suggested ordinary note: **References were supplied to the AI, but citations have not been independently verified. Check important steps against the references.** Use only when references really were supplied.
- For unsupported passages: **This part was not checked against the offline references.** Do not relabel unsupported statements as sourced.
- For no sources: **No supporting offline references were found for this answer.** Ensure that matches actual provenance; source availability alone is not support.
- For unresolved conflict: **The references disagree about this step. The conflicting instruction has been left out.** Show applicable safe alternatives when genuinely supported. Keep this visible, not buried in a closed disclosure.
- Include the existing snapshot/outdated-source warning near affected references. A validated numeric citation is not a verified medical claim.
- Group references behind a labelled disclosure to reduce scrolling. Clicking a citation must open that disclosure, scroll to the correct message's source and highlight it. Provide a keyboard-usable return-to-citation action.
- Preserve included-guide same-tab opening and Kiwix full-article links; label links that open a new tab. Do not replace article/PDF navigation with a restricted text viewer.
- Model/backend/timing/search omissions remain inspectable in Details. Do not expose internal chain-of-thought.

### F. One library control

Header summaries:

- **Libraries: On · 10** when all ten are selected and enabled.
- **Libraries: On · 3 of 10** when a subset is selected.
- **Libraries: Off** when searching them is disabled.
- **Libraries: None selected** when enabled with an empty selection.
- **Libraries unavailable** if the catalog is unreachable; **Checking libraries…** during initial loading.

The panel owns the single **Search offline libraries** toggle and All/individual selections. Replace the duplicate composer checkbox with a summary link opening this same panel: **Searching included guides + 10 offline libraries** or **Searching included guides only**. The toggle controls searching, not the server process or ability to browse existing article links.

Use friendly titles and language names. Translate `partially_indexed` to **Some pages can be browsed but cannot be searched.** Distinguish that from **Search index unavailable** and **Not searchable yet** where those are the actual states. Keep archive IDs, indexed-page counts, editions and diagnostic details in per-library Details.

Turning search off preserves selected libraries. Filter changes apply to the next request, not an answer already in progress. Preserve existing browser-local preferences on upgrade, handle stale library IDs, and retain the existing all-libraries meaning when new libraries appear. Leave medical archive age warnings prominent.

### G. Model status and language

A readable **AI ready** status opens AI details, where full filenames and installed choices remain available. Preserve existing model-selection functionality, shared-server impact notice, queued-switch/loading/error states and prevention of conflicting operations. Do not change terminal hardware details.

Use language names in the chooser, with a clear selected state. Translate all new UI states to EN/PT/ES; leave already displayed messages in their original language. Apply a language change to the next request and navigation, not to an in-flight answer's labels.

### H. New conversation and persistence

Continue using tab-memory conversation history; do not introduce persistent chat storage in this project. State that plainly in a small, accessible help note: **Your conversation stays in this tab until you reload or close it. It is not saved for later.** This describes UI retention, not an assertion about every server-side log or private document.

New conversation is immediate only if there is no conversation/draft/in-flight request. Otherwise open a focus-managed confirmation dialog:

**Start a new conversation?**

**This clears the messages in this tab and starts without the previous conversation context. There is no saved chat history to restore.**

Actions: **Keep conversation**, **Start new conversation**. When a request is active, explicitly add that it will be stopped. Cancel its stream and prevent late events from repopulating the new chat. Preserve language, model and library preferences. Clear messages, draft, previous answer context and per-message references; restore the welcome screen.

### I. Accessibility and responsive behaviour

- Persistent visible labels for question/search; accessible names for all icon controls.
- Separate polite status live region for stage changes and completion; do not announce every streamed token.
- Treat the transcript as an appropriately labelled region; preserve readable order and stable focus.
- Move focus to errors only where needed to expose a failed action, not on every status poll.
- Mobile navigation has Escape dismissal, aria-expanded, focus return and predictable Tab order; if implemented as a modal drawer, trap focus and make background inert while open.
- Menus and dialogs are keyboard operable. Active language/section is conveyed programmatically, not only with colour.
- Aim for at least 44×44 CSS-pixel touch targets, visible focus, readable contrast and reduced-motion support.
- Verify 320, 390, 768 and 1366-pixel widths, 200% zoom, long translated labels, light/dark themes and a real/emulated mobile keyboard. Keep the composer and Stop action reachable.
- Preserve user-controlled scrolling during streaming. Offer **Jump to latest** when new content arrives below the current view.

## 3. Implementation units and verification

Avoid broad refactoring. Keep current functions in `web/app.js` unless a focused new unit demonstrably reduces complexity. If cancellation state warrants a small separate module, it must load locally, require no bundler and remain compatible with installation archives and existing test extraction. Do not decide the change by line count alone.

### Task 1 — Error recovery and search correctness

**Files:** `web/app.js` (`api`, `sideSearch`, `openGuide`, `ask`), `web/index.html`, `web/style.css`; new `tests/test_ui_recovery.js`; existing `tests/test_stream_completion.js`.

- [ ] Add failing tests for query A then B with responses arriving B then A; rejection after an earlier success; failed guide navigation; ask HTTP 503; explicit Retry carrying the original request.
- [ ] Specify each search with an increasing generation ID plus AbortController. Clear results on new input, ignore stale completions, catch errors and distinguish empty results from failure.
- [ ] Add a shared small error mapping function, not a framework. Preserve raw diagnostics behind Details.
- [ ] Implement guide loading/failure without mislabelling previous content. Preserve last navigation context for Back.
- [ ] Ensure retry disables itself while submitting and never enters automatic retry loops.
- [ ] Run `node tests/test_ui_recovery.js` and `node tests/test_stream_completion.js`. Manually replay the failed-search case with browser-local request blocking.

Behaviour assertions to encode:

```text
search('bleeding') succeeds; search('shelter') fails
=> result region has no bleeding result; current query is shelter; Retry is available
search A completes after search B
=> only B's result list may be visible
ask(request) fails with 503; user clicks Retry twice rapidly
=> one new request, identical q/lang/source-selection, and no duplicate history entry
```

### Task 2 — Information hierarchy and navigation

**Files:** `web/index.html`, `web/style.css`, `web/app.js` (`applyLang`, `loadGuides`, `openGuide`, `showChat`, event handlers); new `tests/test_ui_navigation.js`; guide catalog/content read-only unless a separately reviewed content gap is found.

- [ ] Inventory urgent-card targets and title/anchor availability in each supported language. Pin exact mappings in tests; no guessed fragment IDs.
- [ ] Add failing tests for direct guide opening (no `/api/ask` request), preserved deep links, browser Back/Forward and phone navigation.
- [ ] Build the approved home hierarchy and Ask/Guides/Urgent navigation. Replace ambiguous card labels and retain every existing topic through browsing.
- [ ] Put the composer before the long card list. Keep urgent guidance reachable while AI is busy or off.
- [ ] Use pushState for intentional view changes, popstate for restoration, replaceState for initial normalisation; avoid duplicate entries for status changes.
- [ ] Run `node tests/test_ui_navigation.js`; inspect desktop/mobile and verify existing citation-to-guide links.

### Task 3 — Library/model controls and understandable provenance

**Files:** `web/app.js` (`renderLibraries`, `renderModels`, `renderRetrieval`, `renderSources`, translations and storage handlers), `web/index.html`, `web/style.css`; `tests/test_retrieval_ui.js`, `tests/test_guidance_ui.js`, new `tests/test_ui_preferences.js`.

- [ ] Add state-table tests for library checking/on/subset/off/empty/unavailable, preference migration and library-list changes.
- [ ] Consolidate the search toggle and provide the composer summary link to the same panel. Freeze request selections at submission.
- [ ] Introduce plain state labels while retaining archived-source warnings and accurate diagnostic details.
- [ ] Add tests distinguishing supplied references, omitted references, no support, unresolved conflict and fallback evidence. No green verified badge from retrieval success.
- [ ] Introduce reference disclosures; citation clicks open the correct one before scrolling, support keyboard focus and return-to-citation, and preserve full Kiwix links/new-tab labels.
- [ ] Keep model switching shared-state notice and existing safeguards; handle initial checking separately from unavailable.
- [ ] Run `node tests/test_retrieval_ui.js`, `node tests/test_guidance_ui.js`, `node tests/test_ui_preferences.js`; inspect a Kiwix article and PDF end to end.

### Task 4 — Progress stages and genuine request-scoped cancellation

**Files:** `web/app.js`, `web/index.html`, `web/style.css`, `app/server.py`, `app/engine.py`, `app/llm.py`, `app/retrieval.py` as required for cancellation propagation, `app/models.py` only if lease integration requires it; new `app/answer_requests.py` for the small thread-safe cancellation registry; new `tests/test_answer_cancellation.py`; `tests/test_model_switching.py`, `tests/test_stream_completion.js`; new `tests/test_ui_request_states.js`.

Proposed contract:

```text
POST /api/ask includes an opaque random request_id scoped to this answer.
POST /api/ask/cancel includes that request_id and requests cooperative cancellation.
SSE stage events name searching/writing; terminal events distinguish completed/cancelled/error.
A cancellation registry holds threading.Event objects for active requests.
```

- [ ] Write failing tests for cancellation before first token, during retrieval, during generation, after completion, and concurrent unrelated answers/model switch waiting for a lease.
- [ ] Define bounded registry retention for the cancel-before-registration race; duplicate cancels are idempotent; expired IDs cannot cancel a later request. Tokens must be unguessable, never a global stop flag, never persisted or included in public diagnostics.
- [ ] Ensure cancellation works for all supported LLM backends. Close the owned upstream response, stop consuming it, check the event between retrieval steps, and release the answer slot/model lease once in `finally`.
- [ ] Check behaviour when a transport blocks. Reuse existing timeouts and add a bounded cancellation strategy where needed; never claim immediate GPU compute termination merely because the UI stopped. If a backend cannot cancel promptly, show the accurate state while keeping guide browsing available and preventing overlapping model use.
- [ ] Browser Stop records stopped state immediately, sends the cancellation request and aborts its own stream. A generation ID prevents late tokens or finalizers from changing a newer request.
- [ ] Add backend stage events at real boundaries; elapsed time is local and stage text is not inferred from a warning token.
- [ ] Keep incomplete text visibly marked; exclude it from successful conversation history. Retain existing conditions/validation gates in streaming and cancellation paths.
- [ ] Run `python3 -B -m unittest tests.test_answer_cancellation tests.test_model_switching`, `node tests/test_stream_completion.js`, `node tests/test_ui_request_states.js`. Exercise one real model cancellation and record lease release/next-answer success, not just the button label.

This task is larger than a visual Stop button and must not be skipped or replaced with browser-only abort.

### Task 5 — New conversation, contextual browsing and accessibility

**Files:** `web/app.js`, `web/index.html`, `web/style.css`; new `tests/test_ui_conversation.js`, `tests/test_ui_accessibility.js`; browser regression harness in Task 7.

- [ ] Add failing tests for resetting completed chats, discarding drafts, confirmation cancel, reset during generation, ignored late events and preference preservation.
- [ ] Implement accessible confirmation with safe focus return. Clear only this tab's conversation state; never reset server model or other clients.
- [ ] Add visible persistence copy. Do not add localStorage transcript storage or silently persist private conversations.
- [ ] Add labels/live status/aria-selected or aria-pressed as appropriate; implement Escape/focus behaviour for menus and dialogs.
- [ ] Implement Jump to latest without overriding scroll-up reading. Navigating to guides during generation retains a return-to-answer indicator.
- [ ] Add and run keyboard, live-region and reset tests; manually inspect 200% zoom, dark mode, phone layout and keyboard visibility.

### Task 6 — Preparedness intent and answer usefulness (separate quality change)

**Files:** `app/query_planner.py`, `app/retrieval.py`, relevant existing query/topic configuration after inspection, `app/engine.py` or existing generation instructions only where evidence requires it; `tests/test_query_planner.py`, `tests/test_relevance_quality.py`, `tests/test_quality_conditions.py`; `tests/evals/emergency_advice/cases.json` and its README/results when adding reviewed cases.

- [ ] Capture a baseline for the exact prompt **What should I pack for a power outage?** using the actual installed model/libraries. Preserve full answer and source passages outside the source tree or under ignored output.
- [ ] Add intent tests distinguishing packing/preparation from refrigerator food safety, solar-device troubleshooting and air-filtration requests. Include paraphrases and EN/PT/ES equivalents, plus questions where specialist equipment really is relevant.
- [ ] Inspect why existing preparedness/checklist sections lost ranking; fix intent-aware source selection and coverage rather than simply reordering unsupported generated text.
- [ ] Prefer applicable packing/checklist passages for packing questions. Do not force built-in sources ahead of better applicable Kiwix evidence; preserve conflict resolution and trusted-source policy.
- [ ] Reject generalisation of numbers from device-specific sources. A niche display's battery life must not become generic outage-kit advice.
- [ ] Keep checklist first with conditions attached; optional context follows. If supporting evidence is absent, label that limitation accurately. Never invent citations to give a checklist a sourced appearance.
- [ ] Inspect whether guide gaps require an authoritative-source addition. If so, research and review that content separately rather than bypassing validators or importing arbitrary text.
- [ ] Run relevant deterministic tests. Then compare baseline/candidate model-backed outputs with the same model/settings/data, three trials per affected case, using the established usefulness/unsafe instructions/citation errors/unnecessary withholding rubric.
- [ ] Run the broader answer-quality suite and inspect affected clinical cases for regressions. A passed retrieval score or transport run is not a passed answer-quality evaluation.

Example commands after case IDs are added (proposed IDs are part of this task):

```sh
python3 -B -m unittest tests.test_query_planner tests.test_relevance_quality tests.test_quality_conditions
python3 -B tests/evals/emergency_advice/runner.py run --url http://127.0.0.1:8090 --output output/advice/ui-preparedness-candidate --trials 3 --case outage_packing --case outage_packing_pt --case outage_packing_es
python3 -B tests/evals/emergency_advice/runner.py template --run output/advice/ui-preparedness-candidate/run.json --output output/advice/ui-preparedness-candidate/reviews.json
```

Do not point the evaluator at the existing installed server and claim it tests uninstalled candidate code. Use the documented temporary-checkout inspection wrapper or a verified separate app instance against the existing engines.

### Task 7 — Browser regressions, translations, documentation and release review

**Files:** new `tests/browser/ui_usability.spec.js` and a minimal test-only Playwright configuration/dependency manifest, `.github/workflows/tests.yml`, all new/updated Node tests, `docs/troubleshooting.md`, `docs/technical-reference.md`, relevant README sections. Browser dependencies stay under `tests/`, not in installed application requirements.

- [ ] Add a browser fixture serving the real UI with deterministic API fixtures for ready, AI-off, libraries-off, loading, delayed streams, HTTP failures, interrupted streams and conflicts. Keep mocks explicitly separate from live smoke results.
- [ ] Run browser tests for Chromium, Firefox and WebKit where supported. Test 320/390/768/1366 widths, EN/PT/ES, long source titles, light/dark, keyboard-only use, 200% zoom and mobile viewport/keyboard behaviour. Emulation does not replace a final real-phone check.
- [ ] Add automated accessible-name/focus/live-region assertions and a manual screen-reader pass. No claim of full accessibility compliance from DOM checks alone.
- [ ] Ensure every new Node test is called by CI; existing CI only explicitly calls selected JavaScript files. Keep the current Python/native installation matrices intact.
- [ ] Check that `git archive` includes any new production modules and excludes `tests/` plus `docs/superpowers/` preview/plans. Run installation smoke checks for local script loading and no network asset dependency.
- [ ] Update user docs for guide-vs-library search scope, Stop, Retry, new conversations, retention, browser/local-server connection failures and technical details.
- [ ] Run `python3 -B -m unittest discover -s tests`, `node --check web/app.js`, every affected Node test, and the browser suite. Review the diff for safety/provenance/cross-client regressions.
- [ ] Complete a live smoke on the candidate: question → visible stages → answer → citation → original article; failed search → retry; Stop → next question; new conversation; guide navigation/print; model menu without changing the user's model; both language switches and local-only/network use.
- [ ] Present evidence and known limitations for approval before committing/pushing/merging or updating the standalone installation, unless the user explicitly authorizes those actions separately.

## 4. Acceptance checklist

- [ ] New user can identify asking, direct guides and urgent guidance without knowing Kiwix or GGUF.
- [ ] Urgent card opens the correct reviewed guide section with no AI wait.
- [ ] Old search results never masquerade as results for a newer query.
- [ ] Every simulated failure has understandable recovery, and technical details remain inspectable.
- [ ] Status distinguishes checking, unavailable, disabled and selected-none accurately.
- [ ] Stop and reset affect only the appropriate answer; cancelled/incomplete text cannot become a completed procedure or leak into new chat history.
- [ ] Busy/slow AI does not prevent guide browsing; stop/retry cannot cause overlapping uncontrolled generation.
- [ ] Exactly one library-search enable control exists, with consistent header/composer summaries and preserved preferences.
- [ ] Critical conditions/conflicts/source-age warnings remain visible; citations still reach the correct source and original Kiwix content.
- [ ] Conversation-retention behaviour is plainly described and verified.
- [ ] Keyboard, mobile, translated and dark-mode flows remain usable.
- [ ] Preparedness responses improve in task usefulness without new safety/citation/withholding regressions; evidence is tied to the tested candidate.
- [ ] All production changes work offline and remain one-host/one-port.

## 5. Suggested delivery order and review gates

1. Approve or revise the preview/copy in this document. No app changes before this gate.
2. Implement Task 1 first: observed correctness defects have priority over visual polish.
3. Implement Tasks 2–3: navigation, wording, controls and provenance. Review desktop/phone screenshots before proceeding.
4. Implement Tasks 4–5: lifecycle, Stop, new conversation and accessibility. Review real cancellation evidence.
5. Implement Task 6 as a separate quality change with baseline/candidate evidence; do not bundle it invisibly into a UI-only release claim.
6. Complete Task 7, broader evaluation and final review. Ship only after user authorization.

These are incremental, reviewable changes, not a full frontend rewrite. Unknowns to resolve during implementation are concrete evidence questions (urgent section coverage, upstream cancellation behaviour and exact source-ranking cause), not permission to omit those requirements.
