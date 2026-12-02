"""Plain-text upgrade selection and previews; no discovery or installation."""
from collections import Counter
import re
import shlex
import sys
from pathlib import Path

COMPONENTS = ('app', 'model', 'llama', 'python', 'kiwix-tools', 'document-tools', 'kiwix-data', 'drivers')
NAMES = {'app': 'Emergency AI application', 'llama': 'AI engine', 'model': 'AI model',
         'python': 'Application runtime', 'kiwix-tools': 'Offline library reader',
         'document-tools': 'Document reader', 'kiwix-data': 'Knowledge libraries', 'drivers': 'Device drivers'}
ENGINE_NAMES = {'cpu': 'CPU', 'cuda': 'NVIDIA', 'vulkan': 'Vulkan', 'metal': 'Apple'}


def groups(report):
    return [(name, rows) for name in COMPONENTS
            if (rows := [row for row in report['components']
                         if row['component'] == name and row['status'] == 'available'])]


def parse_choice(value, names):
    value = value.strip().lower()
    if value in ('', 'q', 'quit'):
        return 'skip', []
    if value in ('d', 'details'):
        return 'details', []
    if value in ('a', 'all'):
        return 'select', list(names)
    if value in ('r', 'recommended'):
        return 'recommended', []
    if any(not part.strip() for part in value.split(',')):
        raise ValueError('Invalid selection')
    selected = set()
    for token in re.split(r'[\s,]+', value):
        if token in names:
            selected.add(token)
        elif token.isascii() and token.isdigit() and 1 <= int(token) <= len(names):
            selected.add(names[int(token) - 1])
        else:
            raise ValueError('Invalid selection')
    return 'select', [name for name in names if name in selected]


def download_size(rows):
    known = unknown = 0
    for row in rows:
        candidate = row.get('candidate') or {}
        artifacts = [candidate]
        if candidate.get('runtime_asset'):
            artifacts.append(candidate['runtime_asset'])
        for artifact in artifacts:
            size = artifact.get('size')
            if type(size) is int and size > 0:
                known += size
            else:
                unknown += 1
    return known, unknown


def _size(rows):
    known, unknown = download_size(rows)
    unit, scale = ('GB', 1_000_000_000) if known >= 1_000_000_000 else ('MB', 1_000_000)
    result = ('%.1f %s' % (known / scale, unit)) if known else ''
    if unknown and known:
        result = 'at least ' + result
    return result if unknown else result or '0 MB'


def _identity(installed):
    return next((installed[key] for key in ('commit', 'revision', 'tag', 'file', 'version', 'asset')
                 if installed.get(key)), 'unknown')


def label(row):
    old = row.get('installed') or {}
    result = row['component']
    backend = old.get('backend')
    if backend:
        result += ' (' + ('Vulkan' if backend == 'vulkan' else backend.upper()) + ')'
    if old.get('platform'):
        result += ' [' + old['platform'] + ']'
    if old.get('path'):
        result += ' — ' + old['path']
    return result


def friendly_label(row):
    name = NAMES.get(row['component'], row['component'])
    old = row.get('installed') or {}
    if row['component'] == 'llama':
        backend = old.get('backend', '')
        name += ' — ' + (ENGINE_NAMES[backend] + ' version' if backend in ENGINE_NAMES else 'installed version')
    if row['component'] == 'kiwix-data':
        archive = old.get('file') or old.get('collection') or old.get('path', '').split('/')[-1]
        if archive:
            name += ' — ' + archive
    return name


def show(report):
    print('Update check: ' + report.get('checked_at', 'unknown time'))
    for row in report['components']:
        old = row.get('installed') or {}
        new = row.get('candidate') or {}
        size = ('; download %s bytes' % new['size']) if new.get('size') and row['status'] == 'available' else ''
        name = row['component']
        if old.get('platform'):
            name += ' [' + old['platform'] + ('/' + old['backend'] if old.get('backend') else '') + ']'
        print('  %s: %s — %s -> %s%s' % (name, row['status'], _identity(old), new.get('identity') or 'unknown', size))
        print('    ' + row['reason'])


def show_summary(report, menu=False):
    counts = Counter(row['status'] for row in report['components'] if row['status'] != 'available')
    if counts.get('current'):
        print('%s %s up to date.' % (counts['current'], 'item is' if counts['current'] == 1 else 'items are'))
    attention = sum(count for status, count in counts.items() if status != 'current')
    if attention:
        print('%s %s a separate check.' % (attention, 'item needs' if attention == 1 else 'items need'))
        if not menu:
            print('Use D for details, or --check-updates.' if sys.stdin.isatty() else 'Use --check-updates for details.')


def recommended_components(choices, root):
    """Keep available components while skipping AI engines this host cannot use."""
    selected = []
    for name, rows in choices:
        if name != 'llama':
            selected.append(name)
            continue
        if root is None:
            raise ValueError('The installation path is needed to select AI engines')
        from .upgrade_assets import _model_runtime
        print('Checking which AI engine this computer can use…')
        _, active_backend = _model_runtime(Path(root))
        for row in rows:
            backend = (row.get('installed') or {}).get('backend')
            if backend in ('cpu', active_backend):
                selected.append('llama:' + backend)
    return list(dict.fromkeys(selected))


def choose_components(report, startup=False, root=None):
    choices = groups(report)
    if not choices:
        print('No available updates found.')
        show_summary(report)
        print('Use --check-updates for full details; unknown/unavailable components are not confirmed current.')
        return []
    while True:
        print('Updates available:')
        show_summary(report, menu=True)
        print('\nChoose what to do:')
        print('  [Enter] ' + ('Start Emergency AI without updating' if startup else 'Exit without updating'))
        for number, (name, rows) in enumerate(choices, 1):
            title = 'FULL AI engine' if name == 'llama' else NAMES[name]
            size = _size(rows) or 'download size isn’t available yet'
            option = '  [%s] Update %s — %s' % (number, title, size)
            if name == 'llama':
                variants = ', '.join(dict.fromkeys(
                    ENGINE_NAMES.get((row.get('installed') or {}).get('backend'), 'installed')
                    for row in rows))
                option += ' (includes ' + variants + ')'
            print(option)
        print('  [R] Update recommended versions only (skip unused AI engines)')
        print('  [A] Update all available')
        print('  [D] Show full update details')
        try:
            default = 'start' if startup else 'exit'
            prompt = 'Choice (you can combine numbers, such as 1,2) [Enter = ' + default + ' without updating]: '
            value = input(prompt)
            action, selected = parse_choice(value, [name for name, _ in choices])
        except EOFError:
            return []
        except ValueError:
            requested = set(re.split(r'[\s,]+', value.strip().lower()))
            unavailable = requested.intersection(COMPONENTS) - {name for name, _ in choices}
            show({'components': [row for row in report['components'] if row['component'] in unavailable]})
            print('Invalid selection. Enter a number, 1,2, R, A, or D; press Enter to skip updates.')
            continue
        if action == 'details':
            show(report)
        elif action == 'recommended':
            selected = recommended_components(choices, root)
            if not selected:
                print('No recommended updates for this computer. Choose A to include every AI engine version.')
                continue
            return selected
        elif action == 'skip':
            print('Starting without updates…' if startup else 'Exiting without updates.')
            return []
        else:
            return selected


def show_preview(rows, skipped):
    print('Updates ready:')
    for row in rows:
        size = _size([row])
        print('  • ' + friendly_label(row) + (' — ' + size if size else ''))
    if any(row['component'] == 'llama' for row in rows):
        print('These are alternative versions of the software that runs the AI.')
        print('Graphics-card versions can make responses faster.')
    show_unchanged(skipped)
    known, unknown = download_size(rows)
    if unknown and not known:
        print('Download size isn’t available yet.')
    else:
        summary = 'Download: ' + _size(rows)
        if unknown:
            unknown_rows = [row for row in rows if download_size([row])[1]]
            explanation = ('The application’s download size isn’t available yet.'
                           if all(row['component'] == 'app' for row in unknown_rows)
                           else 'Some download sizes aren’t available yet.')
            summary += '. ' + explanation
        print(summary)
    versions = 'version' if len(rows) == 1 else 'versions'
    print('Your current %s will be saved so you can undo the update.' % versions)


def show_unchanged(rows):
    for row in rows:
        status = row['status']
        reason = {'current': 'already up to date', 'manual': 'needs a manual check',
                  'unknown': 'version has not been verified', 'unavailable': 'could not check for updates',
                  'blocked': 'needs attention before updating'}.get(status, 'needs a separate check')
        print('Keeping %s: %s.' % (friendly_label(row), reason))


def launcher_commands(root):
    """Commands target the updated installation, even when an external updater ran."""
    root = Path(root).resolve()
    if sys.platform == 'win32':
        start = "& '" + str(root / 'run.bat').replace("'", "''") + "'"
    else:
        launcher = 'run.command' if sys.platform == 'darwin' else 'run.sh'
        start = 'sh ' + shlex.quote(str(root / launcher))
    return start, start + ' --undo'
