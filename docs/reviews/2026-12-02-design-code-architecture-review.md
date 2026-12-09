# Design, Code & Architecture Review — `Emergency-AI`

**Date:** 2026-12-02

## 1. Executive Summary

`Emergency-AI` is an unusually disciplined local-first RAG and offline knowledge platform (~15.1k LOC across 51 Python modules in `app/`, root CLI/recovery scripts, ~1k LOC vanilla JS frontend, 107 Python test files, 11 browser tests, and an emergency-advice eval suite). Its engineering fundamentals—**zero third-party runtime dependencies**, **fail-closed safety gating**, **secure archive/download handling**, and **crash-recoverable transactional upgrades**—are well above typical OSS quality.

Its primary architectural risk is **structural complexity concentration in the post-generation regex validation layer**: ~12 Python modules and a 1,671-line topic config now act as a bespoke multilingual (EN/PT/ES) symbolic NLP verifier, which is hitting a maintainability and accuracy ceiling (the project's own latest eval in `docs/reviews/open-quality-work.md` shows **34/96 unnecessary whole-answer rejections**). Alongside this are a handful of concrete thread-safety bugs, SSE UX/timeout risks, a same-origin Kiwix proxy security trade-off, and an installer-to-upgrader provenance gap.

---

## 2. Architectural Strengths

- **True Zero-Dependency Portability**: Pure Python 3.8+ stdlib (`http.server`, `sqlite3` FTS5, `urllib`, `html.parser`, `subprocess`) + vanilla HTML/CSS/JS + vendored QR generator, bundled with `python-build-standalone`. It genuinely runs off a USB drive with zero internet or pip installs.
- **Safety-First Retrieval & Prompt Budgeting**:
  - `app/query_planner.py` deliberately ignores assistant history (using only the last 3 user turns) to prevent hallucination feedback loops.
  - `app/engine.py` (`fit_messages`) binary-searches over *whole* source sections using llama.cpp `/apply-template` + `/tokenize`, refusing to truncate mid-procedure.
  - `app/guidance.py` verifies SHA-256 hashes of curated fallback units against source text so stale paraphrases fail closed.
- **Hardened Downloads, Extraction & Transactional Upgrades**:
  - `app/downloads.py` enforces HTTPS-only redirects (`_HTTPSRedirectHandler` + `curl --proto =https --proto-redir =https`), validates `ZipInfo.orig_filename` against Windows separator/NUL normalization, blocks symlink/traversal/cyclic links, writes via `mkstemp` + `os.replace` to prevent hard-link clobbering, and probes umask without mutating global state.
  - `upgrade_recovery.py` is intentionally decoupled from `app/` (zero app imports), uses `fsync` + directory sync + cross-platform `flock`/`LockFileEx` maintenance locks, and disables git hooks (`-c core.hooksPath=`) on merge.
- **Cross-Platform Test & CI Rigor**: `.github/workflows/tests.yml` covers Linux/Windows/macOS across x86_64 and ARM64 (Python 3.8–3.14), JS syntax/browser tests, plus a real-GGUF upgrade/rollback workflow (`native-model.yml`).

---

## 3. High-Impact Architectural & Design Issues

### A. The Regex-Verifier Scaling Ceiling (Maintainability & 35% False-Rejection Rate)
- **Where**: `app/claim_validation.py` (724 LOC), `app/explanation_validation.py`, `app/safety_patterns.py`, `app/answer_validation.py`, `app/applicability.py`, `app/quality_details.py`, `app/snake_claims.py`, `app/transport_claims.py`, `app/compression_claims.py`, `app/claim_links.py`, `app/patient_facts.py`, `app/action_patterns.py`, `config/retrieval-topics.json` (1,671 lines).
- **Problem**: To keep small local LLMs from emitting unsafe advice, the system incrementally grew a deterministic EN/PT/ES semantic parser out of hand-written regexes. This has led to fragile, literal prose rules—for example:
  - Hardcoded English headings (`claim_validation.py:390`: `if normalize(units[heading][0]) != 'examples of products to consume are':`).
  - Near-verbatim sentence matching (`claim_validation.py:216`: `r'\b(?:(?:re enter|return to|go back to) (?:the )?(?:garage|area|building|house) only after trained personnel declare the area safe|...'`).
  - Domain-specific causal graph parsing in regex (`explanation_validation.py` only runs for `'snakebite'`).
- **Impact**: High maintenance tax across 3 languages, brittle coupling to specific source phrasing, and a **35% false-rejection rate** (34/96 valid answers unnecessarily replaced by terse fallbacks in `docs/reviews/open-quality-work.md`) while still missing novel phrasings.
- **Recommendation**: Separate **hard safety invariants** (small, auditable, domain-critical redlines: e.g., no tourniquet/suction on snakebite, no CPR on responsive patients, no oral liquids if unable to swallow, no water on grease fires, no indoor generators) from **general faithfulness/citation checks**. For general faithfulness, prefer structural/extractive generation (e.g., constrained JSON/structured step selection or sentence-level grounding against retrieved unit IDs) over expanding free-text regex NLP.

### B. Buffered SSE Breaks Streaming UX & Risks Timeouts on Slow Hardware
- **Where**: `app/engine.py:331-363`, `app/server.py`, `web/app.js:720-760`.
- **Problem**: Although `/api/ask` uses `text/event-stream`, `Engine.answer()` buffers the entire LLM response (up to 128 KiB) before yielding a single `token` event so `validate_answer()` can inspect the full draft. On CPU-only hardware (the primary emergency fallback target), generation can take 1–3+ minutes with **zero SSE bytes sent** after `sources`.
- **Impact**: Poor perceived latency, no incremental progress beyond client-side elapsed seconds, and risk of mobile browsers / proxies dropping idle HTTP connections mid-generation.
- **Recommendation**: Emit periodic SSE heartbeat comments (`: keepalive\n\n`) or `event: progress` frames (e.g., every 5–10s during buffered generation) so connections stay alive and the UI can show real server activity.

### C. Same-Origin Kiwix Proxy Threat Model & Rigid Origin Check
- **Where**: `app/server.py:147-218` (`_proxy_kiwix`), `app/server.py:239-241` (`do_POST`).
- **Problem**:
  1. Kiwix ZIM HTML/JS is reverse-proxied under `/kiwix/...` on the **exact same origin** as the Emergency-AI control plane. Any malicious or compromised script inside a downloaded ZIM archive executes with full same-origin access to `POST /api/models`, `POST /api/ask`, and `GET /api/guide` (including user-added personal files in `knowledge/extra/`). (This is acknowledged in `docs/reviews/open-quality-work.md`, but remains an unmitigated boundary violation.)
  2. `do_POST` checks `origin != "http://" + Host`. This breaks behind any HTTPS reverse proxy (where `Origin` is `https://...`) and trusts a spoofable/proxy-rewritten `Host` header.
- **Recommendation**: Serve Kiwix on a separate port or sandboxed CSP/iframe origin where feasible, or require a per-session random CSRF token in an `X-Emergency-AI-Token` header injected into `index.html` (which ZIM pages under `/kiwix/` won't have if `/kiwix/` is isolated from the root page via `sandbox` or restricted CSP).

### D. Installer ↔ Upgrader Provenance Mismatch
- **Where**: `install.sh:104-127`, `install.bat`, `app/updates.py:139-157`.
- **Problem**: `install.sh` pins exact SHA-256 checksums for portable Python (`python-build-standalone`), **but** downloads the app itself from mutable `refs/heads/main.tar.gz` and never writes an `app` baseline (`commit` + `files`) to `runtime/installation.json`. Consequently, every fresh standalone installation immediately reports `status: "blocked" ("Standalone baseline is unknown; reviewed baseline import is required.")` when running `--check-updates` or `--upgrade`.
- **Recommendation**: Resolve the `main` commit SHA via the GitHub API during install, fetch the immutable commit tarball, compute the managed file manifest, and write `runtime/installation.json` at install time so fresh standalone installs can self-upgrade cleanly.

### E. Aggressive Age-Scoping Filter & Unpopulated Conflict Policy
- **Where**: `app/retrieval.py:183-191`, `config/source-policy.json`.
- **Problem**:
  1. In `app/retrieval.py:183-191`, when the user does not mention an age, `relevance()` returns `0` for any source whose detected age scopes have `len(scoped) == 1`. A general adult first-aid passage that happens to mention "adult" once (without also mentioning "child"/"infant") gets discarded completely.
  2. `config/source-policy.json` currently has `"rules": []` — the full conflict-resolution subsystem (`app/source_policy.py`) is wired in, but relies entirely on `unresolved` withholding until curated precedence rules exist.

---

## 4. Concrete Code-Level Bugs & Concurrency Risks

| Severity | Location | Issue |
|---|---|---|
| **High (Concurrency)** | `app/retrieval.py:266-267` | Directly reads `client._catalog_checked` and sets `client._books = None` **without acquiring `client._catalog_lock`**, bypassing `KiwixClient.invalidate_catalog()` (`app/kiwix.py:113-120`). Concurrent `/api/status` and `/api/ask` calls can race on catalog state. |
| **High (Concurrency)** | `app/launcher.py:448-456` | `stop_llm()` mutates `self.procs` (`self.procs.remove(process)`) and `self.llm_process` without a lock. A `Ctrl+C` shutdown calling `Launcher.stop()` during an active `ModelManager._switch` can race or raise `ValueError`. |
| **Medium (Concurrency)** | `app/models.py:157, 168-171` | `ModelManager._switch` mutates `self.engine.settings` in-place from a background thread while HTTP handler threads read `settings` concurrently without synchronization. |
| **Medium (Bug)** | `app/generation.py:97-99` | `AnswerFilter.finish()` unconditionally discards `self.pending` assuming it could be a partial `<think>` tag. Any normal non-thinking answer ending with `<` or `<t` (e.g., `"keep temperature <"` or `"<3"`) has its trailing characters silently stripped. |
| **Low (Error handling)** | `app/server.py` & `web/app.js:559` | Server 500 handlers return raw `{"error": str(e)}` (leaking internal paths/exception text), and `switchModel()` calls `await response.json()` unconditionally before checking `response.ok`, causing a `SyntaxError` on non-JSON error responses. |
| **Low (Startup latency)** | `upgrade_recovery.py:553-570` | Every interactive `./run.sh` start unconditionally runs `os.execv(..., '--no-update-check')` even when `startup()` skipped the check (24h cache fresh) or did nothing—paying an extra Python startup and briefly contending for an exclusive `maintenance_lock` when another instance is already running. |

---

## 5. Performance, UX & Code Organization

- **Local BM25 Hot-Path Work (`app/knowledge.py:240`)**: `tokenize(ch.section)` is recomputed on every chunk for every query instead of cached on `Chunk`, `is_relevant()` scans `SYNONYMS` linearly per query term, and `authorities/` + `extra/` guides are duplicated 3× in memory (once per `en`/`pt`/`es` index). Fine at current guide counts, but trivial to cache.
- **Package Structure (`app/`)**: `app/` is a flat directory of 51 modules (~15.1k LOC) spanning four distinct bounded contexts:
  1. **Serving & Runtime** (`server`, `engine`, `llm`, `generation`, `launcher`, `models`, `config`, `net`, `qr`, `startup*`)
  2. **Retrieval & Indexing** (`retrieval*`, `query_planner`, `knowledge`, `kiwix`, `document_index`, `passages`, `source_policy`, `source_sections`)
  3. **Safety & Claim Validation** (`guidance`, `answer_validation`, `claim_validation`, `explanation_validation`, `safety_patterns`, `applicability`, `quality_details`, `*_claims`, `patient_facts`, `action_patterns`)
  4. **Setup & Transactional Upgrades** (`prepare`, `downloads`, `updates`, `upgrade_*`)

  Grouping these into subpackages (e.g., `app/serving/`, `app/retrieval/`, `app/validation/`, `app/upgrades/`) would make dependency boundaries explicit and enforce that `validation/` and `upgrades/` stay cleanly decoupled.
- **Workspace Hygiene**: `git status` shows untracked `mcp-server.log` and draft files under `docs/superpowers/` (consider adding `mcp-server.log` to `.gitignore` if generated locally).

---

## 6. Prioritized Recommendations

1. **Immediate (Low-Risk Bug Fixes)**:
   - Call `client.invalidate_catalog()` in `app/retrieval.py:266-267` instead of touching private fields; add a lock around `Launcher.procs`/`llm_process` and `Engine.settings`.
   - Fix `AnswerFilter.finish()` (`app/generation.py:97-99`) to flush `self.pending` when not inside `<think>`.
   - Add SSE keepalive comments (`: keepalive\n\n`) during buffered generation in `app/server.py`.
2. **Short-Term (UX, Security & Lifecycle)**:
   - Have `install.sh` / `install.bat` pin the resolved commit SHA and write `runtime/installation.json` so fresh standalone kits can self-upgrade.
   - Add safe JSON parsing in `switchModel()`.
   - Introduce a CSRF token header on state-changing `/api/*` POST endpoints and accept `https://` `Origin` when behind a proxy, or isolate `/kiwix/` on a separate origin.
   - Only `os.execv` in `upgrade_recovery.py:553-570` when `startup()` returns `True` (an upgrade actually occurred).
3. **Medium-Term (Strategic Architecture)**:
   - Split `app/` into focused subpackages (`serving`, `retrieval`, `validation`, `upgrades`) to make boundaries enforceable.
   - Consolidate the 12-module regex validation layer: keep a compact, high-precision **clinical redline filter** for life-safety contraindications, and shift general faithfulness/grounding toward structured/extractive selection against `guidance.json` / retrieved passage units to eliminate the 35% false-rejection bottleneck.
