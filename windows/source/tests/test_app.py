"""Engine and server tests with a pretend iPhone. No real device is touched.
Run:  python3 -m unittest -v test_app      (from this folder, on macOS or Windows)

The fixture encrypts with the openssl command, not the app's own code, so a mistake in the
app's encryption cannot cancel itself out. To test another computer's encryption, make a
fixture here (python3 test_app.py fixture DIR) and check it there (test_portable.py)."""
import hashlib
import http.client
import io
import json
import os
import pkgutil
import plistlib
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
os.environ["CHATBACKUP_CONFIG"] = tempfile.mkdtemp(prefix="cbtest-")
os.environ["CHATBACKUP_TOOLS"] = os.environ["CHATBACKUP_CONFIG"] + "/tools"
import engine
import server
import system
from system import Cancelled, Fail

UDID = "00008110-TESTPHONE"
PW = "correct horse"


def ossl(data, key, mode="cbc", extra=()):
    iv = ["-iv", "0" * 32] if mode == "cbc" else []
    return subprocess.run(["openssl", "enc", f"-aes-256-{mode}", "-K", key.hex(), *iv,
                           "-nopad", *extra], input=data, capture_output=True, check=True).stdout


def wrap(kek, key):
    """RFC 3394 wrap on top of openssl's ECB."""
    a, r = b"\xa6" * 8, [key[i:i + 8] for i in range(0, len(key), 8)]
    for j in range(6):
        for i in range(len(r)):
            b = ossl(a + r[i], kek, "ecb")
            t = len(r) * j + i + 1
            a, r[i] = (int.from_bytes(b[:8], "big") ^ t).to_bytes(8, "big"), b[8:]
    return a + b"".join(r)


def tlv(tag, val):
    val = struct.pack(">I", val) if isinstance(val, int) else val
    return tag + struct.pack(">I", len(val)) + val


def make_backup(folder, encrypted=True, messages=5, version="26.1", chat_size=0, cut=0, apps=("WhatsApp",)):
    """apps: which of WhatsApp and WhatsAppSMB (WhatsApp Business) the pretend iPhone has."""
    folder.mkdir(parents=True)
    cls, kek = b"C" * 32, None
    man = {"IsEncrypted": encrypted, "Version": "10.0",
           "Applications": {"net.whatsapp.WhatsApp": {}, "com.other.app": {}}}
    if encrypted:
        k = hashlib.pbkdf2_hmac("sha256", PW.encode(), b"s" * 20, 1000, 32)
        kek = hashlib.pbkdf2_hmac("sha1", k, b"t" * 20, 100, 32)
        man["BackupKeyBag"] = b"".join(tlv(*x) for x in [
            (b"VERS", 5), (b"TYPE", 1), (b"UUID", b"u" * 16), (b"HMCK", b"h" * 40), (b"WRAP", 1),
            (b"SALT", b"t" * 20), (b"ITER", 100), (b"DPWT", 1), (b"DPIC", 1000), (b"DPSL", b"s" * 20),
            (b"UUID", b"v" * 16), (b"CLAS", 3), (b"WRAP", 2), (b"KTYP", 0), (b"WPKY", wrap(kek, cls))])
        man["ManifestKey"] = struct.pack("<I", 3) + wrap(cls, b"M" * 32)
    tmp = Path(tempfile.mkdtemp())
    c = sqlite3.connect(tmp / "chat")
    c.executescript("CREATE TABLE ZWACHATSESSION(x); CREATE TABLE ZWAMESSAGE(x);"
                    "INSERT INTO ZWACHATSESSION VALUES(1),(2);")
    c.executemany("INSERT INTO ZWAMESSAGE VALUES(?)", [(i,) for i in range(messages)])
    c.commit(); c.close()
    db = sqlite3.connect(tmp / "man")
    db.execute("CREATE TABLE Files(fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER, file BLOB)")
    db.execute("CREATE TABLE Properties(key TEXT PRIMARY KEY, value BLOB)")
    listed = [("CameraRollDomain", "Media/secret.jpg", 1, b"not whatsapp")]
    for app in apps:
        shared = f"AppDomainGroup-group.net.whatsapp.{app}.shared"
        listed += [(shared, "ChatStorage.sqlite", 1, (tmp / "chat").read_bytes()),
                   (shared, "Message/Media/a.jpg", 1, b"jpeg" * 777),
                   (shared, "Message", 2, b""),
                   (f"AppDomain-net.whatsapp.{app}", "Library/p.plist", 1, b"prefs")]
    for dom, rel, flags, data in listed:
        fid = hashlib.sha1(f"{dom}-{rel}".encode()).hexdigest()
        if rel == "ChatStorage.sqlite":
            data = data[:len(data) - cut]
        # iOS can list a live database with a size that is not the stored one.
        rec = {"Size": len(data) + (chat_size if rel == "ChatStorage.sqlite" else 0)}
        objs = ["$null", rec]
        if flags == 1:
            (folder / fid[:2]).mkdir(exist_ok=True)
            if encrypted:
                fk = hashlib.sha256(fid.encode()).digest()
                objs.append({"NS.data": struct.pack("<I", 3) + wrap(cls, fk)})
                rec["EncryptionKey"] = plistlib.UID(2)
                pad = 16 - len(data) % 16
                data = ossl(data + bytes([pad]) * pad, fk)
            (folder / fid[:2] / fid).write_bytes(data)
        blob = plistlib.dumps({"$top": {"root": plistlib.UID(1)}, "$objects": objs}, fmt=plistlib.FMT_BINARY)
        db.execute("INSERT INTO Files VALUES(?,?,?,?,?)", (fid, dom, rel, flags, blob))
    db.commit(); db.close()
    raw = (tmp / "man").read_bytes()
    (folder / "Manifest.db").write_bytes(ossl(raw + b"\x10" * 16, b"M" * 32) if encrypted else raw)
    for fn, d in [("Manifest.plist", man), ("Status.plist", {"SnapshotState": "finished"}),
                  ("Info.plist", {"Device Name": "Test iPhone", "Product Version": version,
                                  "Applications": {"net.whatsapp.WhatsApp": {}, "com.other.app": {}},
                                  "Installed Applications": ["net.whatsapp.WhatsApp", "com.other.app"]})]:
        (folder / fn).write_bytes(plistlib.dumps(d))
    shutil.rmtree(tmp)


FAKE = '''import os, sys, shutil, json, plistlib, signal, time
a = sys.argv[1:]; me = os.path.basename(sys.argv[0]).removesuffix(".exe"); d = os.environ["FAKE"]
env = json.load(open(d + "/env"))
if me == "idevice_id": print(env.get("ids", "{udid}"))
elif me == "idevicepair":
    if "validate" in a and env.get("pair"): sys.exit(1)
    if env.get("pair"): print(env["pair"]); sys.exit(1)
elif me == "ideviceinfo":
    dom = a[a.index("-q") + 1] if "-q" in a else ""
    out = {{"": {{"DeviceName": "Test iPhone", "ProductVersion": env.get("ios", "26.1")}},
           "com.apple.mobile.backup": {{"WillEncrypt": env.get("enc", True)}},
           "com.apple.fmip": {{"IsAssociated": env.get("fmip", False)}},
           "com.apple.disk_usage": {{"TotalDataCapacity": env.get("total", 10**10), "AmountDataAvailable": env.get("free", 9 * 10**9)}}}}[dom]
    sys.stdout.buffer.write(plistlib.dumps(out))
elif me == "idevicebackup2":
    if env.get("sleep"): signal.signal(signal.SIGINT, signal.SIG_IGN if env.get("deaf") else signal.SIG_DFL)
    with open(d + "/calls", "a") as f:
        f.write(json.dumps([a, os.environ.get("BACKUP_PASSWORD"), os.environ.get("BACKUP_PASSWORD_NEW")]) + "\\n")
    if env.get("say"): print(env["say"], flush=True)
    time.sleep(env.get("sleep", 0))
    if env.get("rc"): sys.exit(env["rc"])
    if "encryption" in a: env["enc"] = True; json.dump(env, open(d + "/env", "w"))
    if "backup" in a: shutil.copytree(d + "/phone", a[-1] + "/{udid}", dirs_exist_ok=True)
    print("\\r[=====] 42% Finished", flush=True)
'''


def install_tool(folder, name):
    """Put a runnable FAKE tool in `folder`, under the name the app looks for."""
    code = FAKE.format(udid=UDID)
    if not system.WIN:
        (folder / name).write_text(f"#!{sys.executable}\n{code}"); (folder / name).chmod(0o755)
        return
    # Windows starts only real programs, so use the launcher pip puts in front of its own commands:
    # launcher + interpreter line + zipped script. Ending it also ends the script, like the real tool.
    script = io.BytesIO()
    with zipfile.ZipFile(script, "w") as z:
        z.writestr("__main__.py", code)
    launcher = pkgutil.get_data("pip._vendor.distlib", "t64.exe")
    (folder / f"{name}.exe").write_bytes(launcher + f'#!"{sys.executable}"\n'.encode() + script.getvalue())


class Screen:
    '''Stands in for the window: records progress and gives scripted answers.'''
    def __init__(self, *answers):
        self.answers, self.asked, self.steps, self.notes, self.result, self.fractions = list(answers), [], [], [], None, []
        self.stop = threading.Event(); self.kill = None
    def step(self, t, d=""): self.check(); self.steps.append(t)
    def progress(self, f): self.fractions.append(f)
    def hint(self, t): pass
    def note(self, t): self.notes.append(t)
    def log(self, t): pass
    def done(self, *a): self.result = a
    def ask(self, kind, text):
        self.asked.append((kind, text))
        if not self.answers: raise AssertionError("unexpected question: " + text)
        a = self.answers.pop(0)
        if a is Cancelled: raise Cancelled("Stopped.")
        return a
    def cancelled(self): return self.stop.is_set()
    def check(self):
        if self.cancelled(): raise Cancelled("Stopped.")
    def on_cancel(self, fn): self.kill = fn


class Crypto(unittest.TestCase):
    def test_rfc3394_vector(self):  # RFC 3394 section 4.6
        kek = bytes(range(32))
        key = bytes.fromhex("00112233445566778899AABBCCDDEEFF000102030405060708090A0B0C0D0E0F")
        wrapped = bytes.fromhex("28C9F404C4B810F4CBCCB35CFB87F8263F5786E2D80ED326CBC7F0E71A99F43BFB988B9B7A02DD21")
        self.assertEqual(engine.aes_unwrap(kek, wrapped), key)
        with self.assertRaises(system.WrongPassword):
            engine.aes_unwrap(b"x" * 32, wrapped)

    def test_chunked_cbc_matches_openssl(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t); data = os.urandom(engine.CHUNK * 2 + 4096)
            (t / "p").write_bytes(data)
            for pad in (False, True):
                engine.crypt_db(True, b"k" * 32, t / "p", t / "e", pad)
                self.assertEqual((t / "e").read_bytes(), ossl(data + (b"\x10" * 16 if pad else b""), b"k" * 32))
                self.assertEqual(engine.crypt_db(False, b"k" * 32, t / "e", t / "d"), pad)
                self.assertEqual((t / "d").read_bytes(), data)


class Base(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.t, True)
        tools = Path(os.environ["CHATBACKUP_TOOLS"])
        if not tools.exists():  # made once: they are all the same, and Windows locks running programs
            tools.mkdir(parents=True)
            for n in ("idevice_id", "ideviceinfo", "idevicepair", "idevicebackup2"):
                install_tool(tools, n)
        os.environ["FAKE"] = str(self.t)
        self.env()
        self.hdd = self.t / "My Drive"; self.hdd.mkdir()
        self.root = engine.root_of(self.hdd)
        make_backup(self.t / "phone")

    def env(self, **kw): (self.t / "env").write_text(json.dumps(kw))
    def calls(self):
        f = self.t / "calls"
        return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []
    def restores(self): return [c for c in self.calls() if "restore" in c[0]]
    def phone(self, **kw): shutil.rmtree(self.t / "phone"); make_backup(self.t / "phone", **kw)
    def backup(self, *answers, password=PW, **kw):
        ui = Screen(*answers); engine.backup(ui, self.root, password=password, **kw); return ui
    def newest(self): return engine.snapshots(self.root)[-1]
    def fails(self, text, fn, *a, **kw):
        with self.assertRaises(Fail) as c: fn(*a, **kw)
        self.assertIn(text, str(c.exception))


class Backup(Base):
    def test_whatsapp_only_and_working_copy_removed(self):
        ui = self.backup()
        s = self.newest(); m = json.loads((s / "snapshot.json").read_text())
        self.assertEqual(m["counts"], {"chats": 2, "messages": 5})
        raw = ossl((s / UDID / "Manifest.db").read_bytes(), b"M" * 32, extra=["-d"])  # not the app's own code
        self.assertEqual((len(raw) % 512, raw[-16:]), (16, b"\x10" * 16))
        (self.t / "x.db").write_bytes(raw[:-16]); c = sqlite3.connect(self.t / "x.db")
        self.assertEqual(c.execute("SELECT count(*) FROM Files").fetchone()[0], 4)
        self.assertEqual(c.execute("SELECT count(*) FROM Files WHERE domain='CameraRollDomain'").fetchone()[0], 0)
        c.close()
        self.assertEqual(len(list((s / UDID).glob("??/*"))), 3)
        self.assertFalse((self.root / "working" / UDID).exists())
        self.assertIn("5 messages", ui.result[1]); self.assertIn(0.42, ui.fractions)
        ui = Screen(); engine.verify(ui, self.root, s.name, PW); self.assertIn("intact", ui.result[0])
        self.assertEqual(engine.list_backups(self.root)[0]["files"], 7)

    def test_keep_working_copy(self):
        self.backup(keep_working=True)
        self.assertTrue((self.root / "working" / UDID / "Manifest.db").exists())

    def test_never_touches_folders_it_did_not_make(self):
        for d in ("full", "kept/2026/x"):
            (self.root / d / UDID).mkdir(parents=True); (self.root / d / UDID / "f").write_text("mine")
        self.backup()
        for d in ("full", "kept/2026/x"):
            self.assertEqual((self.root / d / UDID / "f").read_text(), "mine")

    def test_wrong_password_asks_again_without_new_copy(self):
        ui = self.backup("still wrong", PW, password="nope")
        self.assertEqual([k for k, _ in ui.asked], ["password"] * 2)
        self.assertEqual(len(self.calls()), 1); self.assertTrue(self.newest())

    def test_stopping_at_the_password_keeps_the_copy(self):
        with self.assertRaises(Cancelled): self.backup(Cancelled, password="nope")
        self.assertEqual(engine.snapshots(self.root), [])
        self.assertTrue((self.root / "working" / UDID / "Manifest.db").exists())

    def test_new_password_is_not_on_command_line(self):
        self.env(enc=False); self.backup(password=None, new_password=PW)
        self.assertEqual(self.calls()[0], [["-u", UDID, "encryption", "on"], None, PW])
        self.assertFalse([c for c in self.calls() if PW in c[0]])

    def test_without_password(self):
        self.env(enc=False); self.phone(encrypted=False)
        self.backup(password=None)
        self.assertFalse(engine.list_backups(self.root)[0]["encrypted"])

    def test_index_size_differs_from_stored_database(self):
        for diff in (8192, -4096):
            self.phone(chat_size=diff); ui = self.backup()
            self.assertEqual(ui.notes, []); self.assertIn("5 messages", ui.result[1])
            time.sleep(1.1)

    def test_damaged_or_incomplete_copy_refused(self):
        self.phone(cut=4096); self.fails("chat database", self.backup)
        fid = hashlib.sha1(f"{engine.CHATS['WhatsApp']}-Message/Media/a.jpg".encode()).hexdigest()
        shutil.rmtree(self.root); self.phone(); (self.t / "phone" / fid[:2] / fid).unlink()
        self.fails("incomplete", self.backup)
        self.assertEqual(engine.snapshots(self.root), [])

    def test_whatsapp_business(self):
        for apps, want in [(["WhatsAppSMB"], {"chats": 2, "messages": 5}),
                           (["WhatsApp", "WhatsAppSMB"], {"chats": 4, "messages": 10})]:
            self.phone(apps=apps); self.backup(); s = self.newest()
            self.assertEqual(engine.meta(s)["counts"], want)
            ui = Screen(); engine.verify(ui, self.root, s.name, PW); self.assertIn("intact", ui.result[0])
            time.sleep(1.1)

    def test_damaged_business_chats_are_noticed_beside_good_whatsapp_chats(self):
        self.phone(apps=["WhatsApp", "WhatsAppSMB"])
        fid = hashlib.sha1(b"AppDomainGroup-group.net.whatsapp.WhatsAppSMB.shared-ChatStorage.sqlite").hexdigest()
        f = self.t / "phone" / fid[:2] / fid; f.write_bytes(f.read_bytes()[:-4096])
        self.fails("WhatsApp Business chat database", self.backup)
        self.assertEqual(engine.snapshots(self.root), [])

    def test_no_chats_at_all(self):
        self.phone(apps=[]); self.fails("no WhatsApp", self.backup)

    def test_messages_for_engine_errors(self):
        for say, text in [("ErrorCode 208: Device locked (MBErrorDomain/208)", "was locked"), ("ErrorCode 105: x", "location is full"),
                          ("ERROR: Could not receive from mobilebackup2 (-256)", "connection"), ("Weird error", "Weird error")]:
            self.env(rc=1, say=say); self.fails(text, self.backup)

    def test_may_not_fit_asks_first(self):
        self.env(total=10**15, free=0)
        with self.assertRaises(Cancelled): self.backup(False)
        self.assertEqual(self.calls(), [])


class Saved(Base):
    """The list of saved backups, and checking them, when some are damaged."""
    def setUp(self):
        super().setUp(); self.names = ["2026-01-01_120000", "2026-02-01_120000", "2026-03-01_120000"]
        for n in self.names:
            s = engine.carve(Screen(), self.t / "phone", self.root / "snapshots", UDID, PW); s.rename(s.parent / n)

    def details(self, n): return self.root / "snapshots" / self.names[n] / "snapshot.json"

    def test_one_damaged_backup_does_not_hide_the_others(self):
        good = self.details(1).read_bytes(); m = json.loads(good)
        for bad in [b"", b"\0" * len(good), good[:len(good) // 2], b"\xff\xfe", b"[]", b"null",
                    *(json.dumps({k: v for k, v in m.items() if k != gone}).encode()
                      for gone in ("udid", "created", "device", "ios", "bytes", "sha256")),
                    json.dumps({**m, "udid": "../elsewhere"}).encode(), json.dumps({**m, "counts": {}}).encode()]:
            with self.subTest(bad[:40]):
                self.details(1).write_bytes(bad)
                b = engine.list_backups(self.root)
                self.assertEqual([x["name"] for x in b], self.names[::-1])
                self.assertEqual([x.get("damaged", False) for x in b], [False, True, False])
                self.assertEqual(b[1]["created"], "2026-02-01T12:00:00")
                self.fails("details", engine.verify, Screen(), self.root, self.names[1], PW)
                self.fails("details", engine.restore, Screen(), self.root, self.names[1], PW, has_chats=False)
        self.assertEqual(self.restores(), [])
        ui = Screen(); engine.verify(ui, self.root, self.names[0], PW); self.assertIn("intact", ui.result[0])
        self.details(1).write_bytes(good)  # repaired, e.g. copied back from another drive
        self.assertNotIn("damaged", engine.list_backups(self.root)[1])

    def test_unreadable_details_are_tried_again(self):
        real, broken = Path.read_text, [True]
        def read_text(p, *a, **kw):
            if broken[0] and p == self.details(1): raise OSError(5, "Input/output error")
            return real(p, *a, **kw)
        with unittest.mock.patch.object(Path, "read_text", read_text):
            self.assertTrue(engine.list_backups(self.root)[1].get("damaged"))
            broken[0] = False
            self.assertFalse(engine.list_backups(self.root)[1].get("damaged"))

    def test_backup_from_an_earlier_version_without_a_label(self):
        m = json.loads(self.details(1).read_text()); del m["label"]; self.details(1).write_text(json.dumps(m))
        self.assertEqual(engine.list_backups(self.root)[1]["label"], "")

    def test_check_says_what_is_wrong_and_nothing_about_restoring(self):
        files = sorted(self.details(1).parent.glob(f"{UDID}/??/*"))
        for n, text in [(1, "1 file is missing or changed"), (2, "2 files are missing or changed")]:
            files[n - 1].unlink()
            with self.assertRaises(Fail) as c: engine.verify(Screen(), self.root, self.names[1], PW)
            self.assertIn(text, str(c.exception)); self.assertNotIn("restored", str(c.exception))


class Restore(Base):
    def setUp(self):
        super().setUp(); self.backup(); self.s = self.newest(); (self.t / "calls").unlink()

    def restore(self, *answers, **kw):
        ui = Screen(*answers); engine.restore(ui, self.root, self.s.name, **{"password": PW, **kw}); return ui

    def want(self): return [["-u", UDID, "-s", UDID, "restore", "--skip-apps", str(self.s)], PW, None]

    def test_new_phone(self):
        self.env(enc=False)  # encryption is off on an erased phone; that must not matter
        self.restore(True, has_chats=False)
        self.assertEqual(self.calls(), [self.want()])

    def test_phone_with_chats_is_saved_first(self):
        self.phone(messages=9); time.sleep(1.1)
        self.restore(True)
        self.assertEqual(self.calls()[-1], self.want()); self.assertIn("backup", self.calls()[0][0])
        b = engine.list_backups(self.root)[0]
        self.assertEqual((b["label"], b["counts"]["messages"]), ("before-restore", 9))

    def test_failed_safety_copy_stops_restore(self):
        self.env(rc=1, say="ErrorCode 208"); self.fails("locked", self.restore, True); self.assertEqual(self.restores(), [])

    def test_guards(self):
        for env, text in [({"fmip": True}, "Find My"), ({"ios": "18.5"}, "Update the iPhone"), ({"free": 100}, "Free some space"),
                          ({"ids": ""}, "No iPhone"), ({"pair": "ERROR: Please accept the trust dialog"}, "Trust")]:
            self.env(**env); self.fails(text, self.restore, True, has_chats=False)
        self.env()
        with self.assertRaises(Cancelled): self.restore(False, has_chats=False)
        self.assertEqual(self.calls(), [])

    def test_different_iphone_asks_first(self):
        f = self.s / "snapshot.json"; m = json.loads(f.read_text()); (self.s / UDID).rename(self.s / "OTHER")
        f.write_text(json.dumps({**m, "udid": "OTHER", "device": "Old iPhone"}))
        with self.assertRaises(Cancelled): self.restore(False, has_chats=False)
        self.assertEqual(self.calls(), [])
        ui = self.restore(True, True, has_chats=False)
        self.assertIn("different iPhone: Old iPhone", ui.asked[0][1])
        self.assertEqual(self.calls()[0][0][:4], ["-u", UDID, "-s", "OTHER"])

    def test_wrong_password_asks_again(self):
        ui = self.restore(PW, True, password="bad", has_chats=False)
        self.assertIn("not correct", ui.asked[0][1]); self.assertEqual(self.calls(), [self.want()])

    def test_damaged_backup_refused(self):
        f = next((self.s / UDID).glob("??/*")); f.write_bytes(f.read_bytes()[:-1] + b"!")
        self.fails("damaged", self.restore, True, has_chats=False); self.assertEqual(self.calls(), [])
        self.fails("Nothing on the iPhone was changed", self.restore, True, has_chats=False)


class Server(Base):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.url = server.serve(); cls.port = int(cls.url.split(":")[2].split("/")[0])

    def req(self, method, path, body=None, token=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"X-Token": server.TOKEN if token is None else token}
        if host: h["Host"] = host
        c.request(method, path, json.dumps(body) if body is not None else None, h); r = c.getresponse()
        return r.status, r.read()

    def post(self, name, /, **body): return json.loads(self.req("POST", "/api/" + name, body)[1])
    def state(self): return json.loads(self.req("GET", "/api/state")[1])
    def until(self, test, secs=15):
        end = time.time() + secs
        while time.time() < end:
            s = self.state()
            if test(s): return s
            time.sleep(.05)
        self.fail(f"timed out: {s}")

    def test_only_the_window_may_talk_to_it(self):
        self.assertEqual(self.req("GET", "/api/state", token="x")[0], 403)
        self.assertEqual(self.req("POST", "/api/backup", {}, token="")[0], 403)
        self.assertEqual(self.req("GET", "/api/state", host="evil.example")[0], 403)
        for p in ("/../server.py", "/..%2fserver.py", "/server.py"): self.assertEqual(self.req("GET", p)[0], 404)
        self.assertEqual(self.req("GET", "/")[0], 200)

    def test_whole_run(self):
        self.assertIn("error", self.post("folder", path=str(self.t / "missing")))
        self.assertEqual(self.post("folder", path=str(self.hdd)), {})
        self.until(lambda s: s["phone"]["state"] == "ready")
        self.assertEqual(self.post("backup", password="wrong"), {})
        q = self.until(lambda s: s["job"]["question"])["job"]["question"]
        self.assertEqual(self.post("answer", id=q["id"], value=PW), {})
        s = self.until(lambda s: s["job"]["state"] != "running")
        self.assertEqual(s["job"]["state"], "done", s["job"]); self.assertEqual(len(s["backups"]), 1)
        self.post("dismiss"); self.assertIsNone(self.state()["job"])
        self.assertIn("error", self.post("restore", name=s["backups"][0]["name"]))  # must say if there are chats
        self.assertNotIn(PW, (system.CONFIG / "log.txt").read_text())

    def test_damaged_backup_is_listed_and_logged_once(self):
        engine.carve(Screen(), self.t / "phone", self.root / "snapshots", UDID, PW)
        bad = self.root / "snapshots" / "2026-01-01_120000"; bad.mkdir(); (bad / "snapshot.json").write_text("{")
        self.post("folder", path=str(self.hdd))
        for _ in range(3): s = self.state()
        self.assertTrue(s["location"]["ok"]); self.assertEqual([x.get("damaged", False) for x in s["backups"]], [False, True])
        self.assertEqual((system.CONFIG / "log.txt").read_text().count(f"damaged details: {bad}"), 1)

    def test_check_that_finds_damage_does_not_say_it_did_not_finish(self):
        s = engine.carve(Screen(), self.t / "phone", self.root / "snapshots", UDID, PW)
        next((s / UDID).glob("??/*")).unlink()
        self.post("folder", path=str(self.hdd)); self.post("verify", name=s.name, password=PW)
        j = self.until(lambda s: s["job"]["state"] != "running")["job"]; self.post("dismiss")
        self.assertEqual((j["state"], j["result"]["title"]), ("failed", "Damage found"))
        self.assertIn("1 file is missing", j["result"]["text"])

    def test_stop(self): self.stop()
    def test_stop_when_the_tool_does_not_react(self): self.stop(15, deaf=True)

    def stop(self, secs=5, **kw):
        self.env(sleep=60, **kw); self.post("folder", path=str(self.hdd)); self.post("backup", password=PW)
        self.until(lambda s: self.calls())  # the tool is really running
        self.assertIn("error", self.post("backup"))  # one task at a time
        self.post("cancel")
        self.assertEqual(self.until(lambda s: s["job"]["state"] != "running", secs)["job"]["state"], "stopped")
        self.post("dismiss")


if __name__ == "__main__":
    if sys.argv[1:2] == ["fixture"]:
        make_backup(Path(sys.argv[2]))
    else:
        unittest.main()
