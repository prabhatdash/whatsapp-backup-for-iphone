"""Everything that differs between macOS and Windows."""
import contextlib
import ctypes
import hashlib
import os
import plistlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

WIN = sys.platform == "win32"
APP = "Chat Backup for iPhone"


class Fail(Exception):
    """An expected problem, shown to the user as it is."""
    title = "This did not finish"


class WrongPassword(Fail):
    pass


class Damaged(Fail):
    """A check did finish, and found that files of a backup are missing, changed or unreadable."""
    title = "Damage found"


class Cancelled(Fail):
    pass


HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
if WIN:
    CONFIG = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ChatBackup"
else:
    CONFIG = Path.home() / "Library/Application Support/ChatBackup"
CONFIG = Path(os.environ.get("CHATBACKUP_CONFIG", CONFIG))
TOOLS = Path(os.environ.get("CHATBACKUP_TOOLS", HERE / "tools"))


def tool(name):
    p = TOOLS / (name + (".exe" if WIN else ""))
    if not p.exists():
        raise Fail(f"A part of this app is missing ({p.name}). Install the app again.")
    return str(p)


# No black console windows on Windows.
QUIET = {"creationflags": 0x08000000} if WIN else {}


def run(args, timeout=30, **kw):
    try:
        return subprocess.run(args, capture_output=True, timeout=timeout,
                              stdin=subprocess.DEVNULL, **QUIET, **kw)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, b"", b"timed out")


# ------------------------------------------------------------ AES
if WIN:
    _b = ctypes.WinDLL("bcrypt")
    _vp, _ul = ctypes.c_void_p, ctypes.c_ulong
    _b.BCryptOpenAlgorithmProvider.argtypes = [ctypes.POINTER(_vp), ctypes.c_wchar_p, ctypes.c_wchar_p, _ul]
    _b.BCryptSetProperty.argtypes = [_vp, ctypes.c_wchar_p, _vp, _ul, _ul]
    _b.BCryptGenerateSymmetricKey.argtypes = [_vp, ctypes.POINTER(_vp), _vp, _ul, ctypes.c_char_p, _ul, _ul]
    _b.BCryptDestroyKey.argtypes = [_vp]
    for _f in (_b.BCryptEncrypt, _b.BCryptDecrypt):
        _f.argtypes = [_vp, ctypes.c_char_p, _ul, _vp, _vp, _ul, _vp, _ul, ctypes.POINTER(_ul), _ul]

    def _alg(mode):
        h = _vp()
        w = ctypes.create_unicode_buffer(mode)
        if _b.BCryptOpenAlgorithmProvider(ctypes.byref(h), "AES", None, 0) or \
                _b.BCryptSetProperty(h, "ChainingMode", w, ctypes.sizeof(w), 0):
            raise Fail("Windows encryption support is not available.")
        return h

    _CBC, _ECB = _alg("ChainingModeCBC"), _alg("ChainingModeECB")

    def _aes(encrypt, key, data, iv=None):
        k, n, out = _vp(), _ul(), ctypes.create_string_buffer(len(data))
        if _b.BCryptGenerateSymmetricKey(_CBC if iv else _ECB, ctypes.byref(k), None, 0, key, len(key), 0):
            raise Fail("AES key setup failed.")
        try:
            ivb = ctypes.create_string_buffer(iv, 16) if iv else None
            fn = _b.BCryptEncrypt if encrypt else _b.BCryptDecrypt
            rc = fn(k, data, len(data), None, ivb, 16 if iv else 0, out, len(data), ctypes.byref(n), 0)
        finally:
            _b.BCryptDestroyKey(k)
        if rc or n.value != len(data):
            raise Fail("AES operation failed; the backup file may be damaged.")
        return out.raw
else:
    _lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
    _sz, _p = ctypes.c_size_t, ctypes.c_char_p
    _lib.CCCrypt.argtypes = [ctypes.c_uint32] * 3 + [_p, _sz, _p, _p, _sz, _p, _sz, ctypes.POINTER(_sz)]
    _lib.clonefile.argtypes = [_p, _p, ctypes.c_uint32]

    def _aes(encrypt, key, data, iv=None):
        out, n = ctypes.create_string_buffer(len(data)), _sz()
        rc = _lib.CCCrypt(0 if encrypt else 1, 0, 0 if iv else 2, key, len(key), iv, data, len(data),
                          out, len(data), ctypes.byref(n))
        if rc or n.value != len(data):
            raise Fail("AES operation failed; the backup file may be damaged.")
        return out.raw


def aes_cbc(encrypt, key, data, iv=bytes(16)):
    return _aes(encrypt, key, data, iv) if data else b""


def aes_unwrap(kek, wrapped):
    """RFC 3394 key unwrap."""
    n = len(wrapped) // 8 - 1
    a, r = wrapped[:8], [wrapped[i * 8:i * 8 + 8] for i in range(1, n + 1)]
    for j in range(5, -1, -1):
        for i in range(n - 1, -1, -1):
            t = (int.from_bytes(a, "big") ^ (n * j + i + 1)).to_bytes(8, "big")
            b = _aes(False, kek, t + r[i])
            a, r[i] = b[:8], b[8:]
    if a != b"\xa6" * 8:
        raise WrongPassword("That backup password is not correct.")
    return b"".join(r)


# ------------------------------------------------------------ disks and files
def clone(src, dst):
    """Instant copy where the disk supports it (APFS)."""
    return not WIN and _lib.clonefile(os.fsencode(src), os.fsencode(dst), 0) == 0


def fs_type(path):
    path = Path(path).resolve()
    if WIN:
        buf = ctypes.create_unicode_buffer(64)
        ok = ctypes.windll.kernel32.GetVolumeInformationW(
            ctypes.c_wchar_p(path.anchor.rstrip("\\") + "\\"), None, 0, None, None, None, buf, 64)
        return buf.value.lower() if ok else "?"
    while not os.path.ismount(path):
        path = path.parent
    try:
        return plistlib.loads(run(["/usr/sbin/diskutil", "info", "-plist", str(path)]).stdout
                              ).get("FilesystemType", "?")
    except Exception:
        return "?"


def check_folder(folder):
    """Can backups be stored here? Raises Fail with the reason if not."""
    folder = Path(folder)
    if not folder.is_dir():
        raise Fail("That folder is not available. If it is on an external drive, connect the drive.")
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix=".chatbackup-"):
            pass
    except OSError:
        raise Fail("This location cannot be written to."
                   + ("" if WIN else " Drives in Windows (NTFS) format are read-only on a Mac "
                      "unless the drive maker's NTFS driver is installed. "
                      "Choose another location, or a drive in exFAT or APFS format."))
    if fs_type(folder) in ("msdos", "fat32", "fat"):
        raise Fail("This drive is in FAT32 format, which cannot hold files over 4 GB. "
                   "Choose a drive in exFAT, NTFS or APFS format.")


@contextlib.contextmanager
def keep_awake():
    if WIN:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
        try:
            yield
        finally:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
    else:
        p = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])
        try:
            yield
        finally:
            p.terminate()
            p.wait()


def reveal(path):
    if WIN:
        os.startfile(str(path))
    else:
        subprocess.Popen(["/usr/bin/open", str(path)])


def choose_folder():
    """Native folder window (the Mac window shows its own; this is for Windows)."""
    if not WIN:
        r = run(["/usr/bin/osascript", "-e",
                 'POSIX path of (choose folder with prompt "Choose where to keep your backups")'], timeout=600)
        return r.stdout.decode().strip() or None
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8;Add-Type -AssemblyName System.Windows.Forms;"
              "$o=New-Object Windows.Forms.Form;$o.TopMost=$true;$o.ShowInTaskbar=$false;"
              "$d=New-Object Windows.Forms.FolderBrowserDialog;"
              "$d.Description='Choose where to keep your backups';"
              "if($d.ShowDialog($o) -eq 'OK'){[Console]::Write($d.SelectedPath)}")
    r = run([powershell(), "-NoProfile", "-STA", "-Command", script], timeout=600)
    return r.stdout.decode("utf-8", "replace").strip() or None


def powershell():
    return str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe")


# ------------------------------------------------------------ iPhone driver (Windows only)
# Apple's own package, from Apple's own server. The checksum pins this exact file.
DRIVER_URL = ("https://swcdn.apple.com/content/downloads/20/49/047-76422/"
              "qcw2a7028lr8yp4rdkrfyzkvlhi9q1gg2g/AppleMobileDeviceSupport64.msi")
DRIVER_SHA256 = "b60533fb54e7bd81ffc52d99678a9cce04e58cb54a76281bd7b1309f20d360e9"
DRIVER_SIZE = 40308736


def driver_ready():
    """macOS has iPhone support built in. On Windows, Apple's service listens on this port."""
    if not WIN:
        return True
    try:
        socket.create_connection(("127.0.0.1", 27015), 0.4).close()
        return True
    except OSError:
        return False


def download(url, dst, want, on_progress, cancelled=lambda: False):
    """Fetch with Windows' own curl, which uses the certificates Windows trusts."""
    curl = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/curl.exe" if WIN else "/usr/bin/curl"
    p = subprocess.Popen([str(curl), "-sSfL", "--proto", "=https", "--retry", "3", "--connect-timeout", "20",
                          "-o", str(dst), url], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **QUIET)
    while p.poll() is None:
        if cancelled():
            p.kill()
            p.wait()
            raise Cancelled("Stopped.")
        if Path(dst).exists():
            on_progress(min(1, Path(dst).stat().st_size / DRIVER_SIZE))
        time.sleep(0.3)
    if p.returncode:
        raise Fail("The driver could not be downloaded. Check the internet connection and try again. "
                   "You can also install the free app Apple Devices from the Microsoft Store and open it once.")
    if hashlib.sha256(Path(dst).read_bytes()).hexdigest() != want:
        raise Fail("The downloaded driver did not match Apple's file, so it was not installed.")


def install_driver(ui):
    """Called only after the user has pressed Install."""
    if not WIN:
        return
    sysdir = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    with tempfile.TemporaryDirectory(prefix="chatbackup-") as tmp:
        msi = Path(tmp) / "AppleMobileDeviceSupport64.msi"
        ui.step("Downloading Apple's iPhone driver")
        download(DRIVER_URL, msi, DRIVER_SHA256, ui.progress, ui.cancelled)
        ui.step("Installing the driver", "Windows will ask for permission. Choose Yes.")
        # -Verb RunAs shows the Windows permission prompt.
        q = str(msi).replace("'", "''")
        ps = (f"try{{$p=Start-Process -FilePath '{sysdir}\\msiexec.exe' -ArgumentList '/i \"{q}\" /qn /norestart' "
              "-Verb RunAs -Wait -PassThru -ErrorAction Stop;exit $p.ExitCode}catch{exit 1602}")
        rc = run([powershell(), "-NoProfile", "-Command", ps], timeout=900).returncode
    if rc == 1602:
        raise Fail("The driver was not installed because permission was not given.")
    if rc not in (0, 1638, 3010):  # 1638: a version is already there; 3010: restart needed
        raise Fail(f"Windows could not install the driver (code {rc}). Restart the PC and try again.")
    ui.step("Starting the driver")
    for _ in range(40):
        if driver_ready():
            return
        time.sleep(0.5)
    raise Fail("The driver is installed but has not started. Restart the PC, then open this app again.")
