# Updating an existing Emergency AI kit

Use the upgrade commands for maintenance. First-time setup (`prepare`) chooses or repairs downloads; it is not the application upgrade procedure.

## Check and choose

On Linux/macOS use `./run.sh`; on Windows replace it with `.\run.bat`. Direct Python equivalents work too: `python3 emergency.py upgrade --component app`.

```sh
./run.sh --check-updates
./run.sh --check-updates --json
./run.sh --upgrade
./run.sh --upgrade --all
./run.sh --upgrade --all --yes
./run.sh --upgrade --all --verbose
./run.sh --undo
./run.sh --upgrade --component app
./run.sh --upgrade --component model
./run.sh --upgrade --component llama
python3 emergency.py upgrade --component python
./run.sh --upgrade --component kiwix-tools
./run.sh --upgrade --component document-tools
./run.sh --upgrade --component kiwix-data
```

The Python-runtime example requires `python3` to be outside the kit; see the Python procedure below before applying it. On Windows, single-line commands avoid shell-specific continuation syntax:

```powershell
.\run.bat --check-updates
.\run.bat --upgrade --component app
.\run.bat --rollback TRANSACTION_ID
py -3 "C:\Emergency\runtime\upgrades\TRANSACTION_ID\recover.py" --root "C:\Emergency" --rollback TRANSACTION_ID
```

An ordinary interactive launch checks at most once per day, with a five-second total discovery deadline. Enter starts immediately. Offline checks and unavailable providers do not prevent startup. Checks contact metadata providers; they do not download model weights or archives. Noninteractive startup and `ask`, `chat`, `search`, and `status` do not check online.

Use `./run.sh --no-update-check` to skip a startup check. To disable it persistently, add `"check_updates_on_start": false` to `config/settings.local.json`, preserving the other settings.

The report distinguishes **current**, **available**, **unknown**, **unavailable**, **blocked**, and **manual**. “Current” compares recorded versions; it is not a full disk-integrity or clinical-quality assessment. An offline provider is never reported as current. A custom component is never replaced merely because its filename resembles a known download.

When updates are available, startup puts the updates and actions in one menu instead of listing them separately. For example:

```text
Updates available:
13 items are up to date.
2 items need a separate check.

Choose what to do:
  [Enter] Start Emergency AI without updating
  [1] Update Emergency AI application — download size isn’t available yet
  [2] Update FULL AI engine — 292.6 MB (includes CPU, NVIDIA, Vulkan)
  [R] Update recommended versions only (skip unused AI engines)
  [A] Update all available
  [D] Show full update details
Choice (you can combine numbers, such as 1,2) [Enter = start without updating]:
```

Use **A**, then **Enter** at confirmation, to apply all automatically available updates. **R** includes available updates but selects only the AI engine this computer can use and the CPU fallback; it skips other AI engine versions. The confirmation preview lists the exact versions and download size before anything changes. At the initial selection menu, Enter starts the app without updates and prints “Starting without updates…”. Numbers such as `1,2` or `1 2` select groups; exact component names such as `app,llama` still work. A FULL AI engine choice includes every installed backend with an available update; a Kiwix-data group includes every eligible archive. Current or manual peers are left unchanged. **D** shows the full report and returns to the same menu without another online check. Invalid input prompts again. At the initial selection menu, Enter, **Q**, or end-of-input skips updates.

Standalone `./run.sh --upgrade` uses the same menu. Its default exits without updating:

```text
  [Enter] Exit without updating
Choice (you can combine numbers, such as 1,2) [Enter = exit without updating]:
```

When nothing is available, the command prints a compact status summary and exits. Use `--check-updates` for full reasons. Unknown, unavailable, blocked and manual records are not treated as current.

The confirmation prompt is `Update now? [Y/n/d for details]`: Enter or **Y** approves, **N** cancels, and **D** shows details before asking again. Invalid replies ask again; end-of-input or Ctrl+C cancels. Enter at the initial selection menu still starts the app or exits without updates. Automated use still requires explicit `--yes`.

The default preview uses friendly names, lists selected engine versions or libraries, and shows download totals and backup information before confirmation. **D** also works at the confirmation prompt, including with `--all` or explicit `--component` flags; it shows the already fetched details without another online check. Totals use decimal MB/GB and include CUDA companion packages; missing sizes are explained once below the selection (for example, “Download size isn’t available yet”). Mixed selections show a minimum total and identify the missing application size when applicable. The preview explains that current versions are saved so the update can be undone; disk-space warnings are reserved for an actual failed space check. Download totals are not estimates of total disk space required. Stop the app and its local engines before applying changes. The updater does not terminate processes.

`--upgrade --all` selects only available updates and still asks for confirmation. Automated use requires explicit selection and approval: `--upgrade --all --yes` or repeated `--component` flags with `--yes`. `--all` cannot be combined with `--component` or legacy `--baseline`. Manual updates, adoption and legacy migration remain separate procedures. Updates are never applied simply because the startup check found them.

Selected assets/tools/data run first, eligible Python runtimes next, and the app last. Python can update only when the command runs under an interpreter outside every selected Python installation; the whole selection is checked before any update begins. The launcher's bundled interpreter therefore remains manual: use the separate system-Python procedure below. After an app update, startup launches a fresh process; standalone maintenance exits. New candidates offered by the updated app/catalog wait for the next check.

If a later update fails, the output identifies completed, failed and not-attempted rows. Earlier completed updates remain applied, with recovery commands saved in the log. A cleanly rolled-back failure can still allow ordinary startup; an interrupted transaction requiring recovery blocks it.


The engine labels describe software: **CPU version**, **NVIDIA version**, **Vulkan version**, or **Apple version**. These are alternatives for running the same AI model; graphics-card versions can make responses faster. The updater does not download processors or replace hardware drivers.

During an update, short messages show the real stage: downloading, checking the download, unpacking, testing, and installing. No progress percentage or completion time is invented. NVIDIA companion packages are labeled as required NVIDIA support files. The downloaded AI engine is checked for integrity and whether its program starts. After installation, the engine is checked once with the installed model. If that check fails, the transaction restores the previous version. The model test uses one predefined turn, closed terminal input and a two-minute timeout. The limit is explained once per run; tests report measured elapsed seconds every 15 seconds and when they finish or stop. They never require a chat reply. A stalled or failed test stops the update; it does not count as success.

Each pre-start online check and `--upgrade` run writes a unique diagnostic file in `runtime/upgrade-logs/`, including cancelled selections and failures. The final line gives its path. Versions, archive names, checksums from the report, provenance, command arguments, download/probe output, errors and exact retained recovery commands are saved there. `--upgrade --verbose` also displays technical diagnostics; captured probe output appears when the probe exits. `--check-updates` remains the detailed read-only report and `--check-updates --json` keeps its machine-readable format. Logs are retained until you remove them; they may contain local paths and component metadata, so review them before sharing. They do not contain chat history or private document contents.

A successful update prints copyable start and undo commands for the target installation, including paths with spaces. Windows commands are labeled for PowerShell; Linux and macOS commands use `sh`. A successful update reports which selected items completed. It does not certify medical answer quality. The log records that answer-quality evaluation was not run. Model and library files are only replaced when those components were selected; application or engine updates preserve them.

Each available artifact is a separate transaction. Model/runtime checks use the currently installed counterpart; jointly incompatible changes need a manual staged migration. Selecting several categories does not create one atomic group. Unknown/custom artifacts are listed as unchanged while verified peers can update. Temporary-space checks run during staging/activation; the displayed download size is not the full space requirement.

## Backups and recovery

Each applied component receives a transaction ID. Files, checksums, permissions, before/after inventory and a journal are retained in `runtime/upgrades/ID/`. These backups are outside the active model, knowledge and ZIM folders. Keep this folder when copying your kit. No automatic backup cleanup runs.

Allow space for the download, extraction, old files, retained new files and activation copies. Large-model and ZIM upgrades can need several times the artifact size temporarily. If space is insufficient, the upgrade stops; it does not delete old data to make room.

For a numbered list of saved updates, run:

```sh
./run.sh --undo
```

Choose a backup and confirm restoration. The menu labels the program and engine variant, lists the newest backups first, and includes interrupted updates that need recovery. The displayed date is when the backup journal was last updated. Undo newer updates first. If other interrupted updates remain, the result says recovery is still needed. The menu works offline without importing the application, even when application files are broken.

For explicit recovery or scripts:

```sh
./run.sh --undo TRANSACTION_ID --yes
./run.sh --rollback TRANSACTION_ID
```

Windows uses `.\run.bat --undo`; macOS also supports `./run.command --undo`. Noninteractive `--undo` requires both an explicit ID and `--yes`; it never selects a backup automatically. The existing `--rollback ID` command retains its behavior. Undo actions also save a diagnostic log.

Rollback works offline, requires affected services stopped, and refuses to overwrite subsequent file edits. Roll back dependent updates in reverse order. After an interruption the launcher refuses to import a partially updated application and identifies the transaction needing recovery.

If application files or the top-level recovery script are damaged, use the independent helper saved with the transaction and an intact Python interpreter:

```sh
python3 runtime/upgrades/TRANSACTION_ID/recover.py \
  --root /absolute/path/to/kit --rollback TRANSACTION_ID
```

On Windows use an intact system Python (`py -3`) or an intact retained portable interpreter. Do not rely on a broken interpreter to repair itself. The helper needs only Python's standard library. Keep a separate copy of the entire working kit before host/OS maintenance or manually updating components.

## Application: Git checkout

The checker follows the checkout's configured GitHub upstream branch and resolves its candidate to a commit before activation. Official standalone builds follow `skanga/Emergency-AI` main; these are branch builds, not certified releases.

1. Save or commit your local source changes. Review `git status`; do not use reset/clean to discard them.
2. Run `./run.sh --check-updates`, then `./run.sh --upgrade --component app`.
3. The updater stages the candidate, checks source syntax/configs, and allows only a fast-forward. Diverged branches and file collisions require manual resolution. Ignored personal files are protected too.
4. The transaction retains the prior commit/ref, changed files, permissions and Git index for offline recovery. It does not stash your changes.
5. Start a fresh process and verify guides, model and libraries. Use the displayed transaction ID to roll back if needed.

Non-GitHub remotes and detached/unknown upstreams receive a manual status. Use your normal repository review workflow for those configurations.

## Application: standalone folder

Standalone upgrades update only files owned by the recorded application manifest. Personal guides, local settings, model weights, archives and unrelated files remain in place. Locally edited or deleted bundled guides block automatic replacement instead of being erased. Obsolete owned files are removed only after their existing content matches the baseline and a backup exists.

### Routine updates after migration

Once the installation records an app baseline and includes the upgrade launcher, run maintenance from that installation. Stop the app and engines first:

```sh
cd /path/to/existing-kit
./run.sh --check-updates
./run.sh --upgrade --component app
./run.sh
```

No `--baseline`, new migration, or first-time setup is needed. If the app is already current, the updater leaves it unchanged. Keep the transaction ID and validate startup, guides, search, model and libraries before accepting the update. Use the [backup and recovery procedure](#backups-and-recovery) if validation fails.

### Legacy installation without an app baseline

Older installations may lack `runtime/installation.json`, or have component provenance without an `app` baseline. A pristine legacy source tree can establish ownership using the **actual original source commit**:

```sh
python3 /path/to/new-updater/emergency.py upgrade \
  --root /path/to/existing-kit --component app \
  --baseline ORIGINAL_40_CHARACTER_COMMIT
```

The updater downloads that immutable baseline and checks its owned files against the installation. A mismatch stops the update. Do not substitute today's commit or assume a modified installation is pristine. Keep your whole-folder backup and reconcile modified files first. The preceding review installation was based on `ff7055b085851c6543adac2511d0259d2affe488`; use that only if it is the version you actually installed.

### Sparse or modified legacy installations

Use a separately checked-out updater that contains these commands. Choose a reviewed, published 40-character source commit. This procedure normalizes source ownership; it does not pretend that existing local configuration or knowledge matches that commit.

```sh
python3 /path/to/new-updater/emergency.py --plan-migration \
  --root /path/to/existing-kit \
  --commit REVIEWED_40_CHARACTER_COMMIT \
  --output /path/outside-kit/emergency-migration-plan.json

python3 /path/to/new-updater/emergency.py --apply-migration \
  /path/outside-kit/emergency-migration-plan.json \
  --root /path/to/existing-kit --yes
```

Review the plan's replacement/addition list before applying it. Omit `--yes` for interactive confirmation. Preview writes a new plan outside the target kit and does not replace installed files. Apply fetches exactly the pinned source again, compares the complete plan against current contents and permissions, and refuses stale plans. Git installations and already-owned application baselines use their normal upgrade procedures instead.

Existing files under `config/` and `knowledge/` stay locally owned, including bundled guides and catalogs. Future application upgrades **do not update these preserved files**; reconcile new defaults, catalogs and bundled-guide revisions separately with your local versions. Candidate source paths outside these folders are added or replaced only as listed; unrelated local files remain untouched. Model weights, ZIM archives, indexes and runtime binaries are outside application ownership.

Apply records the source-owned hashes and preserved paths in `runtime/installation.json`, retaining existing component provenance. It backs up every replaced file and the prior manifest, then verifies application CLI startup. Test the UI and local guides afterward; CLI startup is not an advice-quality evaluation. Failure rolls the transaction back. The success message prints an absolute command using the transaction's retained `recover.py` and explicit target `--root`, so offline rollback works even if the installed launcher predates upgrade support.

Once upgraded, the manifest records ownership and commit identity; later updates do not need `--baseline`. For an installation older than these commands, keep the new updater in a **separate folder** and point it at the old installation. Do not overlay updater files first: that would invalidate the old baseline.

```sh
python3 /path/to/new-updater/emergency.py upgrade \
  --root /path/to/existing-kit --component app \
  --baseline ORIGINAL_40_CHARACTER_COMMIT
```

The external updater stages the candidate and upgrades the target under its maintenance lock. Its `--root` option also works for checks, adoption and rollback. Keep a whole-folder backup first. Do not rerun the empty-directory installer into an existing kit.

## Models

For an older downloaded model, establish provenance once:

```sh
./run.sh --adopt --component model
./run.sh --check-updates
./run.sh --upgrade --component model
```

Adoption hashes the installed weights against the local pinned catalog and records only verified matches. It does not download replacement weights. Unknown/custom weights remain usable but require a separately reviewed model-selection procedure.

Routine updates keep the model ID, filename/quantization and explicit sampler settings. Downloaded weights must match the pinned revision, byte count and SHA-256. The updater checks GGUF and performs bounded generation with a managed llama CLI before and after activation. A failed check restores previous files. Keep sufficient RAM free; successful one-token generation does not establish performance or advice quality at your full context length.

Changing model family, size or quantization is a separate decision. Keep the old model and settings, select the candidate explicitly, compare the same saved evaluation prompts, and return to the old selection if results worsen. The updater does not silently switch to a larger model.

## llama.cpp, CUDA libraries and other managed runtimes

`--component llama` compares matching backend/platform releases. CUDA companion libraries are paired with their engine release and kept beside that engine. Runtime updates require publisher SHA-256 and exact size; unavailable checksums produce a manual status. The tool does not weaken verification automatically. Version and selected-model generation checks run before and after activation; a guide-only kit reports the model check as not run.

Llama archive links to files inside the archive are materialized as regular files. Existing internal library file links are backed up and restored with their original targets; directory links and escaping archive paths remain blocked. Each backend has a separate transaction. To undo a multi-backend upgrade, roll back its transactions in reverse application order.

Existing numbered llama.cpp installations (`bNNNNN`) follow that numbered build stream. GitHub marks these builds as prereleases; the report displays that fact. Drafts and unrelated experimental prerelease names are excluded.

`--component python` checks the installed Python minor version and platform. Apply it using a separate interpreter, for example `python3 emergency.py upgrade --component python` when `python3` is outside the kit. The updater refuses to replace the interpreter running the command. Internal file symlinks are now supported: backups retain their exact targets, while the new distribution is materialized as regular files. Broken links, escaping links and directory links still require manual repair. The staged and installed interpreters must pass SSL/SQLite checks and import the application through its CLI. Python upgrades replace the managed runtime tree, so user-added packages or scripts inside that tree must be separately preserved and reconciled; they are not automatically migrated. The tested installation contained only the bundled pip package.

`--component kiwix-tools` compares the official platform listing with the reviewed catalog shipped with the updater (`config/runtime-tools.json`). Reviewed size/SHA-256 pins cover Linux x86_64 and ARM64 plus macOS Intel and Apple Silicon at 3.8.2, and Windows x86_64 at 3.8.1. Windows ARM64 remains manual; an x86_64 package is not silently selected for it. The publisher supplies MD5, not SHA-256 or a signature; the updater uses the project SHA-256 pin and labels that provenance explicitly. A newer unreviewed release or unsupported platform remains manual until its artifact is reviewed and pinned. New candidates must open and read every installed ZIM before and after activation. Archives and indexes are not replaced by a tool upgrade.

`--component document-tools` uses the reviewed catalog shipped with the updater and preserves the full distribution, including licenses. Status refers to the current reviewed catalog version, not a claim about the latest upstream release. Version queries and actual PDF extraction must pass. Existing document indexes require a reviewed extractor/index migration before any newer tool is activated; unchanged-version adoption does not alter indexes. Reviewed Xpdf 4.06 packages cover Linux x86_64, Windows x86_64, and macOS Intel/Apple Silicon. Linux ARM64 and Windows ARM64 remain manual. Foreign-platform binaries remain unsupported for execution checks.

### Verify existing external tools

Stop the app and engines, then use the external updater for an older installation:

```sh
python3 /path/to/new-updater/emergency.py --adopt --root /path/to/existing-kit \
  --component kiwix-tools --component document-tools
```

For an installation already containing these commands, run `./run.sh --adopt --component kiwix-tools --component document-tools` from its own directory instead.

This downloads reference distributions for verification, checks every installed distribution file and rejects modified/extra files. Only the provenance manifest is changed; no tool, archive or index is replaced. Keep the returned transaction ID for offline rollback with the external updater or retained recovery helper. Later updates recheck recorded installed-file hashes before replacement.

On WSL, a Kiwix health probe may hit the same loopback-address rejection as normal startup. Only that exact error on WSL triggers the existing IPv4 fallback, with an explicit notice that the temporary server may be reachable from the network. Every probe server is stopped afterward.

## Host drivers and operating system software

Drivers remain host-managed. The upgrade tool never runs sudo, package-manager commands, driver installers or reboots. Updating bundled CUDA libraries does not update the NVIDIA driver.

Before changing a host driver, record the GPU, driver version, OS/kernel and currently working llama backend; retain the previous installer/package and a working system backup. Check the candidate runtime's requirements against the vendor's supported driver/platform combinations. See [NVIDIA CUDA compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/latest/index.html).

- **Windows:** use Windows Update or the hardware vendor's supported installer. After restarting, test the same model/backend. If it fails, use Device Manager's **Roll Back Driver** when available, or reinstall the retained vendor version. [Microsoft driver update and rollback instructions](https://support.microsoft.com/en-gb/windows/update-drivers-through-device-manager-in-windows-ec62f46c-ff14-c91d-eead-d7126dc1f7b6).
- **Linux:** use the distribution's supported driver/package procedure. Keep the previous packages/kernel and the distribution's recovery instructions before upgrading; rollback commands differ by distribution. Test the GPU runtime after any required reboot, then restore the prior driver/kernel through that same package system if needed.
- **macOS:** manage system graphics software through supported macOS updates. Make a [Time Machine backup](https://support.apple.com/en-us/104984) before an OS change and retain Apple's recovery procedure. The app cannot undo an OS upgrade.

CPU mode can help diagnose a GPU regression, but is not proof that the GPU update succeeded.

## Kiwix data and indexes

```sh
./run.sh --adopt --component kiwix-data
./run.sh --upgrade --component kiwix-data
```

Adoption checks each archive against metadata for its **exact installed edition**, including size, SHA-256 and embedded ZIM checksum. If old metadata is no longer available, that archive stays unknown. Newer-edition metadata cannot authenticate an older file. Fixed historical snapshots are not automatically refreshed.

Updates match collection, language and variant. The verified replacement is installed transactionally and its matched predecessor is moved out of the served folder into the retained backup. Custom archives are untouched. Rollback restores the previous archive and provenance. For an externally managed Kiwix server, use that server's separate library activation procedure.

Automatic archive activation requires a managed Kiwix server for a bounded catalog and main-entry read before and after replacement. Edition-scoped source policies or existing document indexes require the staged migration below. These operational reads do not establish equivalent topic coverage across editions.

PDF/document collections with indexes require a manual staged migration: preserve the old ZIM, entire index directory, extractor and source-policy configuration; build a candidate index in a separate copy of the kit; check representative pages, citations, selection and reviewed precedence rules; then activate the archive/index/policies together with the app stopped. Keep the old set together for rollback. Ordinary archive upgrade does not claim to perform this migration.

## Verification after any change

Start the app, open local guides, verify the selected model and archive editions, and ask representative questions. Record the component identities with the results. Run the existing manual retrieval checks and saved emergency-advice replay when available. Run the [versioned answer-quality evaluation](../tests/evals/emergency_advice/README.md) from a Git checkout; it is excluded from installation archives. Transaction journals explicitly record **advice_evaluation: not_run** until a separate evaluation is performed.

Successful downloads, checksums, startup and one-token generation establish operational checks only. They do not establish that emergency answers improved. Keep the previous state until you have compared usefulness, withholding, source applicability, citations and action conditions.

## Cross-platform regression checks

The ordinary suite runs on native Ubuntu x86_64, Windows x86_64 and Apple Silicon macOS under Python 3.11 and 3.14, plus Ubuntu ARM64 and Intel macOS under 3.11 and Windows ARM64 under 3.14. macOS ARM uses the pinned `macos-15` runner image; `macos-15-intel` covers Intel. Python 3.8 and 3.10 also run startup, status and offline-search compatibility checks. The suite covers transaction interruption and rollback, read-only files, shared/exclusive maintenance locks, paths with spaces, Windows restart quoting, Git CRLF/filter conversions, platform selection and preservation of user data. POSIX execute-bit checks run on POSIX; Windows read-only attributes are tested separately. Every `tests/test_*.js` browser script is discovered and run on each main CI platform.

The native integration tests download verified artifacts into disposable temporary installations. They exercise capability checks, adoption, activation and exact offline rollback; they never target the installed kit. Enable them with `EMERGENCY_NATIVE_TOOL_TESTS=1` and run `python -m unittest tests.test_native_tool_upgrades tests.test_native_runtime_upgrades -v`. On PowerShell set `$env:EMERGENCY_NATIVE_TOOL_TESTS='1'` first; on Command Prompt use `set EMERGENCY_NATIVE_TOOL_TESTS=1`.

The runtime tests use test-only pinned publisher metadata for llama b12751 and Python 20261124, so CI does not consume GitHub metadata API quota or silently change its test releases. Windows ARM64 has reviewed CPU llama and Python 3.12 pins and runs these native tests; Kiwix and document-tool packages without reviewed Windows ARM64 artifacts remain manual. Artifact downloads still require HTTPS and the recorded size/SHA-256. These tests reinstall the same selected distribution, forcing primary executable replacement through a read-only attribute change and checking complete byte/permission restoration. They do not establish compatibility with every historical release, GPU driver, local model or archive. See the repository’s [Tests workflow](https://github.com/skanga/Emergency-AI/actions/workflows/tests.yml) for native execution results. Xpdf remains the production PDF extractor; experimental extraction/layout validation is not enabled.

The separate [Native model upgrade workflow](https://github.com/skanga/Emergency-AI/actions/workflows/native-model.yml) runs weekly on Linux x86_64 and can be started manually for Linux ARM64, Windows x86_64/ARM64 and macOS ARM64/Intel. It uses pinned llama b12751 and b12887 CPU builds plus the catalog's verified LFM3 GGUF. It loads the model with the old binary, upgrades through the production transaction, checks the installed binary and model, then rolls back and loads the model again. Its artifact contains the test log and JSON with build and model hashes. This is an operational test, not an emergency-advice quality evaluation.

For an accelerator or a host-driver change, run the hardware smoke test on the machine in question from a Git checkout. For example:

```sh
python -B tests/manual/platform_smoke.py --root /path/to/Emergency --model your-model.gguf --backend cuda --output /path/to/evidence-after.json
```

Use `cpu`, `cuda`, `vulkan` or `metal` as the backend. Run it before and after a manual driver update and keep both JSON files. The test records the installed engine and model hashes, host and driver details when available, the device probe, the backend actually selected, health and a bounded one-token generation. A fallback to another backend fails the test. Run on real WSL2/NVIDIA, native Windows/NVIDIA, Vulkan and Apple Silicon/Metal hosts before claiming those combinations work. An unavailable runner or machine is **missing evidence**, not a pass; a cancelled job before its first step is a runner-allocation problem, not a test failure. Host driver installation and rollback remain host-managed.

For each release candidate, record the result of each gate rather than assuming a configured workflow passed:

| Platform | Unit/browser + rollback | Native artifact | Real model upgrade | Accelerator/driver smoke |
| --- | --- | --- | --- | --- |
| Linux x86_64 | CI result | CI result | Scheduled workflow result | Manual CPU/CUDA/Vulkan result |
| Linux ARM64 | CI result | CI result | Manual workflow result | Manual CPU/Vulkan result |
| Windows x86_64 | CI result | CI result | Manual workflow result | Manual CPU/CUDA/Vulkan result |
| Windows ARM64 | CI result | CI result for llama/Python; other tools manual | Manual workflow result | Manual CPU/available backend result |
| macOS ARM64 | CI result | CI result | Manual workflow result | Manual CPU/Metal result |
| macOS Intel | CI result | CI result | Manual workflow result | Manual CPU result |

Replace each “result” with `pass`, `manual pass`, `missing` or `unsupported`, and link the corresponding CI run or saved JSON. Release claims cover only rows with evidence. Advice quality evaluation remains separate.
