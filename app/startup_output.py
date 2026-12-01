"""Startup transcript and isolated browser launch diagnostics."""
import os
import shutil
import subprocess
import sys
import tempfile
import time

from .launcher import _is_wsl


def browser_commands(url):
    """Prefer a Windows browser under WSL; retain native defaults elsewhere."""
    commands = []
    if _is_wsl():
        wslview = shutil.which('wslview')
        if wslview:
            commands.append([wslview, url])
        rundll = shutil.which('rundll32.exe')
        if not rundll:
            candidate = '/mnt/c/Windows/System32/rundll32.exe'
            if os.path.isfile(candidate):
                rundll = candidate
        if rundll:
            commands.append([rundll, 'url.dll,FileProtocolHandler', url])
    # A separate interpreter isolates both Python and native browser diagnostics
    # without redirecting the running HTTP server's process-wide descriptors.
    commands.append([sys.executable, '-c',
                     'import sys, webbrowser; sys.exit(0 if webbrowser.open(sys.argv[1]) else 1)', url])
    return commands


class StartupOutput:
    def __init__(self, directory):
        self.path = None
        try:
            os.makedirs(directory, exist_ok=True)
            with tempfile.NamedTemporaryFile(prefix=time.strftime('startup-%Y%m%dT%H%M%S-'),
                                             suffix='.log', dir=directory, delete=False) as log:
                self.path = log.name
        except OSError:
            pass  # Logging must not prevent offline startup.

    def detail(self, message):
        if self.path:
            try:
                with open(self.path, 'a', encoding='utf-8') as log:
                    log.write(str(message) + '\n')
            except OSError:
                self.path = None

    def say(self, message):
        print(message, flush=True)
        self.detail(message)

    def open_browser(self, url):
        """Return launch success, not a claim that the browser loaded the page."""
        for command in browser_commands(url):
            self.detail('Browser command: ' + repr(command))
            try:
                try:
                    log = open(self.path or os.devnull, 'ab')
                except OSError:
                    self.path = None
                    log = open(os.devnull, 'ab')
                with log:
                    result = subprocess.run(command, stdin=subprocess.DEVNULL,
                                            stdout=log, stderr=subprocess.STDOUT, timeout=20)
                self.detail('Browser launcher exit code: ' + str(result.returncode))
                if result.returncode == 0:
                    return True
            except (OSError, subprocess.TimeoutExpired) as exc:
                self.detail('Browser launch failed: ' + str(exc))
        return False
