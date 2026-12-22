#!/usr/bin/env python3
"""Starts E-Sys again after its question "Would you like to restart E-Sys now?".

E-Sys runs `cmd /C ..\\..\\E-Sys.bat` for that and closes. On macOS esys/bin/cmd takes its place and calls this: it waits
until that E-Sys has gone and starts the same E-Sys with the same psdzdata, with OpenLauncher's current settings.

  esys_restart.py PID /C ..\\..\\E-Sys.bat
"""
import json
import os
import sys
import time

import config
import esys
from esys_help import alert

WAIT = 60   # seconds for the old E-Sys to close


def wanted(args):
    return len(args) == 2 and args[0].upper() == "/C" and args[1].replace("\\", "/").lower().endswith("/e-sys.bat")


def wait_gone(pid, limit=WAIT):
    """False when it's still there after `limit` seconds."""
    end = time.monotonic() + limit
    while pid > 1:   # 1: it was gone before we looked
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        if time.monotonic() > end:
            return False
        time.sleep(0.1)
    return True


def settings():
    """OpenLauncher's settings, with the E-Sys and psdzdata this E-Sys was started with (esys.launch)."""
    cfg = config.load()
    cfg.update(json.loads(os.environ.get("OCM_STARTED") or "{}"))
    return cfg


def main():
    if len(sys.argv) < 2 or not wanted(sys.argv[2:]):
        sys.exit("cmd: only E-Sys's own restart works on macOS")
    if os.fork():      # E-Sys doesn't wait for us, and we don't go down with it
        return
    os.setsid()
    quiet = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(quiet, fd)
    try:
        if not wait_gone(int(sys.argv[1])):
            raise RuntimeError("The E-Sys that was open didn't close.")
        cfg = settings()
        if esys.option(cfg, "launch_labels"):
            esys.prepare(cfg, lambda *_: None)
        pr = esys.launch(cfg)
        for _ in range(12):   # a start that fails does so within seconds
            if pr.poll() is not None:
                if pr.returncode:
                    raise RuntimeError(" ".join(esys.log_tail(cfg, 3)) or f"Exit code {pr.returncode}.")
                break
            time.sleep(1)
    except (Exception, SystemExit) as e:
        alert("E-Sys didn't start again", f"{e}\n\nStart it from OpenLauncher.")


if __name__ == "__main__":
    main()
