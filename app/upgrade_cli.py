"""Explicit upgrade selection and optional, bounded pre-start checks."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from .updates import check
from upgrade_recovery import atomic_json, ensure_stopped, maintenance_lock, pending, recovery_command, rollback, safe_path

from .upgrade_menu import COMPONENTS, choose_components, groups, label, show, show_preview, show_summary, show_unchanged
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


def _selected(report, components, baseline):
    rows = [r for r in report['components'] if r['component'] in components]
    found = {r['component'] for r in rows}
    if found != set(components):
        raise ValueError('No inventory for: ' + ', '.join(set(components) - found))
    candidates = []
    for row in rows:
        if row['status'] == 'current':
            continue
        adopting = baseline and row['component'] == 'app' and (row.get('candidate') or {}).get('kind') == 'standalone'
        if row['status'] != 'available' and not adopting:
            continue
        candidates.append(row)
    for component in components:
        component_rows = [r for r in rows if r['component'] == component]
        if not any(r in candidates or r['status'] == 'current' for r in component_rows):
            raise ValueError('%s cannot be upgraded automatically: %s' % (component, component_rows[0]['reason']))
    return candidates


def perform(root, report, components, yes=False, baseline=None):
    rows = _selected(report, components, baseline)
    skipped = [row for row in report['components'] if row['component'] in components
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
            approved = input('Download, verify and apply these updates? [y/N] ').strip().lower() in ('y', 'yes')
        except EOFError:
            approved = False
        if not approved:
            print('No changes made.')
            return False
    with maintenance_lock(root, reuse=True):
        if pending(root):
            raise ValueError('Recover the interrupted transaction before upgrading: ' + ', '.join(pending(root)))
        ensure_stopped(root)
        completed = []
        for index, row in enumerate(rows):
            try:
                transaction = apply_record(root, row, baseline)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyboardInterrupt):
                for done in completed:
                    print('Completed: ' + label(done))
                print('Failed: ' + label(row))
                for remaining in rows[index + 1:]:
                    print('Not attempted: ' + label(remaining))
                raise
            completed.append(row)
            print('%s updated. Rollback: %s' % (label(row), recovery_command(root, transaction)))
            # App is last: no further application imports, checks or installs.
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
        with maintenance_lock(root, shared=True, reuse=True):
            result = check(root, timeout=args.timeout if args.command == 'check-updates' else 30,
                           components=args.component if args.command == 'upgrade' else None)
        if args.command == 'check-updates':
            if args.json:
                print(json.dumps(result, indent=2))
            else:
                show(result)
            return 0
        if args.component:
            components = list(dict.fromkeys(args.component))
        elif args.all_available:
            components = [name for name, _ in groups(result)]
            if components:
                show_summary(result)
            else:
                choose_components(result)
        else:
            components = choose_components(result)
        if components:
            perform(root, result, components, yes=args.yes, baseline=args.baseline)
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        print('Upgrade stopped: ' + str(exc), file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print('Cancelled. If activation was interrupted, the next launch will require recovery.')
        return 1


def startup(root, settings):
    """Return True if a fresh process is needed. Failed checks never prevent startup."""
    if not sys.stdin.isatty() or not settings.get('check_updates_on_start', True):
        return False
    try:
        cache = safe_path(root, 'runtime/update-check.json')
        if cache.exists() and 0 <= time.time() - cache.stat().st_mtime < 86400:
            return False
        print('Checking for updates (up to 5 seconds; offline startup remains available)...')
        result = check(root, timeout=5)
        atomic_json(cache, result)
        components = choose_components(result, startup=True)
        return perform(root, result, components) if components else False
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, EOFError) as exc:
        print('Update check/upgrade skipped: %s' % exc)
        if pending(root):
            raise RuntimeError('An interrupted upgrade needs recovery before startup')
        return False
