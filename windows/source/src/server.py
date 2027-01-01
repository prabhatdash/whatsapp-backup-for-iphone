"""Runs the app: a small server on this computer only, which the window talks to.

It listens on 127.0.0.1 and every request needs a random token made at start-up, so
neither other computers nor web pages can use it. Nothing is sent over the internet
except the driver download on Windows, and only after the user presses Install.
"""
import http.server
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import engine
import system
from system import CONFIG, WIN, Cancelled, Fail

VERSION = "1.1.0"
GITHUB = "https://github.com/prabhatdash"
TOKEN = secrets.token_urlsafe(24)
UI = system.HERE / "ui"
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml",
         ".png": "image/png", ".ico": "image/x-icon"}


def log(text):
    try:
        CONFIG.mkdir(parents=True, exist_ok=True)
        f = CONFIG / "log.txt"
        if f.exists() and f.stat().st_size > 1_000_000:
            f.replace(CONFIG / "log-old.txt")
        with open(f, "a", encoding="utf-8") as o:
            o.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}\n")
    except OSError:
        pass


def settings(**change):
    f = CONFIG / "settings.json"
    try:
        s = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        s = {}
    if change:
        s.update(change)
        CONFIG.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(s), encoding="utf-8")
    return s


class Job:
    """One running task. The engine calls these methods; the window polls `view()`."""

    def __init__(self, kind, fn, *a, **kw):
        self.kind, self.state = kind, "running"  # running | done | failed | stopped
        self.title, self.detail, self.hint_text = "Starting", "", ""
        self.fraction, self.notes, self.result = None, [], {}
        self.question, self._answer, self._answered = None, None, threading.Event()
        self._cancel, self._stop, self.started = threading.Event(), None, time.time()
        self.lock = threading.Lock()
        threading.Thread(target=self._run, args=(fn, a, kw), daemon=True).start()

    def _run(self, fn, a, kw):
        log(f"{self.kind}: started")
        try:
            with system.keep_awake():
                fn(self, *a, **kw)
            if self.state == "running":
                self.state = "done"
        except Cancelled as e:
            self.state, self.result = "stopped", {"title": "Stopped", "text": str(e)}
        except Fail as e:
            self.state, self.result = "failed", {"title": e.title, "text": str(e)}
        except OSError as e:
            log(traceback.format_exc())
            self.state = "failed"
            self.result = {"title": "This did not finish", "text": "A file could not be read or written. Was the drive "
                           f"disconnected, or is it full? ({e.strerror or e})"}
        except Exception as e:
            log(traceback.format_exc())
            self.state, self.result = "failed", {"title": "Something went wrong", "text": f"{type(e).__name__}: {e}. "
                                                 f"Details are in {CONFIG / 'log.txt'}"}
        log(f"{self.kind}: {self.state} {self.result.get('text', '') if self.state == 'failed' else ''}")

    # --- used by the engine
    def step(self, title, detail=""):
        self.check()
        self.title, self.detail, self.hint_text, self.fraction = title, detail, "", None
        log(f"{self.kind}: {title}")

    def progress(self, f):
        self.fraction = max(0.0, min(1.0, f))

    def hint(self, text):
        self.hint_text = text

    def note(self, text):
        self.notes.append(text)
        log(f"{self.kind}: note: {text}")

    def log(self, text):
        log(text)

    def done(self, title, text, path):
        self.result = {"title": title, "text": text, "path": path}

    def ask(self, kind, text):
        self.check()
        self._answered.clear()
        self.question = {"id": secrets.token_hex(4), "kind": kind, "text": text}
        self._answered.wait()
        self.question = None
        self.check()
        return self._answer

    def cancelled(self):
        return self._cancel.is_set()

    def check(self):
        if self.cancelled():
            raise Cancelled("Stopped.")

    def on_cancel(self, fn):
        with self.lock:
            self._stop = fn
            if fn and self.cancelled():
                fn()

    # --- used by the window
    def answer(self, qid, value):
        if self.question and self.question["id"] == qid:
            self._answer = value
            self._answered.set()

    def cancel(self):
        self._cancel.set()
        self._answered.set()
        with self.lock:
            if self._stop:
                try:
                    self._stop()
                except OSError:
                    pass

    def view(self):
        return {"kind": self.kind, "state": self.state, "title": self.title, "detail": self.detail,
                "hint": self.hint_text, "fraction": self.fraction, "notes": self.notes[-3:],
                "question": self.question, "result": self.result, "seconds": int(time.time() - self.started)}


class App:
    def __init__(self):
        self.job, self.phone, self.driver = None, {"state": "none"}, True
        self.refused = None  # a phone on which the user tapped Don't Trust
        self.damaged = set()  # backups with damaged details that are already in the log
        self.lock = threading.Lock()
        threading.Thread(target=self._watch, daemon=True).start()

    def busy(self):
        return bool(self.job and self.job.state == "running")

    def _watch(self):
        while True:
            if not self.busy():
                try:
                    self.driver = system.driver_ready()
                    p = engine.phone_status(pair=self.refused is None) if self.driver else {"state": "none"}
                    if p["state"] == "denied":
                        self.refused = p["udid"]
                    elif p["state"] in ("none", "ready"):
                        self.refused = None
                    self.phone = p
                except Exception as e:
                    log(f"phone check: {e}")
                    self.phone = {"state": "error", "text": str(e) if isinstance(e, Fail) else ""}
            time.sleep(2.5)

    def root(self):
        folder = settings().get("folder")
        if not folder:
            raise Fail("Choose where to keep your backups first.")
        return engine.root_of(folder)

    def state(self):
        folder, loc, backups = settings().get("folder"), None, []
        if folder:
            loc = {"path": folder, "ok": Path(folder).is_dir()}
            if loc["ok"]:
                try:
                    loc["free"] = shutil.disk_usage(folder).free
                    root = engine.root_of(folder)
                    backups = engine.list_backups(root)
                    for b in backups:
                        snap = root / "snapshots" / b["name"]
                        if b.get("damaged") and snap not in self.damaged:
                            self.damaged.add(snap)
                            log(f"damaged details: {snap}")
                except OSError as e:
                    log(f"location: {e}")
                    loc["ok"] = False
        return {"version": VERSION, "windows": WIN, "driver": self.driver, "phone": self.phone, "location": loc, "backups": backups,
                "keep": settings().get("keep", False), "job": self.job.view() if self.job else None}

    def start(self, kind, fn, *a, **kw):
        with self.lock:
            if self.busy():
                raise Fail("Another task is still running.")
            self.job = Job(kind, fn, *a, **kw)
        return {}

    # --- actions from the window
    def do_choose(self, d):
        return self.do_folder({"path": system.choose_folder()})

    def do_folder(self, d):
        if d.get("path"):
            if self.busy():
                raise Fail("Wait until the current task is finished.")
            system.check_folder(d["path"])
            settings(folder=str(Path(d["path"])))
        return {}

    def do_driver(self, d):
        def go(ui):
            system.install_driver(ui)
            ui.done("The iPhone driver is installed", "Connect the iPhone, unlock it and tap Trust.", None)
        return self.start("driver", go)

    def do_pair(self, d):
        self.refused = None
        return {}

    def do_backup(self, d):
        settings(keep=bool(d.get("keep")))
        return self.start("backup", engine.backup, self.root(), password=d.get("password") or None,
                          new_password=d.get("new_password") or None, keep_working=bool(d.get("keep")))

    def do_restore(self, d):
        if d.get("has_chats") not in (True, False):
            raise Fail("Say first whether this iPhone has WhatsApp chats now.")
        return self.start("restore", engine.restore, self.root(), d["name"], password=d.get("password") or None,
                          has_chats=d["has_chats"], check_files=d.get("check", True) is not False,
                          keep_working=settings().get("keep", False))

    def do_verify(self, d):
        return self.start("verify", engine.verify, self.root(), d["name"], password=d.get("password") or None)

    def do_answer(self, d):
        if self.job:
            self.job.answer(d.get("id"), d.get("value"))
        return {}

    def do_cancel(self, d):
        if self.job:
            self.job.cancel()
        return {}

    def do_dismiss(self, d):
        if not self.busy():
            self.job = None
        return {}

    def do_github(self, d):
        system.reveal(GITHUB)  # opens the normal web browser
        return {}

    def do_reveal(self, d):
        # Only ever opens the backup location, never a path sent by the page.
        root = self.root()
        system.reveal(root if root.is_dir() else root.parent)
        return {}


class Handler(http.server.BaseHTTPRequestHandler):
    app = None

    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        return (self.headers.get("Host") == host
                and secrets.compare_digest(self.headers.get("X-Token", ""), TOKEN))

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/state":
            return self.reply(200, self.app.state()) if self.allowed() else self.reply(403, {})
        f = UI / ("index.html" if path == "/" else path.lstrip("/"))
        if f.resolve().parent != UI.resolve() or f.suffix not in TYPES or not f.is_file():
            return self.reply(404, {})
        self.reply(200, f.read_bytes(), TYPES[f.suffix])

    def do_POST(self):
        if not self.allowed():
            return self.reply(403, {})
        fn = getattr(self.app, "do_" + self.path.removeprefix("/api/"), None)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not fn or n > 100_000:
                return self.reply(404, {})
            self.reply(200, fn(json.loads(self.rfile.read(n) or b"{}")))
        except Fail as e:
            self.reply(200, {"error": str(e)})
        except Exception as e:
            log(traceback.format_exc())
            self.reply(200, {"error": f"{type(e).__name__}: {e}"})


def serve():
    Handler.app = App()
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return Handler.app, f"http://127.0.0.1:{s.server_address[1]}/#{TOKEN}"


# ------------------------------------------------------------ Windows window
def browser():
    """Edge is part of Windows 10 and 11; Chrome is the fallback."""
    for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            p = Path(os.environ.get(base, "")) / rel
            if os.environ.get(base) and p.exists():
                return str(p)
    raise Fail("Microsoft Edge was not found. Install it from microsoft.com/edge, then open this app again.")


def window(url):
    """Open the app in its own window, without browser buttons, and wait until it is closed."""
    return subprocess.Popen([browser(), f"--app={url}", f"--user-data-dir={CONFIG / 'window'}",
                             "--window-size=1000,760", "--no-first-run", "--no-default-browser-check",
                             "--disable-extensions", "--disable-sync"]).wait()


def message(text):
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, text, system.APP, 0x30)


def main_windows():
    import msvcrt
    CONFIG.mkdir(parents=True, exist_ok=True)
    lock = open(CONFIG / "running.lock", "a+")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        return message("The app is already open.")
    try:
        app, url = serve()
        while True:
            t = time.time()
            window(url)
            if not app.busy():
                return
            if time.time() - t < 3:  # the window could not stay open; finish the task first
                while app.busy():
                    time.sleep(1)
            # Closed during a task: open it again rather than cut a backup or restore short.
    except Fail as e:
        message(str(e))


def main_mac():
    """Started by the Mac window. Prints the address, and ends when the window's app ends."""
    app, url = serve()
    print(url, flush=True)
    sys.stdin.read()
    if app.busy():
        app.job.cancel()
        for _ in range(50):
            if not app.busy():
                break
            time.sleep(0.1)


if __name__ == "__main__":
    main_windows() if WIN else main_mac()
