"""Plain-text upgrade selection and previews; no discovery or installation."""
from collections import Counter
import re

COMPONENTS = ('app', 'model', 'llama', 'python', 'kiwix-tools', 'document-tools', 'kiwix-data', 'drivers')
NAMES = {'app': 'App', 'llama': 'llama.cpp', 'model': 'Model', 'python': 'Python',
         'kiwix-tools': 'Kiwix tools', 'document-tools': 'Document tools', 'kiwix-data': 'Kiwix data', 'drivers': 'Drivers'}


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
    if unknown:
        if known:
            result = 'at least ' + result
        result += (' + ' if result else '') + '%s download size%s unknown' % (unknown, 's' if unknown != 1 else '')
    return result or '0 MB'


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


def show_summary(report):
    counts = Counter(row['status'] for row in report['components'] if row['status'] != 'available')
    print('Other inventory: ' + ('; '.join('%s %s' % (count, status) for status, count in sorted(counts.items())) or 'none') + '.')


def choose_components(report, startup=False):
    choices = groups(report)
    if not choices:
        print('No available updates found.')
        show_summary(report)
        print('Use --check-updates for full details; unknown/unavailable components are not confirmed current.')
        return []
    while True:
        print('Updates available:')
        for number, (name, rows) in enumerate(choices, 1):
            versions = {(_identity(row.get('installed') or {}), (row.get('candidate') or {}).get('identity') or 'unknown') for row in rows}
            version = '%s -> %s' % next(iter(versions)) if len(versions) == 1 else 'multiple installed versions'
            if name == 'app' and len(versions) == 1:
                version = ' -> '.join(str(part)[:7] for part in next(iter(versions)))
            print('  %s. %s  %s; %s' % (number, NAMES[name], version, _size(rows)))
            if name == 'llama':
                print('     ' + ', '.join(('Vulkan' if row['installed'].get('backend') == 'vulkan' else row['installed'].get('backend', 'unknown').upper()) for row in rows))
        show_summary(report)
        print('\nEnter  ' + ('Start now' if startup else 'Exit without updates'))
        print('A      Update all available, then ' + ('start' if startup else 'exit'))
        print('1,2    Update selected items, then ' + ('start' if startup else 'exit'))
        print('D      Show full update details')
        try:
            value = input('Choice [Enter]: ')
            action, selected = parse_choice(value, [name for name, _ in choices])
        except EOFError:
            return []
        except ValueError:
            requested = set(re.split(r'[\s,]+', value.strip().lower()))
            unavailable = requested.intersection(COMPONENTS) - {name for name, _ in choices}
            show_unchanged([row for row in report['components'] if row['component'] in unavailable])
            print('Invalid selection. Enter numbers such as 1,2, A, D, or Enter to skip.')
            continue
        if action == 'details':
            show(report)
        else:
            return selected


def show_preview(rows, skipped):
    print('Selected updates (in installation order):')
    for row in rows:
        print('  %s: %s -> %s; %s' % (label(row), _identity(row.get('installed') or {}),
                                      (row.get('candidate') or {}).get('identity') or 'unknown', _size([row])))
        print('    ' + row['reason'])
    show_unchanged(skipped)
    print('Total download: ' + _size(rows) + ' (decimal MB/GB; staging and backups need additional space).')
    print('Previous files will be retained under runtime/upgrades. Advice quality evaluation: not run.')
    print('Each update has its own rollback; this selection is not one atomic transaction.')


def show_unchanged(rows):
    for row in rows:
        print('Leaving %s unchanged (%s): %s' % (label(row), row['status'], row['reason']))
