"""Start-up (2026-11-10, 시작 그림 작업): the splash screen closes once the window is drawn,
also when the window cannot be made, and nothing heavy is imported before the window.

Every case runs in a fresh process: a pytest process that has already imported PIL or the
GUI cannot show what a cold start loads. pyi_splash (the module PyInstaller puts in the exe)
is stood in by a fake that counts close() calls. Settings go to a temporary APPDATA; the
network is cut off with a dead proxy, and the update check gets a fetcher that answers None.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEAD_PROXY = "http://127.0.0.1:9"

HEAD = r"""
import json, os, sys, threading, time, types
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, ROOT)
HEAVY = ("PIL", "pillow_heif", "sv_ttk", "piexif")
def loaded():
    return {m: m in sys.modules for m in HEAVY}
def fake_splash():
    mod = types.ModuleType("pyi_splash")
    mod.calls = []
    mod.close = lambda: mod.calls.append(1)
    sys.modules["pyi_splash"] = mod
    return mod
def no_network():
    import update_check
    update_check.check_async.__kwdefaults__["fetcher"] = lambda slug, version: None
def out(**kw):
    print("RESULT " + json.dumps(kw, ensure_ascii=False), flush=True)
"""


def run(body: str, timeout: int = 120) -> dict:
    tmp = tempfile.mkdtemp(prefix="photo_organizer_startup_")
    try:
        script = os.path.join(tmp, "probe.py")
        with open(script, "w", encoding="utf-8") as f:
            f.write(f"ROOT = {ROOT!r}\n" + HEAD + body)
        appdata = os.path.join(tmp, "appdata")
        os.makedirs(appdata)
        env = dict(os.environ, APPDATA=appdata, LOCALAPPDATA=appdata, PYTHONIOENCODING="utf-8",
                   HTTP_PROXY=DEAD_PROXY, HTTPS_PROXY=DEAD_PROXY, http_proxy=DEAD_PROXY, https_proxy=DEAD_PROXY,
                   NO_PROXY="", no_proxy="")
        env.pop("PHOTO_ORGANIZER_SETTINGS", None)
        p = subprocess.run([sys.executable, script], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=timeout, cwd=tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("RESULT ")]
    assert lines, f"no result rc={p.returncode}\n{p.stdout[-800:]}\n{p.stderr[-1500:]}"
    assert p.returncode == 0, f"rc={p.returncode}\n{p.stderr[-1500:]}"
    return json.loads(lines[-1][7:])


# The window is made the way launch() does, with mainloop() replaced so the script returns.
LAUNCH = r"""
import tkinter as tk
import gui
no_network()
class Root(gui.TkinterDnD.Tk if gui._HAS_DND else tk.Tk):
    def mainloop(self, n=0):
        Root.looped = True
        self.update()
Root.looped = False
if gui._HAS_DND:
    gui.TkinterDnD.Tk = Root
else:
    tk.Tk = Root
"""


def test_close_splash_without_pyi_splash_does_nothing():
    r = run(r'''
import main
main.close_splash()
main.close_splash()
out(ok=True, pyi="pyi_splash" in sys.modules)
''')
    assert r == {"ok": True, "pyi": False}


def test_close_splash_calls_pyi_splash_once_per_call_and_survives_errors():
    r = run(r'''
import main
mod = fake_splash()
main.close_splash()
n_first = len(mod.calls)
def boom():
    raise RuntimeError("splash already gone")
mod.close = boom
main.close_splash()
out(n_first=n_first, survived=True)
''')
    assert r == {"n_first": 1, "survived": True}


def test_import_loads_nothing_heavy():
    r = run(r'''
import main, gui
out(**loaded())
''')
    assert r == {"PIL": False, "pillow_heif": False, "sv_ttk": False, "piexif": False}


def test_launch_closes_splash_after_the_window_is_drawn():
    r = run(LAUNCH + r'''
mod = fake_splash()
seen = {}
real_close = mod.close
def close_and_look():
    root = tk._default_root
    seen["mapped"] = bool(root.winfo_ismapped()) if root is not None else None
    seen["children"] = len(root.winfo_children()) if root is not None else 0
    seen["looped_before_close"] = Root.looped
    real_close()
mod.close = close_and_look
gui.launch(None)
state = dict(calls=len(mod.calls), looped=Root.looped, **seen)
state.update({"main_thread_" + k: v for k, v in loaded().items() if k != "PIL"})
tk._default_root.destroy()
out(**state)
''')
    assert r["calls"] == 1
    assert r["mapped"] is True and r["children"] > 0, r  # the window was up and drawn when the splash went
    assert r["looped_before_close"] is False and r["looped"] is True
    # pillow-heif and piexif are only ever imported by the scan and conversion; sv_ttk is the theme
    assert r["main_thread_pillow_heif"] is False and r["main_thread_piexif"] is False


def test_launch_closes_splash_when_the_window_cannot_be_made():
    r = run(LAUNCH + r'''
mod = fake_splash()
def broken(root, folder=None):
    raise tk.TclError("no display")
gui.App = broken
err = None
try:
    gui.launch(None)
except tk.TclError as e:
    err = str(e)
if tk._default_root is not None:
    tk._default_root.destroy()
out(calls=len(mod.calls), err=err, looped=Root.looped)
''')
    assert r == {"calls": 1, "err": "no display", "looped": False}


def test_launch_with_a_folder_right_away_scans_it():
    """A folder on the command line (dropped on the exe) is opened once the window is up;
    the first scan must find the files even though PIL is still being imported."""
    samples = os.path.join(ROOT, "samples")
    r = run(LAUNCH + r'''
import shutil, tempfile
fake_splash()
folder = tempfile.mkdtemp(prefix="po_startup_samples_")
for name in os.listdir(SAMPLES):
    if not name.endswith(".py"):
        shutil.copy2(os.path.join(SAMPLES, name), folder)
class Root2(Root):
    def mainloop(self, n=0):
        Root.looped = True
        end = time.time() + 60
        while time.time() < end:
            self.update()
            app = self.app
            if app.scan_result is not None and app.plan is not None and not app.busy:
                break
            time.sleep(0.02)
if gui._HAS_DND:
    gui.TkinterDnD.Tk = Root2
else:
    tk.Tk = Root2
real_app = gui.App
def remember(root, folder=None):
    root.app = real_app(root, folder)
    return root.app
gui.App = remember
gui.launch(folder)
app = tk._default_root.app
n = len(app.scan_result.media) if app.scan_result is not None else -1
app.cancel.set()
tk._default_root.destroy()
shutil.rmtree(folder, ignore_errors=True)
out(items=n, planned=app.plan is not None, busy=app.busy)
'''.replace("SAMPLES", repr(samples)))
    assert r["planned"] is True and r["busy"] == ""
    assert r["items"] >= 10, r
