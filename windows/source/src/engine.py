"""Backing up and restoring WhatsApp. No window code here: `ui` receives progress and
answers questions (see server.Job).

iOS cannot back up one app alone. So the whole iPhone is backed up into a working folder,
the WhatsApp part is copied out as a small, valid iOS backup of its own, and the working
folder is then removed unless the user chose to keep it.
"""
import hashlib
import json
import os
import plistlib
import re
import shutil
import signal
import sqlite3
import struct
import subprocess
import tempfile
import threading
from datetime import datetime
from pathlib import Path

import system
from system import Cancelled, Damaged, Fail, WrongPassword, aes_cbc, aes_unwrap, clone, fs_type, run, tool

CHUNK = 4 * 1024 * 1024
WHATSAPP = "net.whatsapp."
CHATS = {  # where each app keeps ChatStorage.sqlite; an iPhone can have both apps
    "WhatsApp": "AppDomainGroup-group.net.whatsapp.WhatsApp.shared",
    "WhatsApp Business": "AppDomainGroup-group.net.whatsapp.WhatsAppSMB.shared",
}
META = ("Info.plist", "Manifest.plist", "Status.plist", "Manifest.db")
GB = 1e9


# ---------------------------------------------------------------- encryption
PAD = b"\x10" * 16  # the padding block iOS adds after data that is a multiple of 16 bytes


def crypt_db(encrypt, key, src, dst, pad=False):
    """AES-CBC over a SQLite file. Encrypting adds PAD if asked; decrypting removes it.

    Returns whether there was padding. Database sizes are multiples of 512, so a
    trailing PAD block cannot be mistaken for data. The size in the backup's index is
    not used: iOS records it separately and it can differ for a database in use.
    """
    iv = bytes(16)
    with open(src, "rb") as i, open(dst, "w+b") as o:
        while chunk := i.read(CHUNK):
            res = aes_cbc(encrypt, key, chunk, iv)
            iv = (res if encrypt else chunk)[-16:]
            o.write(res)
        if encrypt:
            if pad:
                o.write(aes_cbc(True, key, PAD, iv))
            return pad
        end = o.tell()
        if end % 512 != 16:
            return False
        o.seek(end - 16)
        if o.read() != PAD:
            return False
        o.truncate(end - 16)
        return True


class Keybag:
    def __init__(self, blob, password):
        head, classes, cur = {}, [], None
        pos = 0
        while pos + 8 <= len(blob):
            tag, n = blob[pos:pos + 4], struct.unpack(">I", blob[pos + 4:pos + 8])[0]
            val = blob[pos + 8:pos + 8 + n]
            pos += 8 + n
            if tag == b"UUID" and b"UUID" in head:
                cur = {}
                classes.append(cur)
            (head if cur is None else cur)[tag] = val
        num = lambda b: int.from_bytes(b, "big")
        k = password.encode()
        if b"DPSL" in head:
            k = hashlib.pbkdf2_hmac("sha256", k, head[b"DPSL"], num(head[b"DPIC"]), 32)
        k = hashlib.pbkdf2_hmac("sha1", k, head[b"SALT"], num(head[b"ITER"]), 32)
        self.keys = {num(c[b"CLAS"]): aes_unwrap(k, c[b"WPKY"])
                     for c in classes if b"WPKY" in c and num(c[b"WRAP"]) & 2}

    def unwrap(self, blob):
        """blob = little-endian protection class + wrapped key"""
        cls = struct.unpack("<I", blob[:4])[0]
        if cls not in self.keys:
            raise Fail(f"The backup has no key for protection class {cls}.")
        return aes_unwrap(self.keys[cls], blob[4:])


# ---------------------------------------------------------------- iOS backup folder
def read_plist(path):
    try:
        with open(path, "rb") as f:
            return plistlib.load(f)
    except FileNotFoundError:
        raise Fail(f"{path} is missing; this is not a complete backup.")


class Backup:
    """An iOS backup directory; decrypts its Manifest.db into `tmp`."""

    def __init__(self, path, tmp, password=None):
        self.path = Path(path)
        self.manifest = read_plist(self.path / "Manifest.plist")
        self.status = read_plist(self.path / "Status.plist")
        if self.status.get("SnapshotState") != "finished":
            raise Fail("The iPhone backup did not finish. Start the backup again.")
        self.encrypted = bool(self.manifest.get("IsEncrypted"))
        self.db = Path(tmp) / f"manifest-{os.urandom(4).hex()}.db"
        if self.encrypted:
            self.bag = Keybag(self.manifest["BackupKeyBag"], password or "")
            self.dbkey = self.bag.unwrap(self.manifest["ManifestKey"])
            self.padded = crypt_db(False, self.dbkey, self.path / "Manifest.db", self.db)
        else:
            shutil.copyfile(self.path / "Manifest.db", self.db)

    def rows(self):
        con = sqlite3.connect(self.db)
        try:
            return con.execute(
                "SELECT fileID, domain, relativePath, flags, file FROM Files "
                "WHERE instr(domain, ?) > 0", (WHATSAPP,)).fetchall()
        except sqlite3.DatabaseError as e:
            raise Fail(f"The backup's file index is unreadable: {e}")
        finally:
            con.close()

    def blob(self, file_id):
        return self.path / file_id[:2] / file_id

    @staticmethod
    def record(raw):
        """Decode the archived MBFile: (size, wrapped encryption key or None)."""
        p = plistlib.loads(raw)
        obj = p["$objects"]
        root = obj[p["$top"]["root"].data]
        key = root.get("EncryptionKey")
        if key is not None:
            key = obj[key.data]
            key = key["NS.data"] if isinstance(key, dict) else key
        return root.get("Size", 0), key

    def odd_size(self, row):
        """Does the stored file's size disagree with the size in the backup's index?"""
        size, stored = self.record(row[4])[0], self.blob(row[0]).stat().st_size
        return stored not in ((size // 16 + 1) * 16, size) if self.encrypted else stored != size

    def extract_db(self, row, dst):
        if self.encrypted:
            crypt_db(False, self.bag.unwrap(self.record(row[4])[1]), self.blob(row[0]), dst)
        else:
            shutil.copyfile(self.blob(row[0]), dst)


def count_chats(ui, backup, rows, tmp):
    """Open every backed-up chat database to prove it is readable. Returns the total counts,
    or None if there was no room to open them."""
    found = [(app, r) for app, domain in CHATS.items() for r in rows
             if r[1] == domain and r[2] == "ChatStorage.sqlite"]
    if not found:
        raise Fail("There are no WhatsApp chats in this backup. "
                   "Is WhatsApp or WhatsApp Business installed and set up on this iPhone?")
    size = max(backup.blob(r[0]).stat().st_size for _, r in found)  # they are opened one at a time
    if shutil.disk_usage(tmp).free < size + 500e6:
        ui.note("There was too little free space on this computer to test-open the chats.")
        return None
    counts = [open_chats(backup, app, r, tmp) for app, r in found]
    return {k: sum(c[k] for c in counts) for k in ("chats", "messages")}


def open_chats(backup, app, row, tmp):
    """Test-open the chat database of one app and count what is in it."""
    dst = Path(tmp) / "chat.sqlite"
    try:
        backup.extract_db(row, dst)
        con = sqlite3.connect(f"{dst.as_uri()}?immutable=1", uri=True)
        try:
            check = con.execute("PRAGMA quick_check(1)").fetchone()[0]
            if check != "ok":
                raise Damaged(f"The backed-up {app} chat database is damaged: {check}")
            return {"chats": con.execute("SELECT count(*) FROM ZWACHATSESSION").fetchone()[0],
                    "messages": con.execute("SELECT count(*) FROM ZWAMESSAGE").fetchone()[0]}
        except sqlite3.DatabaseError as e:
            raise Damaged(f"The backed-up {app} chat database cannot be read: {e}")
        finally:
            con.close()
    finally:
        dst.unlink(missing_ok=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            h.update(chunk)
    return h.hexdigest()


def copy_hashed(src, dst):
    """Copy (instantly where the disk can) and return the SHA-256 of the data."""
    if clone(src, dst):
        return sha256(dst)
    h = hashlib.sha256()
    with open(src, "rb") as i, open(dst, "wb") as o:
        while chunk := i.read(CHUNK):
            h.update(chunk)
            o.write(chunk)
    return h.hexdigest()


def carve(ui, full, dest_parent, udid, password, label=""):
    """Create a WhatsApp-only backup from a full one. Returns the snapshot folder."""
    with tempfile.TemporaryDirectory(prefix="chatbackup-") as tmp:
        src = Backup(full, tmp, password)
        rows = src.rows()
        counts = count_chats(ui, src, rows, tmp)

        files, need, odd = [], 0, []
        for r in rows:
            if r[3] != 1:  # 1 = regular file; directories and links have no blob
                continue
            if src.blob(r[0]).exists():
                files.append(r[0])
                need += src.blob(r[0]).stat().st_size
                if src.odd_size(r):
                    odd.append(r[2])
            elif src.record(r[4])[0] > 0:
                raise Fail(f"The phone backup is incomplete ({r[2]} is missing). "
                           "Start the backup again.")
        media = [n for n in odd if n.lower().endswith((".jpg", ".jpeg", ".png", ".heic", ".mp4", ".mov", ".opus"))]
        if media:  # databases in use differ normally; photos and videos should not
            ui.note(f"{len(media)} photos, videos or voice notes have an unexpected size, e.g. {media[0]}.")
        dest_parent.mkdir(parents=True, exist_ok=True)
        if fs_type(dest_parent) != "apfs" and shutil.disk_usage(dest_parent).free < need * 1.02:
            raise Fail(f"The backup location needs {need / GB:.1f} GB free to save the WhatsApp files.")

        name = datetime.now().strftime("%Y-%m-%d_%H%M%S") + (f"_{label}" if label else "")
        work, final = dest_parent / f".partial-{name}", dest_parent / name
        out = work / udid
        out.mkdir(parents=True)
        try:
            hashes = {}
            for n, fid in enumerate(files, 1):
                ui.check()
                rel = f"{fid[:2]}/{fid}"
                (out / fid[:2]).mkdir(exist_ok=True)
                hashes[rel] = copy_hashed(src.blob(fid), out / rel)
                ui.progress(n / len(files))

            con = sqlite3.connect(src.db, isolation_level=None)
            con.execute("PRAGMA journal_mode=DELETE")
            con.execute("DELETE FROM Files WHERE instr(domain, ?) = 0", (WHATSAPP,))
            con.execute("VACUUM")
            con.close()
            if src.encrypted:
                crypt_db(True, src.dbkey, src.db, out / "Manifest.db", src.padded)
            else:
                shutil.copyfile(src.db, out / "Manifest.db")

            only_wa = lambda d: {k: v for k, v in d.items() if WHATSAPP in k}
            man = dict(src.manifest)
            man["Applications"] = only_wa(man.get("Applications", {}))
            info = read_plist(full / "Info.plist")
            info["Applications"] = only_wa(info.get("Applications", {}))
            info["Installed Applications"] = [
                a for a in info.get("Installed Applications", []) if WHATSAPP in a]
            for fn, data in (("Manifest.plist", man), ("Info.plist", info)):
                with open(out / fn, "wb") as f:
                    plistlib.dump(data, f)
            shutil.copyfile(full / "Status.plist", out / "Status.plist")
            for fn in META:
                hashes[fn] = sha256(out / fn)

            with open(work / "snapshot.json", "w", encoding="utf-8") as f:
                f.write(json.dumps({
                    "label": label,
                    "udid": udid, "created": datetime.now().isoformat(timespec="seconds"),
                    "device": info.get("Device Name", "iPhone"),
                    "ios": info.get("Product Version", "?"),
                    "encrypted": src.encrypted, "bytes": need, "counts": counts,
                    "sha256": hashes}))
                f.flush()
                os.fsync(f.fileno())  # the backup is useless without it, and drives get unplugged early

            # Read the finished snapshot back exactly as a restore would.
            again = Backup(out, tmp, password)
            if len(again.rows()) != len(rows):
                raise Fail("The new backup failed its self-check.")
            for fid in files:
                if (out / fid[:2] / fid).stat().st_size != src.blob(fid).stat().st_size:
                    raise Fail("The new backup failed its self-check.")
            work.rename(final)
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)
            raise
    return final


def snapshots(root):
    return sorted((p.parent for p in root.glob("snapshots/*/snapshot.json")
                   if not p.parent.name.startswith(".")), key=lambda p: p.name)


def valid_details(m):
    """Does this look like what carve() wrote? `udid` becomes part of a path, so it is checked strictly."""
    if not isinstance(m, dict) or not all(isinstance(m.get(k), str) for k in ("udid", "created", "device", "ios")):
        return False
    counts = m.get("counts")
    return (re.fullmatch(r"[0-9A-Za-z-]+", m["udid"]) is not None
            and isinstance(m.get("bytes"), int) and isinstance(m.get("sha256"), dict)
            and (counts is None or isinstance(counts, dict)
                 and all(isinstance(counts.get(k), int) for k in ("chats", "messages"))))


def meta(snap):
    """The details saved with a snapshot. Raises Fail if they are damaged."""
    try:
        m = json.loads((snap / "snapshot.json").read_text(encoding="utf-8"))
    except ValueError:  # not JSON, or not even text
        m = None
    if not valid_details(m):
        raise Fail("The details of this backup (snapshot.json) are damaged, so it cannot be checked or restored. "
                   "Nothing was deleted. Use another backup.")
    return m


def check_hashes(ui, snap):
    m = meta(snap)
    bad = []
    for n, (rel, want) in enumerate(m["sha256"].items(), 1):
        ui.check()
        p = snap / m["udid"] / rel
        if not p.exists() or sha256(p) != want:
            bad.append(rel)
        ui.progress(n / len(m["sha256"]))
    if bad:
        raise Damaged(f"This backup is damaged: {len(bad)} {'file is' if len(bad) == 1 else 'files are'} "
                      "missing or changed. Use another backup.")
    return m


# ---------------------------------------------------------------- backup location
def root_of(folder):
    """The WhatsAppBackups folder inside the chosen location (or the location itself)."""
    folder = Path(folder)
    return folder if folder.name == "WhatsAppBackups" else folder / "WhatsAppBackups"


_cache = {}


def summary(snap):
    """What the list shows about one snapshot. One with damaged details is still listed, as such."""
    label = "before-restore" if snap.name.endswith("before-restore") else ""
    try:
        m = meta(snap)
    except Fail:
        try:  # the folder name also has the date
            created = datetime.strptime(snap.name[:17], "%Y-%m-%d_%H%M%S").isoformat()
        except ValueError:
            created = None
        return {"name": snap.name, "label": label, "created": created, "damaged": True}
    m["files"] = len(m.pop("sha256"))
    return {**m, "name": snap.name, "label": m.get("label") or label}


def list_backups(root):
    """Newest first. A problem with one backup never hides the others."""
    out = []
    for snap in reversed(snapshots(root)):
        f = snap / "snapshot.json"
        try:
            s = f.stat()
            key = (str(f), s.st_mtime_ns, s.st_size)
            if key not in _cache:
                _cache[key] = summary(snap)
            out.append(_cache[key])
        except OSError:
            if not root.is_dir():  # the drive was disconnected: that is not damage
                raise
            out.append({"name": snap.name, "label": "", "created": None, "damaged": True})  # not cached: try again
    return out


# ---------------------------------------------------------------- iPhone
def props(udid, domain=None):
    r = run([tool("ideviceinfo"), "-u", udid, "-x", *(["-q", domain] if domain else [])])
    try:
        return plistlib.loads(r.stdout)
    except Exception:
        return {}


def phone_ids():
    # Same phone over USB only; Wi-Fi is too slow and drops out.
    return list(dict.fromkeys(run([tool("idevice_id"), "-l"]).stdout.decode().split()))


def phone_status(pair=True):
    """{'state': none|many|trust|denied|locked|ready, ...}"""
    ids = phone_ids()
    if not ids:
        return {"state": "none"}
    if len(ids) > 1:
        return {"state": "many"}
    u = ids[0]
    if run([tool("idevicepair"), "-u", u, "validate"]).returncode:
        if not pair:
            return {"state": "denied", "udid": u}
        r = run([tool("idevicepair"), "-u", u, "pair"])
        if r.returncode:
            text = (r.stdout + r.stderr).decode(errors="replace").lower()
            return {"state": "locked" if "passcode" in text else "denied" if "denied" in text
                    else "trust", "udid": u}
    p = props(u)
    if not p.get("ProductVersion"):
        return {"state": "locked", "udid": u}
    return {"state": "ready", "udid": u, "name": p.get("DeviceName", "iPhone"),
            "ios": p["ProductVersion"],
            "encrypted": props(u, "com.apple.mobile.backup").get("WillEncrypt") is True}


def need_phone():
    s = phone_status()
    if s["state"] != "ready":
        raise Fail({"none": "No iPhone was found. Connect it with a USB cable and unlock it.",
                    "many": "More than one iPhone or iPad is connected. Leave only one connected.",
                    }.get(s["state"], "Unlock the iPhone, tap Trust if it asks, and try again."))
    return s


ERRORS = [
    (rb"ErrorCode 106|[Ii]nsufficient free disk space on dev", "The iPhone does not have enough free space."),
    (rb"ErrorCode 105|[Ii]nsufficient free disk space on drive", "The backup location is full."),
    (rb"ErrorCode 208|[Dd]evice locked", "The iPhone was locked. Unlock it, keep it unlocked until copying starts, and try again."),
    (rb"ErrorCode 207|ErrorCode 209|[Ii]nvalid password", "The iPhone did not accept the backup password."),
    (rb"Find My", "Turn off Find My iPhone in Settings, then try again."),
    (rb"[Cc]ould not (receive|connect)|ErrorCode -?(256|4)\b|unplugged|No device found",
     "The connection to the iPhone was lost. Check the cable and try again."),
]


def stop(p, patience=10):
    """Ask the tool to end cleanly; end it by force if it does not."""
    if system.WIN:
        return p.terminate()
    p.send_signal(signal.SIGINT)
    t = threading.Timer(patience, p.kill)
    t.daemon = True
    t.start()


def engine(ui, udid, *cmd, env=None):
    """Run idevicebackup2, passing its progress on. Passwords go through the environment,
    never the command line, where other programs could see them."""
    e = {k: v for k, v in os.environ.items() if not k.startswith("BACKUP_PASSWORD")}
    e.update(env or {})
    p = subprocess.Popen([tool("idevicebackup2"), "-u", udid, *map(str, cmd)], env=e,
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         **system.QUIET)
    ui.on_cancel(lambda: stop(p))
    tail = b""
    try:
        while chunk := os.read(p.stdout.fileno(), 65536):
            tail = (tail + chunk)[-20000:]
            if b"Waiting for passcode" in chunk:
                ui.hint("Enter the passcode on the iPhone now.")
            if m := re.findall(rb"(\d+)% Finished", chunk):
                ui.progress(int(m[-1]) / 100)
                ui.hint("")
    finally:
        ui.on_cancel(None)
        p.stdout.close()
        rc = p.wait()
    if ui.cancelled():
        raise Cancelled("Stopped.")
    if rc:
        ui.log(tail[-3000:].decode(errors="replace"))
        for pattern, text in ERRORS:
            if re.search(pattern, tail):
                raise Fail(text)
        lines = [x for x in re.split(r"[\r\n]+", tail.decode(errors="replace"))
                 if "rror" in x or "ailed" in x]
        raise Fail("The iPhone stopped the process. " + (lines[-1].strip() if lines else f"(code {rc})"))


def open_password(ui, folder, password, why):
    """Return a password that opens the backup in `folder`, asking until one does."""
    man = read_plist(Path(folder) / "Manifest.plist")
    if not man.get("IsEncrypted"):
        return None
    wrong = False
    while True:
        if password:
            try:
                Keybag(man["BackupKeyBag"], password)
                return password
            except WrongPassword:
                wrong = True
        password = ui.ask("password", ("That password is not correct. " if wrong else "") + why)


def back_up_phone(ui, root, phone):
    work = root / "working"
    work.mkdir(parents=True, exist_ok=True)
    udid = phone["udid"]
    if not (work / udid / "Manifest.db").exists():
        d = props(udid, "com.apple.disk_usage")
        used = d.get("TotalDataCapacity", 0) - d.get("AmountDataAvailable", 0)
        free = shutil.disk_usage(work).free
        if used > free and not ui.ask(
                "confirm", f"The iPhone holds {used / GB:.0f} GB and this location has {free / GB:.0f} GB free. "
                "It may still fit, because apps themselves are not copied. Continue?"):
            raise Cancelled("Stopped. Nothing was changed.")
    ui.step("Copying the iPhone", "This is the long part. The first time can take several hours. "
            "Keep the iPhone connected.")
    ui.hint("If the iPhone asks for its passcode, enter it.")
    engine(ui, udid, "backup", work)
    if read_plist(work / udid / "Status.plist").get("SnapshotState") != "finished":
        raise Fail("The iPhone backup did not finish. Start it again; it continues from the files already copied.")
    return work / udid


def make_backup(ui, root, phone, password, keep_working=False, label=""):
    udid = phone["udid"]
    full = back_up_phone(ui, root, phone)
    pw = open_password(ui, full, password, "Enter the backup password set on this iPhone. It is the one "
                       "chosen here, in Finder or in iTunes when backup encryption was turned on.")
    ui.step("Separating the WhatsApp data")
    snap = carve(ui, full, root / "snapshots", udid, pw, label)
    if not keep_working:
        ui.step("Removing the temporary copy of the iPhone")
        shutil.rmtree(full, ignore_errors=True)  # only ever root/working/<udid>, made above
        if full.exists():
            ui.note(f"Some temporary files could not be removed: {full}")
    return snap


def backup(ui, root, password=None, new_password=None, keep_working=False):
    ui.step("Checking the iPhone")
    system.check_folder(root.parent)
    phone = need_phone()
    if new_password and not phone["encrypted"]:
        ui.step("Turning on the backup password", "Enter the passcode on the iPhone when it asks.")
        engine(ui, phone["udid"], "encryption", "on", env={"BACKUP_PASSWORD_NEW": new_password})
        phone = need_phone()
        if not phone["encrypted"]:
            raise Fail("The iPhone did not turn on the backup password. Unlock it and try again.")
        password = new_password
    snap = make_backup(ui, root, phone, password, keep_working)
    c = meta(snap)["counts"]
    ui.done("Backup finished", (f"{c['chats']:,} chats and {c['messages']:,} messages are saved, with their "
            "photos, videos and voice notes." if c else "The WhatsApp files are saved."), str(snap))


def find(root, name):
    for s in snapshots(root):
        if s.name == name:
            return s
    raise Fail("That backup is no longer in this location.")


def verify(ui, root, name, password=None):
    snap = find(root, name)
    ui.step("Checking every file in this backup", "On a slow drive this can take a while.")
    m = check_hashes(ui, snap)
    folder = snap / m["udid"]
    pw = open_password(ui, folder, password, "Enter the password of this backup.")
    ui.step("Opening the saved chats")
    with tempfile.TemporaryDirectory(prefix="chatbackup-") as tmp:
        b = Backup(folder, tmp, pw)
        count_chats(ui, b, b.rows(), tmp)
    ui.done("This backup is intact", f"All {len(m['sha256']):,} files match and the chats can be opened.", None)


def version(s):
    return tuple(int(x) for x in str(s).split(".") if x.isdigit())


def restore(ui, root, name, password=None, has_chats=True, check_files=True, keep_working=False):
    """has_chats: the iPhone's current WhatsApp is saved first, so the restore can be undone."""
    ui.step("Checking the iPhone")
    snap = find(root, name)
    m = meta(snap)
    folder = snap / m["udid"]
    phone = need_phone()
    udid = phone["udid"]
    if version(m["ios"]) > version(phone["ios"]):
        raise Fail(f"This backup is from iOS {m['ios']} but the iPhone has iOS {phone['ios']}. "
                   "Update the iPhone first, then try again.")
    if props(udid, "com.apple.fmip").get("IsAssociated") is True:
        raise Fail("Find My iPhone is on, and iOS refuses a restore while it is, to protect stolen iPhones. "
                   "On the iPhone open Settings, tap your name, then Find My, and turn off Find My iPhone. "
                   "If the iPhone makes you wait, turn off Stolen Device Protection first, in Settings, "
                   "Face ID & Passcode. Turn both on again after the restore.")
    room = props(udid, "com.apple.disk_usage").get("AmountDataAvailable")
    if room is not None and room < m["bytes"]:
        raise Fail(f"The iPhone has {room / GB:.1f} GB free and this restore needs about {m['bytes'] / GB:.1f} GB. "
                   "Free some space on the iPhone and try again. Nothing was changed.")
    if m["udid"] != udid and not ui.ask(
            "confirm", f"This backup is from a different iPhone: {m['device']}. The connected one is {phone['name']}. "
            "Its WhatsApp would get the chats of the other iPhone. This is right only if you are moving to a new "
            "iPhone and use the same phone number. Continue?"):
        raise Cancelled("Stopped. Nothing was changed on the iPhone.")
    pw = open_password(ui, folder, password, "Enter the password of this backup.")
    if check_files:
        ui.step("Checking every file in the backup", "On a slow drive this can take a while.")
        try:
            check_hashes(ui, snap)
        except Damaged as e:
            raise Damaged(f"{e} Nothing on the iPhone was changed.")
    safety = None
    if has_chats:
        system.check_folder(root.parent)
        if not phone["encrypted"] and not ui.ask(
                "confirm", "The iPhone's current WhatsApp is saved first, so you can go back to it. This iPhone has no "
                "backup password, so that copy will not be protected. Continue?"):
            raise Cancelled("Stopped. Nothing was changed on the iPhone.")
        safety = make_backup(ui, root, phone, pw, keep_working, "before-restore")
    if not ui.ask("confirm", "Ready to restore. WhatsApp chats now on the iPhone are replaced by the backup. Other "
                  "apps are not part of it. The iPhone restarts at the end. Close WhatsApp on the iPhone, then continue."):
        raise Cancelled("Stopped. Nothing was changed on the iPhone.")
    ui.step("Restoring WhatsApp to the iPhone", "Do not unplug or use the iPhone until this is finished.")
    # No --remove: iOS is told to keep everything that is not in the backup.
    try:
        engine(ui, udid, "-s", m["udid"], "restore", "--skip-apps", snap,
               env={"BACKUP_PASSWORD": pw} if pw else None)
    except Fail as e:
        if safety:
            raise type(e)(f"{e} The state before this restore is saved in the list of backups.")
        raise
    ui.done("Restore finished", "The iPhone is restarting. After that, open WhatsApp and log in with the same phone "
            "number. If the chats do not appear, do not delete WhatsApp; use Restore again. When the chats are back, turn on "
            "Find My iPhone and Stolen Device Protection again.", None)
