"""Per-upgrade diagnostics and quiet child processes, separate from user progress."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import subprocess
import sys
import traceback
import uuid

from upgrade_recovery import safe_path

_ACTIVE = ContextVar('upgrade_log', default=None)


class _Tee:
    def __init__(self, log, console):
        self.log, self.console = log, console

    def write(self, text):
        self.log.write(text)
        self.console.write(text)
        return len(text)

    def flush(self):
        self.log.flush()
        self.console.flush()


class UpgradeLog:
    def __init__(self, root, verbose=False):
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        self.path = safe_path(root, 'runtime/upgrade-logs/' + stamp + '-' + uuid.uuid4().hex[:8] + '.log')
        self.verbose = verbose
        self.console = sys.stdout

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.stream = self.path.open('x', encoding='utf-8', buffering=1)
        self.token = _ACTIVE.set(self)
        try:
            self.write('Upgrade diagnostics (UTC): ' + datetime.now(timezone.utc).isoformat())
        except BaseException:
            _ACTIVE.reset(self.token)
            self.stream.close()
            raise
        return self

    def __exit__(self, kind, error, tb):
        try:
            if error:
                traceback.print_exception(kind, error, tb, file=self.stream)
        finally:
            _ACTIVE.reset(self.token)
            self.stream.close()

    def write(self, value):
        text = value if isinstance(value, str) else json.dumps(value, indent=2, default=str)
        print(text, file=self.stream, flush=True)
        if self.verbose:
            print(text, file=self.console, flush=True)

    def say(self, text):
        print(text, file=self.console, flush=True)
        print(text, file=self.stream, flush=True)

    @contextmanager
    def capture(self):
        target = _Tee(self.stream, self.console) if self.verbose else self.stream
        with redirect_stdout(target), redirect_stderr(target):
            yield


def current_log():
    return _ACTIVE.get()


def progress(text):
    log = current_log()
    if log:
        log.say('      ' + text)


def run_logged(command, **kwargs):
    """Keep bounded probes' captured diagnostics; never give a child terminal input."""
    log = current_log()
    kwargs.setdefault('stdin', subprocess.DEVNULL)
    if log:
        log.write({'command': command})
        if not kwargs.get('capture_output'):
            kwargs.setdefault('stdout', subprocess.PIPE if log.verbose else log.stream)
            kwargs.setdefault('stderr', subprocess.PIPE if log.verbose else log.stream)
    try:
        result = subprocess.run(command, **kwargs)
    except subprocess.SubprocessError as exc:
        if log:
            for value in (getattr(exc, 'stdout', None), getattr(exc, 'stderr', None)):
                if isinstance(value, bytes):
                    log.write(value.decode('utf-8', errors='replace'))
                elif isinstance(value, str):
                    log.write(value)
        raise
    if log:
        for value in (result.stdout, result.stderr):
            if isinstance(value, bytes):
                log.write(value.decode('utf-8', errors='replace'))
            elif isinstance(value, str):
                log.write(value)
        log.write('Exit code: ' + str(result.returncode))
    return result


class UpgradeError(ValueError):
    """A user-facing failure whose technical cause is already in the log."""


def failure_message(error):
    if isinstance(error, UpgradeError):
        return str(error)
    text = str(error).lower()
    if isinstance(error, subprocess.TimeoutExpired):
        return 'The test took too long. The update was stopped.'
    if 'space' in text and ('insufficient' in text or 'no space' in text):
        return 'There is not enough free disk space. Free some space and try again.'
    if 'port ' in text and 'active' in text:
        return 'Stop Emergency AI and its local services, then try again.'
    if 'running bundled interpreter' in text:
        return 'The application runtime cannot update itself. Run this update using a separate system Python.'
    if 'recover' in text or 'interrupted transaction' in text:
        return 'An unfinished update needs recovery. Run the launcher with --undo before starting.'
    if any(word in text for word in ('download failed', 'connection', 'network', 'offline')):
        return 'The download or online check failed. Check your internet connection and try again.'
    if 'cannot be upgraded automatically' in text or 'no inventory for' in text:
        return 'This item cannot be updated automatically. Use --check-updates to see what needs attention.'
    return 'The update could not be completed. Check the saved log for details before retrying.'
