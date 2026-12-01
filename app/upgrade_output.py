"""Per-upgrade diagnostics and quiet child processes, separate from user progress."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from contextvars import ContextVar
from datetime import datetime, timezone
import json
import subprocess
import sys
import threading
import time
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
        self.model_test_limit_shown = False
        self.output_lock = threading.Lock()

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
        with self.output_lock:
            print(text, file=self.stream, flush=True)
            if self.verbose:
                print(text, file=self.console, flush=True)

    def say(self, text):
        with self.output_lock:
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


@contextmanager
def model_test_progress(message, interval=15):
    """Report measured elapsed time without changing the probe's timeout."""
    log = current_log()
    if not log:
        yield
        return
    if not log.model_test_limit_shown:
        log.say('      Each model test has a two-minute limit.')
        log.model_test_limit_shown = True
    log.say('      ' + message + '…')
    started = time.monotonic()
    stopped = threading.Event()
    report_errors = []

    def report():
        while not stopped.wait(interval):
            try:
                log.say('      Still testing… %.1f seconds elapsed.' % (time.monotonic() - started))
            except Exception as exc:
                report_errors.append(exc)
                return

    reporter = threading.Thread(target=report, name='upgrade-model-progress', daemon=True)
    reporter.start()
    completed = False
    try:
        yield
        completed = True
    finally:
        stopped.set()
        reporter.join()
        # Never let a reporting error replace the underlying test failure.
        if report_errors:
            if completed:
                raise report_errors[0]
        else:
            elapsed = time.monotonic() - started
            try:
                log.say('      Test %s after %.1f seconds.' % ('completed' if completed else 'stopped', elapsed))
            except Exception:
                if completed:
                    raise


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
