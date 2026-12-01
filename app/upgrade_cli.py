"""Explicit upgrade selection and optional, bounded pre-start checks."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from .updates import check
from upgrade_recovery import atomic_json, ensure_stopped, maintenance_lock, pending, recovery_command, rollback, safe_path

from .upgrade_menu import COMPONENTS, choose_components, groups, label, show, show_preview, show_summary, show_unchanged, friendly_label, launcher_commands
from .upgrade_output import UpgradeLog, UpgradeError, current_log, failure_message

ALIASES = {'--upgrade': 'upgrade', '--check-updates': 'check-updates', '--rollback': 'rollback', '--adopt': 'adopt', '--plan-migration': 'plan-migration', '--apply-migration': 'apply-migration'}


def _settings(root):
    settings = {}
    for name in ('config/settings.json', 'config/settings.local.json'):
        path = Path(root) / name
        if path.exists():
            settings.update(json.loads(path.read_text(encoding='utf-8')))
    return settings


def apply_record(root, record, baseline=None):
    if record['component'] == 'app':
        from .upgrade_app import upgrade
        return upgrade(root, record['candidate'], baseline_commit=baseline)
    from .upgrade_assets import upgrade
    return upgrade(root, record)


def _matches_selection(row, choice):
    if row['component'] == choice:
        return True
    return (row['component'] == 'llama' and
            choice == 'llama:' + str((row.get('installed') or {}).get('backend', '')))


def _selected(report, components, baseline):
    rows = [r for r in report['components'] if any(_matches_selection(r, choice) for choice in components)]
    missing = [choice for choice in components if not any(_matches_selection(r, choice) for r in rows)]
    if missing:
        raise ValueError('No inventory for: ' + ', '.join(missing))
    candidates = []
    for row in rows:
        if row['status'] == 'current':
            continue
        adopting = baseline and row['component'] == 'app' and (row.get('candidate') or {}).get('kind') == 'standalone'
        if row['status'] != 'available' and not adopting:
            continue
        candidates.append(row)
    for component in components:
        component_rows = [r for r in rows if _matches_selection(r, component)]
        if not any(r in candidates or r['status'] == 'current' for r in component_rows):
            raise ValueError('%s cannot be upgraded automatically: %s' % (component, component_rows[0]['reason']))
    return candidates


def perform(root, report, components, yes=False, baseline=None, verbose=False):
    if current_log():
        return _perform(root, report, components, yes, baseline)
    with UpgradeLog(root, verbose=verbose) as log:
        try:
            return _perform(root, report, components, yes, baseline)
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            if isinstance(exc, UpgradeError):
                raise
            raise UpgradeError(failure_message(exc)) from exc
        finally:
            log.say('Details saved to: ' + str(log.path))


def _perform(root, report, components, yes=False, baseline=None):
    log = current_log()
    log.write(report)
    log.write('Advice quality evaluation: not run. Each component is a separate transaction.')
    rows = _selected(report, components, baseline)
    skipped = [row for row in report['components'] if any(_matches_selection(row, choice)
               for choice in components)
               and row not in rows]
    if not rows:
        print('No available updates in the selection.')
        show_unchanged(skipped)
        return False
    priority = {'python': 1, 'app': 2}
    rows = sorted(rows, key=lambda row: priority.get(row['component'], 0))
    # Preflight the entire selection before any transaction, including stale reports.
    from .upgrade_assets import ensure_external_python
    for row in rows:
        if row['component'] == 'python':
            ensure_external_python(root, row.get('installed') or {})
    show_preview(rows, skipped)
    if not yes:
        if not sys.stdin.isatty():
            raise ValueError('Noninteractive upgrades require explicit --component or --all, and --yes')
        try:
            while True:
                answer = input('Update now? [Y/n/d for details] ').strip().lower()
                if answer in ('d', 'details'):
                    show(report)
                    continue
                if answer not in ('', 'y', 'yes', 'n', 'no'):
                    print('Press Enter or type y to update, n to cancel, or d for details.')
                    continue
                approved = answer in ('', 'y', 'yes')
                break
        except EOFError:
            approved = False
        if not approved:
            print('No changes made.')
            return False
    start_command, undo_command = launcher_commands(root)
    command_shell = " (PowerShell)" if sys.platform == "win32" else ""
    with maintenance_lock(root, reuse=True):
        if pending(root):
            raise ValueError('Recover the interrupted transaction before upgrading: ' + ', '.join(pending(root)))
        ensure_stopped(root)
        completed = []
        for index, row in enumerate(rows):
            log.say('[%s/%s] Updating %s' % (index + 1, len(rows), friendly_label(row)))
            try:
                with log.capture():
                    transaction = apply_record(root, row, baseline)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt) as exc:
                import traceback
                traceback.print_exc(file=log.stream)
                for done in completed:
                    log.say('Completed: ' + friendly_label(done))
                log.say('Could not update: ' + friendly_label(row))
                for remaining in rows[index + 1:]:
                    log.say('Not attempted: ' + friendly_label(remaining))
                log.say('Earlier completed updates are kept. Use --undo to restore a previous version.')
                if isinstance(exc, KeyboardInterrupt):
                    raise
                raise UpgradeError(failure_message(exc) + ' Details: ' + str(log.path)) from exc
            completed.append(row)
            log.write('%s updated. Rollback: %s' % (label(row), recovery_command(root, transaction)))
            log.say('      Done.')
            # App is last: no further application imports, checks or installs.
    log.say('Update complete. ' + ('The selected update was installed.' if len(rows) == 1
                                   else 'All %s selected updates were installed.' % len(rows)))
    log.say('Previous versions are saved. Undo an update' + command_shell + ':')
    log.say('  ' + undo_command)
    log.say('Start Emergency AI' + command_shell + ':')
    log.say('  ' + start_command)
    return True


def main(argv=None, root=None):
    from .config import ROOT
    root = Path(root or ROOT)
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv:
        argv[0] = ALIASES.get(argv[0], argv[0])
    parser = argparse.ArgumentParser(description='Check, upgrade or recover individual Emergency AI components.')
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('check-updates', help='read-only online inventory and update report')
    p.add_argument('--root', help='explicit target installation')
    p.add_argument('--json', action='store_true')
    p.add_argument('--timeout', type=float, default=30)
    p = sub.add_parser('upgrade', help='select, stage, verify and back up component updates')
    p.add_argument('--root', help='explicit target installation, including an older standalone kit')
    selection = p.add_mutually_exclusive_group()
    selection.add_argument('--component', choices=COMPONENTS, action='append')
    selection.add_argument('--all', action='store_true', dest='all_available', help='select all automatically available updates')
    p.add_argument('--yes', action='store_true')
    p.add_argument('--verbose', action='store_true', help='also display technical diagnostics')
    p.add_argument('--baseline', help='immutable original app commit for legacy standalone baseline verification')
    p = sub.add_parser('rollback', help='offline restoration of a retained transaction')
    p.add_argument('--root', help='explicit target installation')
    p.add_argument('transaction_id')
    p = sub.add_parser('adopt', help='verify existing assets/tools and record provenance without replacing installed files')
    p.add_argument('--root', help='explicit target installation')
    p.add_argument('--component', choices=('model', 'kiwix-data', 'kiwix-tools', 'document-tools'), action='append', required=True)
    p = sub.add_parser('plan-migration', help='preview a pinned-source migration of a legacy standalone kit')
    p.add_argument('--root')
    p.add_argument('--commit', required=True)
    p.add_argument('--output', required=True, help='new review plan file outside the target kit')
    p = sub.add_parser('apply-migration', help='apply an unchanged reviewed migration plan with backups')
    p.add_argument('--root')
    p.add_argument('plan')
    p.add_argument('--yes', action='store_true')
    args = parser.parse_args(argv)
    root = Path(args.root).expanduser().resolve() if args.root else root
    try:
        if not root.is_dir():
            raise ValueError('Target installation directory does not exist')
        if args.command in ('plan-migration', 'apply-migration'):
            from .upgrade_migration import run
            return run(root, args)
        if args.command == 'adopt':
            from .upgrade_inventory import adopt
            with maintenance_lock(root, reuse=True):
                if pending(root):
                    raise ValueError('Recover pending transactions before adopting files')
                if set(args.component) & {'kiwix-tools','document-tools'}:
                    ensure_stopped(root)
                result = adopt(root, args.component)
            print(json.dumps(result, indent=2))
            return 1 if result['unknown'] else 0
        if args.command == 'rollback':
            with maintenance_lock(root, reuse=True):
                ensure_stopped(root)
                rollback(root, args.transaction_id)
            print('Restored ' + args.transaction_id)
            return 0
        if args.command == 'upgrade':
            if args.all_available and args.baseline:
                raise ValueError('--all cannot be combined with --baseline; select app explicitly')
            if not args.component and not args.all_available and (args.yes or not sys.stdin.isatty()):
                raise ValueError('Select components explicitly with --component or --all')
            if not sys.stdin.isatty() and not args.yes:
                raise ValueError('Noninteractive upgrades require explicit --component or --all, and --yes')
        if args.command == 'upgrade':
            return _upgrade_command(root, args)
        with maintenance_lock(root, shared=True, reuse=True):
            result = check(root, timeout=args.timeout, components=None)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            show(result)
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print('Upgrade stopped: ' + str(exc), file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print('Cancelled. If activation was interrupted, the next launch will require recovery.')
        return 1


def _upgrade_command(root, args):
    with UpgradeLog(root, verbose=args.verbose) as log:
        try:
            print('Checking for updates…')
            with log.capture(), maintenance_lock(root, shared=True, reuse=True):
                result = check(root, timeout=30, components=args.component)
            log.write(result)
            if args.component:
                components = list(dict.fromkeys(args.component))
            elif args.all_available:
                components = [name for name, _ in groups(result)]
                if components:
                    show_summary(result)
                else:
                    choose_components(result, root=root)
            else:
                components = choose_components(result, root=root)
            if components:
                perform(root, result, components, yes=args.yes, baseline=args.baseline)
            return 0
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            if isinstance(exc, UpgradeError):
                raise
            raise UpgradeError(failure_message(exc)) from exc
        finally:
            log.say('Details saved to: ' + str(log.path))


def startup(root, settings):
    """Return True if a fresh process is needed. Failed checks never prevent startup."""
    if not sys.stdin.isatty() or not settings.get('check_updates_on_start', True):
        return False
    try:
        cache = safe_path(root, 'runtime/update-check.json')
        if cache.exists() and 0 <= time.time() - cache.stat().st_mtime < 86400:
            return False
        with UpgradeLog(root) as log:
            try:
                print('Checking for updates (up to 5 seconds; offline startup remains available)...')
                with log.capture():
                    result = check(root, timeout=5)
                log.write(result)
                atomic_json(cache, result)
                components = choose_components(result, startup=True, root=root)
                return perform(root, result, components) if components else False
            finally:
                log.say('Details saved to: ' + str(log.path))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, EOFError) as exc:
        print('Update check/upgrade skipped: ' + failure_message(exc))
        if pending(root):
            raise RuntimeError('An interrupted upgrade needs recovery before startup')
        return False
