# Platform Test Coverage Implementation Plan

> **For agentic workers:** Use `superpowers:executing-plans` to implement this plan task by task. Checkboxes track progress. Review each task before merging.

**Goal:** Close five test coverage gaps in model links, real llama inference, hardware and driver behavior, browser tests, and platform CI.

**Architecture:** Keep fast, deterministic tests on every pull request. Add a separate, opt-in release test for downloaded runtimes and real models, plus a hardware smoke procedure for machines with supported accelerators. Treat an unavailable CI runner as missing evidence, not a passing test.

**Tech Stack:** Python `unittest`, Node.js, GitHub Actions, pinned release artifacts with SHA-256, GGUF models, llama.cpp.

---

## File map and boundaries

| File | Responsibility |
| --- | --- |
| `app/upgrade_assets.py` | Read the active model for llama verification while retaining strict managed-path checks for writes. |
| `tests/test_upgrade_assets.py` | Link, missing-link, verification, and rollback regression tests. |
| `tests/test_native_runtime_upgrades.py` | Existing native artifact transaction tests; retain its fast no-model checks. |
| `tests/test_native_model_upgrade.py` | Opt-in real GGUF inference and true old-to-new llama transition. |
| `tests/fixtures/native-runtime-releases.json` | Reviewed old and new llama artifacts with immutable URLs, sizes, and SHA-256 digests. |
| `tests/manual/platform_smoke.py` | Opt-in hardware and driver smoke test, with machine-readable evidence. |
| `tests/fixtures/device-probes/` | Sanitized real `llama-server --list-devices` outputs for parser regression tests. |
| `tests/test_launcher_gpu.py` | Device parser and backend-selection fixture tests. |
| `tests/run_browser_tests.js` | Discover and run every `tests/test_*.js` script. |
| `.github/workflows/tests.yml` | Fast platform matrix and browser test gate. |
| `.github/workflows/native-model.yml` | Scheduled/manual real inference gate using pinned artifacts. |
| `docs/upgrades.md` | Release evidence policy and manual host-driver checks. |

Do not expand automatic upgrades to host graphics drivers. Keep model **reads** separate from managed-file **writes**; never allow an upgrade transaction to replace an external symlink target.

## Task 1: Make linked models usable during llama upgrades

**Files:** `app/upgrade_assets.py`, `tests/test_upgrade_assets.py`.

- [ ] Add a failing test that selects `models/linked.gguf`, points it at a temporary GGUF outside the installation root, performs a CPU llama upgrade using a local archive fixture, and asserts that downloaded and installed model checks receive that target. Assert the link and its target bytes remain unchanged after upgrade and rollback. Skip only when the OS cannot create a file symlink.
- [ ] Add failing cases for a broken selected link and a selected name containing a path separator. Both must stop **before** the download stub is called; neither may mutate files. Retain `test_model_upgrade_does_not_follow_external_file_symlink` as the negative write test.
- [ ] Run `python -B -m unittest tests.test_upgrade_assets -v`. Expected red result: the linked-model case raises `ValueError: Managed paths must not traverse a symlink`.
- [ ] Change `_active_model()` to validate the selected value as one `.gguf` filename, then inspect `root/'models'/name` as a read-only path. Require a regular, nonempty file after link resolution; allow a target on another filesystem. Preserve `_path()` for every transaction destination. Resolve the active model once before llama download/staging so a broken selection fails early; check it again before each model probe so a changed or removed link cannot silently pass.
- [ ] Run `python -B -m unittest tests.test_upgrade_assets tests.test_model_switching tests.test_upgrade_transaction -v`. Expected green result: linked-model reads work, external model writes remain blocked, and rollback restores the old runtime.
- [ ] Commit this independent regression fix.

**Acceptance:** A valid external model link permits a llama upgrade; a broken link yields a clear pre-download error; no model target is overwritten by llama or model-weight upgrade or rollback.

## Task 2: Test real model loading and a real version transition

**Files:** `tests/test_native_model_upgrade.py`, `tests/fixtures/native-runtime-releases.json`, `.github/workflows/native-model.yml`, `docs/upgrades.md`.

- [ ] Add a release fixture containing **two distinct** reviewed llama CPU builds for the same host platform. Record each publisher URL, expected byte size, SHA-256, tag, and platform. Reuse the catalog’s pinned `LFM3-1.7B-Q4_K_M.gguf` URL and digest from `config/models.json`; download it to an Actions cache or temporary directory, never into Git. Verify all bytes before extraction or execution.
- [ ] Write an opt-in `unittest` that installs the older build in a temporary root, puts the verified model under `models/`, selects it in `config/settings.local.json`, and confirms a bounded one-token `llama-cli` model probe works. Then call production `upgrade_assets.upgrade()` with the newer build, assert the journal and `release.json` identify the new tag and `model_check: passed`, and probe the installed binary again. Roll back and confirm original binary hash, tag, and model probe. Keep `tests/test_native_runtime_upgrades.py` for fast artifact activation without a model.
- [ ] Prove the new test fails when model verification is deliberately made to return success without running the binary, and when an intentionally invalid GGUF is supplied. This guards against a test that only checks metadata.
- [ ] Add `workflow_dispatch` and a scheduled run for the new test with a suitably long timeout and artifact caching. Keep it out of the default PR matrix because model downloads and inference are expensive. Upload the JSON result and redacted logs as CI artifacts; never mark a skipped model test as passed.
- [ ] Run locally with `EMERGENCY_NATIVE_MODEL_TESTS=1 python -B -m unittest tests.test_native_model_upgrade -v` on a supported host; inspect the before, after, and rollback probes. On a release candidate, require a recent successful run for the architectures claimed as native-inference tested.
- [ ] Commit the new test and workflow separately from Task 1.

**Acceptance:** At least one true old-to-new CPU runtime upgrade loads a real GGUF before activation, after activation, and after rollback. The test uses no mocked model-execution path and verifies exact artifact hashes. Unsupported platforms are reported as **untested**, not passed.

## Task 3: Obtain real GPU and host-driver evidence

**Files:** `tests/manual/platform_smoke.py`, `tests/fixtures/device-probes/`, `tests/test_launcher_gpu.py`, `docs/upgrades.md`.

- [ ] Capture sanitized `llama-server --list-devices` output from real CUDA, Vulkan, Metal, and CPU-only hosts. Add parser tests that assert detected backend, device name, and correct CPU fallback against those fixtures. Run `python -B -m unittest tests.test_launcher_gpu -v`; the new fixtures should expose any parser mismatch before changing detection code.
- [ ] Add an opt-in smoke script that accepts an installation root, a model filename, and an expected backend. It must call the installed launcher’s device probe, start the installed server, wait for health, send one bounded generation request, and stop only its own process. Emit JSON with OS/architecture/WSL status, engine tag and binary hash, model hash, host driver version when obtainable, raw sanitized device probe, selected backend, health result, elapsed time, and generation success. Nonzero exit on fallback when a specific backend was required.
- [ ] Test the script with a fake local server and captured device output on CI. Keep real hardware execution opt-in; CI simulation does not count as GPU validation.
- [ ] Run and save evidence on WSL2 with NVIDIA CUDA, native Windows with NVIDIA CUDA, a Vulkan host, and macOS ARM with Metal. Run a CPU-only case to verify fallback. Where a machine is unavailable, record the platform as missing evidence and do not claim it was validated. Perform the smoke test both before and after any manual host-driver update; driver installation and rollback remain the host’s procedure.
- [ ] Document exact commands, evidence location, and the distinction between mocked CI coverage and hardware proof in `docs/upgrades.md`.
- [ ] Commit the harness, parser fixtures, and documentation.

**Acceptance:** Each supported accelerator has a reproducible evidence record from real hardware, including the actual selected backend and one successful response. Missing hardware is visible in release notes rather than hidden by mock-based tests.

## Task 4: Run every browser test in CI

**Files:** `tests/run_browser_tests.js`, `.github/workflows/tests.yml`.

- [ ] Create a small Node runner that lists `tests/test_*.js`, sorts names, invokes each with `process.execPath` and inherited output, and exits nonzero if any test fails or none are found. It must work without Bash so the same command runs on Windows, macOS, and Linux.
- [ ] Before changing CI, run `node tests/run_browser_tests.js`. Confirm it includes `test_model_display.js`, `test_chat_rendering.js`, and `test_retrieval_ui.js` in addition to the six currently listed scripts. Temporarily make a disposable `test_*.js` exit nonzero and confirm the runner itself fails; remove the disposable file afterward.
- [ ] Replace the six hard-coded `node tests/test_*.js` workflow steps with `node tests/run_browser_tests.js`; keep `node --check web/app.js`.
- [ ] Run the runner locally and inspect one CI run on each OS. Commit.

**Acceptance:** All current and future `tests/test_*.js` files run on every platform job; any failure fails the job. The previously omitted three are visible in logs.

## Task 5: Make platform claims match CI evidence

**Files:** `.github/workflows/tests.yml`, `tests/test_native_runtime_upgrades.py`, `tests/fixtures/native-runtime-releases.json`, `docs/upgrades.md`.

- [ ] Pin the macOS ARM job to `macos-15` rather than the moving `macos-latest` label, while retaining `macos-15-intel` for Intel. Keep the existing two-Python-versions-on-one-ARM-runner approach. [GitHub's runner image list](https://github.com/actions/runner-images/blob/main/README.md) identifies those labels as ARM and Intel respectively. Pinning removes OS-image drift; it does **not** guarantee runner capacity. Retry a job cancelled before its first step and require a recent successful macOS ARM run before release. If capacity repeatedly blocks it, use a trusted self-hosted macOS ARM runner or a recorded manual run.
- [ ] Inventory native artifact support for Windows ARM. Today the native activation step runs only on Python 3.11, whereas the Windows ARM matrix entry uses 3.14, so it never runs there. Add a Windows ARM launcher/first-install smoke job that exercises whatever native artifacts are genuinely available. Add Windows ARM to the opt-in native activation test only after verified publisher artifacts and platform mappings are pinned; keep unsupported Kiwix/document tools explicitly manual. Do not change a skip to a pass by simply widening the workflow condition.
- [ ] Resolve the Python compatibility claim. `emergency.py` advertises Python 3.8+, but CI tests 3.11 and 3.14. Add a Python 3.8 compatibility smoke that imports the app and exercises CLI help/startup without downloads; run the full suite if its test harness supports 3.8. If the code truly requires a higher minimum, change the claim and user documentation in the same commit. Prefer retaining 3.8 if the smoke passes.
- [ ] Add a concise CI evidence table in `docs/upgrades.md`: OS/architecture, Python version, unit tests, native artifact activation, real model inference, and real GPU/driver smoke. Use `pass`, `manual pass`, `missing`, or `unsupported`; distinguish runner allocation failure from a test failure.
- [ ] Run `python -B -m unittest discover -s tests`, `node tests/run_browser_tests.js`, and `node --check web/app.js`; inspect the completed CI matrix. Commit.

**Acceptance:** A release cannot be called cross-platform validated when macOS ARM was cancelled, Windows ARM native tests were skipped, or a supported Python version had no test. Remaining manual-only hardware is named explicitly.

## Completion order and release gate

Implement Tasks 1 and 4 first because they give immediate regression protection. Task 2 builds on Task 1. Task 3 and Task 5 can then use the real inference results and hardware evidence. Do not delay the fast PR suite on large model downloads or scarce GPU runners.

Before merging the final task, review the five acceptance criteria against actual CI logs and saved hardware evidence. The merge gate is: all fast tests green on Linux, Windows, macOS Intel, and macOS ARM; browser test runner shows every JS test; native tests are either passed or clearly unsupported; a recent real-model upgrade/rollback pass exists; and accelerator claims have matching real-hardware evidence. An unavailable runner or machine leaves that platform’s validation open.
