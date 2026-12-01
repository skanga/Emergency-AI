# Upgrade Menu Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking. Implementation is complete in the feature/upgrade-menu worktree; native Windows/macOS CI validation remains pending.

**Goal:** Let users start immediately, select numbered upgrade groups, or update all automatically eligible components without typing component names, on Linux, macOS and Windows.

**Architecture:** Share one plain-text selection/preview layer between startup and standalone upgrade commands. Keep metadata discovery, artifact verification, per-component transactions and rollback in their existing modules. Execute app replacement last, so selecting App + llama actually updates both before startup enters a fresh process.

**Tech Stack:** Existing Python standard library (`argparse`, `unittest`, `unittest.mock`, `pathlib`), existing shell/batch launchers and GitHub Actions matrix. No terminal UI dependency, curses, arrow-key handling or ANSI requirement.

---

## Design and decisions

Use the previously proposed numbered menu. Alternatives considered: an update-all-only yes/no prompt is simpler but removes selective updates; an arrow-key checkbox UI needs more terminal/platform handling. Plain text supports copy/paste, screen readers, Windows consoles and SSH with little additional machinery.

Ordinary startup, for the reported installation:

```text
Updates available:
  1. App           d22579a -> 17bccdc       size unknown
  2. llama.cpp     b12719 -> b12870         ~293 MB
     CPU, CUDA, Vulkan

Other inventory: 13 current; 2 require manual attention.

Enter  Start now
A      Update all available, then start
1,2    Update selected items, then start
D      Show full update details

Choice [Enter]:
```

Counts are inventory records, not a claim that each record is a distinct component family. Derive them from the report, never from fixed values in this example. Decimal MB/GB formatting must be labeled consistently. The example llama size is approximate; real totals include CUDA companion downloads.

Standalone `--upgrade` uses the same groups and selection parser, but Enter means **exit without updates**, and its actions say **then exit**, not start. Empty/non-available inventories produce a truthful compact summary and return without an unnecessary menu. Manual/unavailable/unknown states are never described as current. When no menu is shown, point to `--check-updates` for the full details.

### Selection contract

- `A` / `all`: select every group containing at least one `available` record from this report.
- `D` / `details`: print the existing full report and redisplay the same numbered menu, without another network check or renumbering.
- `1,2` or `1 2`: select those displayed groups, deduplicated in displayed order. Whitespace and repeated entries are accepted.
- Enter: startup continues; standalone exits. `Q` / `quit` has the same behavior. EOF at selection/confirmation makes no changes. Ctrl-C preserves normal interrupt/cancel behavior rather than activating anything.
- Invalid numbers, zero, ranges such as `1-3`, unknown names, and mixed action tokens such as `A,1` produce a short example and reprompt. Do not partially apply an invalid selection.
- Preserve legacy exact component-name input as an alias to selectable groups (`app,llama`); a recognized but nonselectable group explains its status and reprompts. Command-line `--component` behavior remains available.
- A llama group selects only available **installed** backend/platform rows. It does not install missing backends or substitute architectures. Show current/deferred variants in details and in the selected preview when relevant.
- Group Kiwix archives under Kiwix data; preview lists the exact archives and sizes before approval. No archive-level selector is added in this change.

### Command-line contract

```sh
./run.sh --upgrade                       # interactive menu
./run.sh --upgrade --all                 # preview, then confirmation
./run.sh --upgrade --all --yes           # explicit noninteractive approval
./run.sh --upgrade --component llama --yes
python3 emergency.py upgrade --all --root '/path/to/other installation'
```

Windows equivalents use `run.bat` or an appropriate external Python. `--all` and `--component` are mutually exclusive. `--all --baseline` is rejected: baseline import is a separate, explicitly scoped operation. Existing `--component app --baseline COMMIT` remains supported. `--upgrade --yes` without selection remains an error; noninteractive selection without `--yes` remains an error. Validate these combinations before discovery.

`--all` means every **currently offered automatic update**, not manual adoption, source migration, drivers, unknown archives, or all upstream releases. No available rows is a successful no-op, with unresolved status counts shown. An apply failure returns nonzero in standalone mode. `--check-updates` and its JSON schema retain their existing detailed read-only behavior.

### Preview and confirmation

Render the same immutable report rows that will be passed to the existing installers:

- Group name and each selected backend/archive, old and new identities; abbreviate app commits only in the compact menu, preserve full identity in details/preview.
- Sum known artifact sizes, including nested `candidate.runtime_asset`; show `at least X; N sizes unknown` if any selected artifact size is absent. Unknown is not zero. Distinguish download bytes from additional disk/backup space; do not promise an exact disk requirement.
- State which installed rows will remain unchanged and why. Show important non-release/prerelease provenance for selected App/llama without flooding the initial menu.
- Print actual application order, backup location and the existing quality-evaluation limitation.
- Ask once: `Download, verify and apply these updates? [y/N]`. `--yes` skips only this question, not preview or validation.
- After success, list updated rows and their rollback commands. After a failure, identify completed, failed and not-attempted rows; retain the existing per-component rollback model. A multi-component selection is not an atomic transaction.

### Execution order and process boundaries

Current `perform()` stops after App or Python when more rows follow. That would make `A` misleading. Use this stable order:

1. Other eligible selected assets/tools/data, retaining their report order.
2. Eligible Python updates, only from an interpreter outside every selected Python destination.
3. App update last.

Python discovery in `app/updates.py` already returns `manual` for the running bundled interpreter; `app/upgrade_assets.py` independently refuses self-replacement. Retain both safeguards. Preflight all selected Python destinations **before the first mutation**, using the same resolved-path rule, and keep the apply-time check. Since eligible Python is not the running interpreter and application files are unchanged until the last step, it does not require the current blanket early break. Validate this explicitly in tests, including mixed App/Python selection.

After App succeeds, perform no further application imports, discovery or installs from the old process. Startup's existing `upgrade_recovery.launch()` fresh-process handoff remains responsible for starting the app; standalone maintenance exits. No persisted resume queue, silent recheck of newly discovered candidates, or extra automatic consent is added. Newly offered updates after installing a newer app/catalog wait for the next explicit check.

If a failure has rolled back cleanly and no transaction is pending, startup may continue with the verified remaining installation under its existing policy. If recovery is pending, startup must remain blocked by the bootstrap. Never print that all requested updates completed when a loop ended early.

## Current implementation map

Code graph searches returned no indexed symbols for the current upgrade modules; direct file inspection supplied these references.

| File | Existing responsibility / planned change |
| --- | --- |
| `app/upgrade_cli.py` | `show`, `_selected`, `perform`, `main`, `startup`; route both interactive paths through the shared menu, add explicit `--all`, preview and complete selection execution |
| **New** `app/upgrade_menu.py` | Group/report formatting, size accounting, selection parsing and interactive prompt; no network, install or lock operations |
| `app/updates.py` | `check` report, provider cache/deadline and Python eligibility; preserve discovery behavior and schema |
| `app/upgrade_assets.py` | Existing runtime/asset verification and Python self-replacement guard; share its small interpreter-location predicate with preflight if needed, not a second divergent implementation |
| `upgrade_recovery.py` | Lock-before-import, recovery and fresh-process startup; retain behavior, verify against multi-selection |
| `run.sh`, `run.command`, `run.bat` | Already forward arguments; update help comments only if useful, no duplicated menu logic |
| `tests/test_upgrade_menu.py` | New pure grouping/parsing/preview tests |
| `tests/test_upgrade_cli.py` | Selection, one-check behavior, preflight, execution order and failure summaries |
| `tests/test_upgrade_launchers.py`, `tests/test_upgrade_bootstrap.py` | Native forwarding and fresh-process/recovery behavior |
| `tests/test_upgrade_assets.py`, `tests/test_updates.py` | Existing runtime safety and provider behavior regression checks |
| `docs/upgrades.md`, `README.md`, `README.pt.md`, `README.es.md` | New menu/CLI usage and revised multi-component execution instructions |
| `.github/workflows/tests.yml` | Existing Linux/Windows/macOS Intel/ARM test matrix; add no separate platform implementation |

## Task 1: Shared grouping, parser and size accounting

- [x] Add `tests/test_upgrade_menu.py` with synthetic reports, no real providers. Define `groups(report)` returning a list of `(component_name, available_rows)` in the canonical `COMPONENTS` order. Move that shared tuple into `upgrade_menu.py` and import it into the CLI to avoid circular imports or duplicated ordering.
- [x] Define `parse_choice(value, names)` returning `('select', names)`, `('details', [])` or `('skip', [])`, raising `ValueError` for invalid complete input. Test the contract with actual examples:

```python
self.assertEqual(parse_choice('2,1,2', ['app', 'llama']),
                 ('select', ['app', 'llama']))
self.assertEqual(parse_choice('A', ['app', 'llama']),
                 ('select', ['app', 'llama']))
self.assertEqual(parse_choice('llama', ['app', 'llama']),
                 ('select', ['llama']))
self.assertEqual(parse_choice('', ['app']), ('skip', []))
self.assertEqual(parse_choice('d', ['app']), ('details', []))
for invalid in ('0', '3', '-1', '1-2', 'A,1', 'drivers', '1,,2'):
    with self.subTest(value=invalid), self.assertRaises(ValueError):
        parse_choice(invalid, ['app', 'llama'])
```

- [x] Test grouping three installed llama variants into one entry; mixed available/current/manual variants; multiple archives; empty reports; stable order even if provider completion order varies. Test that grouping never mutates the input report.
- [x] Define `download_size(rows)` returning `(known_bytes, unknown_artifact_count)`. Traverse selected candidates plus `runtime_asset`; count each planned download as the installers currently do (do not invent cross-transaction deduplication). Test known sizes, absent sizes, zero/invalid size treated as unknown, and a CUDA companion.
- [x] Run `python -B -m unittest tests.test_upgrade_menu -v`; confirm failures occur because the new interfaces are absent. Implement the pure helpers, then rerun to green. No provider requests or application changes in these helpers.

## Task 2: Compact menu, details and preview

- [x] Add tests for `choose_components(report, startup=False)` and `show_preview(rows, skipped)` using `redirect_stdout` and patched `input`. `choose_components` returns component names, or an empty list to skip. Keep available row order/numbering fixed for the interaction.
- [x] Cover input sequences `D`, `99`, `2`, and ensure details and an error are shown before returning `['llama']`. Cover empty input, EOF, uppercase/lowercase choices and no available groups. Ensure full reasons for unavailable/manual records appear in details, not a misleading “everything current” summary.
- [x] Implement line-based rendering with ordinary `print`/`input`. Startup labels Enter as start; standalone labels it exit. Print group version summaries only when the group shares identities; otherwise say `multiple installed versions` and list variants in preview/details.
- [x] Preserve the existing full renderer by moving it into the presentation module and importing `show` into `upgrade_cli.py`, so existing callers/tests and JSON behavior remain intact. The menu's `D` calls that renderer with the already fetched report.
- [x] Test exact preview selection: App + CPU/CUDA/Vulkan lists four install rows; mixed archive status lists only eligible downloads and separately names deferred archives. Assert size disclosure and per-row labels; avoid brittle whole-output snapshots.
- [x] Run `python -B -m unittest tests.test_upgrade_menu tests.test_upgrade_cli -v` and fix formatting/compatibility failures before integration.

## Task 3: Integrate startup and explicit `--all`

- [x] Extend CLI tests before modifying dispatch. Add mutually exclusive selection arguments:

```python
selection = p.add_mutually_exclusive_group()
selection.add_argument('--component', choices=COMPONENTS, action='append')
selection.add_argument('--all', action='store_true', dest='all_available')
```

- [x] Test noninteractive `--all --yes` updates only available groups; `--all` without `--yes` fails without prompting or discovery; `--yes` alone still fails; `--all --component app` is a parser error; `--all --baseline SHA` is rejected before discovery.
- [x] Preserve provider scoping: explicit components call `check(..., components=args.component)`; menu/`--all` call `check(..., components=None)`. Selecting numbers or requesting details never calls `check` again. Model discovery may retain its existing app-catalog dependency without selecting an app install.
- [x] Integrate selection from a single report:

```python
if args.component:
    components = list(dict.fromkeys(args.component))
elif args.all_available:
    components = [name for name, rows in groups(result)]
else:
    components = choose_components(result, startup=False)
```

For startup, pass `startup=True` to the same menu after the existing five-second check/cache handling. Skip `perform` for empty selection. Explicit selection continues to use `_selected` so legacy baseline/current/manual behavior is preserved.

- [x] Test startup `A`, numeric selection and legacy names; Enter and EOF make no mutations. Keep the once-per-day cache, five-second discovery limit, opt-out, noninteractive no-network behavior and explicit-check bypass unchanged. Menu loops must not reset the deadline or start additional provider workers.
- [x] Run `python -B -m unittest tests.test_upgrade_menu tests.test_upgrade_cli tests.test_updates -v` to green.

## Task 4: Complete grouped updates and preserve recovery

- [x] Add a regression test where the report starts with App followed by CPU/CUDA/Vulkan. Existing behavior applies only App; the new expected order is CPU, CUDA, Vulkan, App. Assert four apply calls, one confirmation and no extra discovery.
- [x] Add mixed Model/Python/App tests under an external interpreter. Preflight must reject a selected Python path containing `sys.executable` before applying **any** row, including an earlier model. Discovery `available` alone is not sufficient authorization to replace the active interpreter.
- [x] Use stable row ordering before preview and apply:

```python
priority = {'python': 1, 'app': 2}
rows = sorted(rows, key=lambda row: priority.get(row['component'], 0))
```

Share the existing Python-location check with preflight; retain installer verification. Remove the current early-break behavior only with the ordering and preflight tests in place. Reuse `apply_record`, `maintenance_lock`, `ensure_stopped`, transaction journals and rollback commands; do not invent an alternate installer path.

- [x] Test declining confirmation and EOF: zero apply calls. Test failure on the second backend: first transaction remains recorded, later backends/App are not attempted, standalone exits nonzero and the summary identifies partial completion. Do not implicitly roll back earlier successful independent transactions.
- [x] Test pending recovery blocks activation and subsequent normal startup. Test a cleanly rolled-back failure allows startup under existing policy, without claiming all selected updates succeeded. Test full success hands off once to a fresh app process and preserves startup arguments/root paths with spaces.
- [x] Run `python -B -m unittest tests.test_upgrade_cli tests.test_upgrade_assets tests.test_upgrade_transaction tests.test_upgrade_bootstrap -v` to green. No live installation is used.

## Task 5: Native launchers, documentation and acceptance

- [x] Parameterize `test_native_launcher_forwards_upgrade_arguments` over the existing check command, `['--upgrade', '--all', '--yes', '--root', target]`, and repeated component flags. Execute the actual host launcher in its disposable directory using the existing Windows quoting branch. Do not try to execute foreign-platform scripts on Linux and call that native validation.
- [x] Extend bootstrap tests for successful multi-component pre-start selection and error/pending handling; preserve Windows `execv` quoting tests, NUL/non-TTY behavior and external-target semantics.
- [x] Update `docs/upgrades.md` with both menu transcripts, `--all` examples, manual/deferred behavior, download-size caveats, per-row rollback and non-atomic partial-failure handling. Replace the old “no implicit update-all” paragraph with the explicit-approval contract; revise “do App/Python separately” to the tested app-last/external-Python rule. Keep migration/adoption instructions distinct.
- [x] Update the three README upgrade summaries with the same command semantics. Update launcher comment/help text where necessary. This plan remains under the already export-ignored `docs/superpowers/` tree.
- [x] Run focused checks:

```sh
python -B -m unittest tests.test_upgrade_menu tests.test_upgrade_cli tests.test_upgrade_launchers tests.test_upgrade_bootstrap tests.test_upgrade_assets tests.test_upgrade_transaction tests.test_updates -v
python -B -m unittest discover -s tests -q
git diff --check
```

Expected: no failures; existing opt-in native download tests may skip locally. Before merging, require the existing `.github/workflows/tests.yml` matrix, including native launcher tests on Linux, Windows and macOS, and existing native activation/rollback jobs. Do not claim cross-platform execution based only on mocks.

- [x] Exercise a disposable fixture transcript matching the user's report: Enter starts without changes; D shows all records without another check; A previews App + all three installed llama backends; N cancels; Y applies llama variants then App and starts a fresh process. Also exercise no updates, offline/partial providers, unknown sizes, a manual Python runtime, invalid input and interrupted activation. Use stub installers; downloading or replacing the user's actual runtime is outside this UI test.
- [x] Review the diff against the acceptance checklist below. When implementation is requested, create a focused feature branch; commit the tested implementation and documentation when authorized. This planning task does not commit, push, or modify the installed app.

## Acceptance checklist

- [x] Startup requires only Enter to start, or A then Y to apply all eligible updates.
- [x] Numbered selections update precisely the displayed groups; llama variants are never duplicated as anonymous `llama, llama, llama` labels.
- [x] Details and invalid-input retries produce zero additional discovery calls.
- [x] Unknown/manual/unavailable rows remain distinguishable and are never silently installed or labeled current.
- [x] App + llama selection completes all eligible backends and App, rather than silently stopping after App.
- [x] Python cannot replace its own running interpreter, including stale/fabricated available reports.
- [x] All entry points retain checksums, backups, locking, pending-recovery enforcement and component rollback.
- [x] Partial completion is explicit; standalone upgrades never start the app unexpectedly.
- [x] JSON checks and explicit component automation remain compatible; `--all --yes` is the new explicit automation shortcut.
- [ ] Native launcher tests pass across the existing OS/architecture matrix. Linux launcher exercised locally; Windows/macOS and native activation CI remain pending.

## Implementation verification

- Implemented shared selection/preview helpers, CLI/startup integration, app-last ordering, shared Python interpreter guard, and native launcher forwarding tests.
- Updated English, Portuguese and Spanish README upgrade instructions and `docs/upgrades.md`.
- Local commands use `python3` because this environment has no `python` executable.
- Focused tests: 109 passed. Full suite: 969 tests run, OK with 20 opt-in skips (42.103 seconds). The full suite required loopback binding permission for disposable HTTP fixtures.
- Disposable Enter, A/N, and D/invalid/A/Y transcripts: `/tmp/upgrade-menu-demo.txt`. No real installers were invoked.
- Application installs, commits, pushes and merges were not performed.
- Native Windows/macOS matrix and opt-in artifact activation/rollback tests remain CI validation; local execution does not substitute for them.
