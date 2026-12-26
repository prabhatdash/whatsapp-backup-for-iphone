"""Checks an INSTALLED copy of the app, with the Python that came with it. No iPhone needed.
  python.exe test_portable.py  APP_FOLDER  FIXTURE  EMPTY_FOLDER
FIXTURE is a pretend iPhone backup made on another computer with the openssl command."""
import http.client, json, os, shutil, sqlite3, sys, tempfile
from pathlib import Path
app, fixture, out = map(Path, sys.argv[1:4])
os.environ["CHATBACKUP_CONFIG"] = str(out / "config")
sys.path.insert(0, str(app))
import engine, server, system
assert Path(engine.__file__).parent == app, engine.__file__
print("python", sys.version.split()[0], sys.platform)

class Screen:
    result = None
    def step(self, t, d=""): print("  step:", t)
    def note(self, t): print("  note:", t)
    def done(self, *a): self.result = a
    def ask(self, *a): raise AssertionError(a)
    def __getattr__(self, n): return lambda *a: None

kek = bytes(range(32))
assert system.aes_unwrap(kek, bytes.fromhex("28C9F404C4B810F4CBCCB35CFB87F8263F5786E2D80ED326CBC7F0E71A99F43BFB988B9B7A02DD21")) \
    == bytes.fromhex("00112233445566778899AABBCCDDEEFF000102030405060708090A0B0C0D0E0F"); print("ok  key unwrap (RFC 3394)")
hdd = out / "My Drive \u00e9"; hdd.mkdir(parents=True); system.check_folder(hdd); root = engine.root_of(hdd)
snap = engine.carve(Screen(), fixture, root / "snapshots", "TEST", "correct horse")
b = engine.list_backups(root)[0]; assert b["counts"] == {"chats": 2, "messages": 5}, b; print("ok  separate WhatsApp data")
ui = Screen(); engine.verify(ui, root, snap.name, "correct horse"); assert "intact" in ui.result[0]; print("ok  check a backup")
try: engine.Keybag(engine.read_plist(snap / "TEST/Manifest.plist")["BackupKeyBag"], "wrong"); raise SystemExit("wrong password accepted")
except system.WrongPassword: print("ok  wrong password refused")
for t in ("idevicebackup2", "idevice_id", "ideviceinfo", "idevicepair"):
    r = system.run([system.tool(t), "-v" if t != "idevicepair" else "-h"]); assert r.returncode == 0, (t, r)
    print("ok  runs:", (r.stdout or r.stderr).decode().splitlines()[0])
assert engine.phone_ids() == [] or not system.WIN; print("ok  phone search; driver running:", system.driver_ready())
a, url = server.serve(); host = url.split("/")[2]
def get(path, token): c = http.client.HTTPConnection(host, timeout=20); c.request("GET", path, headers={"X-Token": token}); r = c.getresponse(); return r.status, r.read()
assert get("/api/state", "x")[0] == 403 and get("/", "")[0] == 200 and get("/app.js", "")[0] == 200
s = json.loads(get("/api/state", server.TOKEN)[1]); assert s["windows"] == system.WIN; print("ok  window's server:", s["phone"], "driver", s["driver"])
with system.keep_awake(): pass
print("ALL OK")
