# WhatsApp Backup for iPhone

A free, open-source desktop app for macOS and Windows that saves an iPhone's WhatsApp chats, photos, videos, and voice notes to a folder or external drive, and restores them to an iPhone when needed.

Developed by [Prabhat Das](https://github.com/prabhatdash) and open to contributions from everyone. Current release: **1.1.0**. Original application code: [MIT License](LICENSE).

[Download the app](https://github.com/prabhatdash/whatsapp-backup-for-iphone/releases/latest) | [Installation](#installation) | [Contribute](CONTRIBUTING.md) | [Report a bug](https://github.com/prabhatdash/whatsapp-backup-for-iphone/issues/new/choose) | [Changelog](CHANGELOG.md)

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

## Download

Download an installer directly below, or visit the [latest release](https://github.com/prabhatdash/whatsapp-backup-for-iphone/releases/latest) for release notes and all available files. You do not need Python or a development environment to use the packaged app.

| Platform | Installer | Requirements | Full instructions |
| --- | --- | --- | --- |
| macOS | [Download for macOS](https://github.com/prabhatdash/whatsapp-backup-for-iphone/releases/download/v1.1.0/Chat-Backup-for-iPhone-1.1.0.dmg) | macOS 12 or later; Apple silicon or Intel | [Mac guide](macos/source/README-Mac.txt) |
| Windows | [Download for Windows](https://github.com/prabhatdash/whatsapp-backup-for-iphone/releases/download/v1.1.0/Chat-Backup-for-iPhone-1.1.0.msi) | Windows 10 or 11, 64-bit | [Windows guide](windows/source/README-Windows.txt) |

**Installer name:** version 1.1.0 installs an app named **Chat Backup for iPhone**. This is the application distributed by this project; its existing installer names and contents have been preserved.

### Verify a download

Download [SHA256SUMS.txt](https://github.com/prabhatdash/whatsapp-backup-for-iphone/releases/download/v1.1.0/SHA256SUMS.txt) from the same release and compare the relevant checksum with the result of one of these commands.

macOS, in Terminal:

```sh
shasum -a 256 "$HOME/Downloads/Chat-Backup-for-iPhone-1.1.0.dmg"
```

Windows, in PowerShell:

```powershell
Get-FileHash "$env:USERPROFILE\Downloads\Chat-Backup-for-iPhone-1.1.0.msi" -Algorithm SHA256
```

The repository also includes [checksums for the files in its build folders](SHA256SUMS).

## Installation

### macOS

1. [Download the macOS installer](https://github.com/prabhatdash/whatsapp-backup-for-iphone/releases/download/v1.1.0/Chat-Backup-for-iPhone-1.1.0.dmg) and open the `.dmg` file.
2. Drag **Chat Backup for iPhone** into **Applications**.
3. Open the app from Applications.
4. If macOS says the developer cannot be verified, close the message. After verifying the download and deciding to trust it, open **System Settings > Privacy & Security**, select **Open Anyway** for this app, and confirm. The supplied build is not notarized by Apple. See [Apple's instructions](https://support.apple.com/en-us/102445) for the current approval flow.
5. Connect your iPhone with a USB cable, unlock it, and accept **Trust This Computer**.

macOS provides the required iPhone driver. See the [Mac user guide](macos/source/README-Mac.txt) for troubleshooting and removal instructions.

### Windows

1. [Download the Windows installer](https://github.com/prabhatdash/whatsapp-backup-for-iphone/releases/download/v1.1.0/Chat-Backup-for-iPhone-1.1.0.msi) and double-click the `.msi` file.
2. Follow the installer and approve the Windows permission prompt. Windows may display a reputation warning for the supplied build; verify the download before deciding whether to continue.
3. Open **Chat Backup for iPhone** from the Start menu or desktop shortcut.
4. If the app reports that the iPhone driver is missing, select **Install**. The app downloads Apple Mobile Device Support from Apple, checks its pinned SHA-256 checksum, and requests permission to install it. This step needs internet access and may require a restart.
5. Connect your iPhone with a USB cable, unlock it, and accept **Trust This Computer**.

The app uses Microsoft Edge for its window, with Chrome as a fallback. See the [Windows user guide](windows/source/README-Windows.txt) for driver troubleshooting and uninstallation instructions.

### Before the first backup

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

Clone the repository to work with the source:

```sh
git clone https://github.com/prabhatdash/whatsapp-backup-for-iphone.git
cd whatsapp-backup-for-iphone
```

For your first contribution, follow the fork and branch instructions in [CONTRIBUTING.md](CONTRIBUTING.md).

The main test suite runs on macOS with Python 3 and the `openssl` command available. It creates synthetic backups and replacement iPhone tools in temporary directories; it does not back up or restore a real phone.

From the repository root:

```sh
(cd macos/source/tests && python3 -m unittest -v test_app)
(cd windows/source/tests && python3 -m unittest -v test_app)
```

The suites cover encryption interoperability, WhatsApp-only extraction, integrity checks, damaged backups, password handling, restore prerequisites, safety snapshots, cancellation, and local API access controls. `test_portable.py` is a separate smoke test for an installed application and needs the application folder, a generated fixture, and an empty output directory; it is not part of ordinary test discovery.

The [Tests workflow](https://github.com/prabhatdash/whatsapp-backup-for-iphone/actions/workflows/tests.yml) runs both source copies on macOS for pushes and pull requests. It also checks that the shared directories match. This verifies the simulated engine and server behavior; Windows installation and real iPhone restores require separate testing.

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

## Contributing and support

Everyone is welcome to contribute code, documentation, accessibility improvements, reproducible bug reports, and compatibility testing. You can start by [opening an issue](https://github.com/prabhatdash/whatsapp-backup-for-iphone/issues/new/choose), joining [Discussions](https://github.com/prabhatdash/whatsapp-backup-for-iphone/discussions), or submitting a pull request from your fork.

Read the [contribution guide](CONTRIBUTING.md) and [code of conduct](CODE_OF_CONDUCT.md) before participating. Bug reports should include the app version, computer operating system, iOS version where relevant, and steps to reproduce the problem. Remove personal chat content, device identifiers, and passwords from all attachments.

Report security concerns privately using the instructions in [SECURITY.md](SECURITY.md).

## License and third-party software

The original application code and project documentation are available under the [MIT License](LICENSE). You may use, study, modify, and redistribute them under that license. Contributions to the original project files are accepted under the same license.

Bundled dependencies retain their own licenses. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), [macOS licenses](macos/source/licenses/), and [Windows licenses](windows/source/licenses/) for notices and the native build recipe. The Windows installer also includes its existing [application terms](windows/source/windows/License.rtf).

The app is provided without warranty. Use it only with your own iPhone or the owner's permission. WhatsApp Backup for iPhone is an independent community project and is not affiliated with, endorsed by, or sponsored by WhatsApp, Meta, Apple, or Microsoft.
