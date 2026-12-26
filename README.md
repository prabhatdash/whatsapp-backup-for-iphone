# Chat Backup for iPhone

A desktop app for macOS and Windows that saves an iPhone's WhatsApp chats, photos, videos, and voice notes to a folder or external drive, and restores them to an iPhone when needed.

Developed by [Prabhat Das](https://github.com/prabhatdash). Current version: **1.1.0**.

## Why this app matters

WhatsApp conversations can contain family memories, work discussions, documents, and voice messages that are difficult to replace. Keeping a separate backup gives you another recovery option before replacing, resetting, or repairing an iPhone.

This app gives you control over where that copy lives. You can keep backups on your computer or an external drive without creating an account or uploading your conversations to a cloud service. Dated snapshots let you retain more than one point in time, and the Check action can detect missing or changed files and test whether the saved chat database can be opened.

Use these backups alongside another recovery option, such as WhatsApp's own iCloud backup. A successful integrity check is useful evidence that a backup is readable; it does not guarantee that every iPhone and iOS version will accept a restore.

## Features

- Back up WhatsApp chats and their associated media over USB.
- Save dated snapshots in a folder or external drive of your choice.
- Use an existing iPhone backup password or enable backup encryption before copying.
- Check saved files against SHA-256 checksums and open the chat database for validation.
- Restore a saved snapshot, with a backup of current chats first when you identify the destination as having chats.
- Reuse an interrupted working copy on the next backup attempt.
- Keep the full working copy optionally to speed up later backups.
- See device status, progress, cancellation controls, and readable error messages.

## Download and install

The supplied installers are included in this repository:

| Platform | Installer | Requirements | Full instructions |
| --- | --- | --- | --- |
| macOS | [Chat-Backup-for-iPhone-1.1.0.dmg](macos/build/Chat-Backup-for-iPhone-1.1.0.dmg) | macOS 12 or later; Apple silicon or Intel | [Mac guide](macos/source/README-Mac.txt) |
| Windows | [Chat-Backup-for-iPhone-1.1.0.msi](windows/build/Chat-Backup-for-iPhone-1.1.0.msi) | Windows 10 or 11, 64-bit | [Windows guide](windows/source/README-Windows.txt) |

On the installer page, use GitHub's download button to save the file. [SHA256SUMS](SHA256SUMS) records the checksums of the supplied installers.

On macOS, open the DMG and drag the app into Applications. The supplied app is not notarized by Apple, so macOS may require approval in System Settings > Privacy & Security before its first launch.

On Windows, run the MSI installer and open the app from the Start menu. Windows may show a reputation warning for the supplied installer. If Apple's iPhone driver is missing, the app offers to download it from Apple, verify its pinned checksum, and install it with your permission. This step needs internet access and may require a restart. The app uses Microsoft Edge for its window, with Chrome as a fallback.

Both platforms need a USB cable, a trusted and unlocked iPhone, a writable backup location, and enough free space for a temporary backup of the whole iPhone's backed-up data. FAT32 drives are rejected because of their file size limit. exFAT works across Mac and Windows; APFS is a Mac option, and NTFS is a Windows option. Writing to NTFS on a Mac requires additional driver support.

## Back up WhatsApp

1. Connect your iPhone over USB, unlock it, and accept the Trust prompt.
2. Open the app, click **Choose**, and select a folder or external drive.
3. Click **Back up now**. Enter the existing iPhone backup password or choose a new one. The app also offers an unencrypted backup option.
4. Keep the password somewhere safe. Encrypted backups require it for checking and restoring. Enabling a password also affects subsequent Finder or iTunes backups of that iPhone.
5. Keep the iPhone connected and enter its passcode if requested.
6. When the backup finishes, use **Check** next to the saved snapshot before relying on it.

iOS backup tools copy the whole device's backed-up data first. The app then keeps the WhatsApp portion in a separate snapshot and normally deletes its temporary full-device copy. The first backup can take several hours. Interrupted copies and copies you explicitly choose to retain can continue to occupy substantial disk space.

## Restore a backup

**Restoring replaces the WhatsApp chats on the destination iPhone. It does not merge conversations, and messages newer than the selected snapshot are not in that snapshot.**

1. Check the saved snapshot and keep another recovery option before erasing or changing a device.
2. Install WhatsApp on the destination iPhone. Its iOS version must be the same as, or newer than, the version recorded in the backup.
3. Follow the app's preparation instructions for Stolen Device Protection and Find My iPhone. The app stops a restore when Find My is reported as enabled.
4. Connect and unlock the iPhone, then select **Restore** beside the desired snapshot.
5. State accurately whether the iPhone already has WhatsApp chats. If it does, the app saves them in a separate `before-restore` snapshot before proceeding. A failed safety backup stops the restore.
6. Leave file checking enabled, enter the backup password if needed, and confirm the replacement.
7. Keep the phone connected until the operation finishes and it restarts. Open WhatsApp and sign in with the same phone number used for the saved chats.
8. Re-enable Find My iPhone and Stolen Device Protection after restoring.

Moving a snapshot to a different iPhone requires an additional confirmation. Physical-device restore compatibility depends on iOS and WhatsApp behavior; the automated tests use simulated devices.

## Privacy and storage

Backup and restore data stays on the computer and in the destination you choose. The Python service listens on `127.0.0.1`, and its API requires a random token generated at startup. The app has no account requirement or implemented analytics upload. Its optional Windows driver download is the network operation in the app's backup workflow; opening the author's GitHub link also opens your browser.

Encrypted snapshots retain iOS backup encryption, while unencrypted snapshots can be read by anyone with access to the files. Snapshot metadata, including the device name, device identifier, timestamps, and available chat counts, is stored separately in readable JSON even for encrypted snapshots. Protect the entire backup location and any retained full-device copies.

The app creates this layout inside your chosen location:

```text
WhatsAppBackups/
  snapshots/
    <timestamp>/
      snapshot.json        Snapshot metadata and file checksums
      <device-id>/         WhatsApp backup files and iOS manifests
  working/
    <device-id>/           Temporary or explicitly retained full-device copy
```

Settings and diagnostic logs are stored in:

- macOS: `~/Library/Application Support/ChatBackup/`
- Windows: `%LOCALAPPDATA%\ChatBackup\`

Do not commit personal backups, device metadata, passwords, or diagnostic logs to this repository. The included `.gitignore` excludes common backup and local configuration paths.

## Project structure

```text
macos/
  build/                   Supplied DMG and user guide
  source/
    src/                   Python engine, local server, platform support, and UI
    mac/                   Swift AppKit and WebKit host
    native/                Build script for the iPhone command-line tools
    icon/                  Icon source and generation script
    licenses/              Bundled dependency notices and native build recipe
    tests/                 Simulated-device tests and installed-app smoke test
    build_mac.sh           Universal macOS application and DMG packaging
    BUILD.txt              Detailed Mac build instructions
windows/
  build/                   Supplied MSI and user guide
  source/
    src/                   Matching copy of the shared Python code and UI
    windows/               C launcher and WiX installer generator
    native/                Matching native-tool build script
    icon/                  Matching icon sources
    licenses/              Matching dependency notices
    tests/                 Matching test suite
    build_windows.sh       Windows x64 application and MSI packaging
    BUILD.txt              Detailed Windows build instructions
```

The `src`, `native`, `icon`, `licenses`, and `tests` directories are duplicated between platforms. Keep both copies in sync when changing shared files.

The core uses Python's standard library, SQLite, and the operating system's cryptographic APIs. Device communication uses `idevicebackup2`, `idevice_id`, `ideviceinfo`, and `idevicepair` from libimobiledevice. Native executables are bundled in the installers; they are built separately when packaging from source.

## Development and tests

The main test suite runs on macOS with Python 3 and the `openssl` command available. It creates synthetic backups and replacement iPhone tools in temporary directories; it does not back up or restore a real phone.

From the repository root:

```sh
(cd macos/source/tests && python3 -m unittest -v test_app)
(cd windows/source/tests && python3 -m unittest -v test_app)
```

The suites cover encryption interoperability, WhatsApp-only extraction, integrity checks, damaged backups, password handling, restore prerequisites, safety snapshots, cancellation, and local API access controls. `test_portable.py` is a separate smoke test for an installed application and needs the application folder, a generated fixture, and an empty output directory; it is not part of ordinary test discovery.

For a simulated interface preview on macOS:

```sh
cd macos/source/tests
python3 demo.py
```

Open the local URL printed by that command. The demo exits after about 25 minutes.

## Build from source

Follow [the macOS build instructions](macos/source/BUILD.txt) or [the Windows build instructions](windows/source/BUILD.txt). Both documented packaging workflows run on a Mac and use a separate work directory whose path contains no spaces. Building the entire application requires more than running the Python server.

The documented toolchain includes Python 3.12, Xcode Command Line Tools, and Homebrew's `pkgconf`. macOS packaging also uses PyInstaller; Windows packaging uses Zig and `msitools`, plus the Python 3.12.10 embeddable Windows distribution. Icon generation uses Swift and AppKit.

The native build recipe expects unpacked sources for libplist 2.7.0, libimobiledevice-glue 1.3.2, libusbmuxd 2.1.1, libtatsu 1.0.5, libimobiledevice 1.4.0, and OpenSSL 3.5.4. The documented Mac build produces an Apple silicon and Intel universal application; the Windows build targets x64. Read the platform build guide for the required directory layout and commands.

## Third-party software and terms

Dependency license texts and the native build recipe are preserved in [macOS licenses](macos/source/licenses/) and [Windows licenses](windows/source/licenses/). The Windows installer also includes [application terms](windows/source/windows/License.rtf). This repository does not declare a separate license for the original application source; publishing the source does not grant an additional open-source license for it.

The app is provided without warranty. Use it only with your own iPhone or the owner's permission. Chat Backup for iPhone is an independent project and is not affiliated with WhatsApp, Apple, or Microsoft.
