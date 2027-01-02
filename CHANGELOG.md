# Changelog

## Unreleased

- Fixed: one backup with a damaged `snapshot.json` no longer hides every other backup or reports the backup location as unavailable. It is listed as damaged, and the others keep working.
- Added: iPhones that have only WhatsApp Business can be backed up. When both apps are installed, the chats of both are now test-opened and counted; before, damaged WhatsApp Business chats went unnoticed.
- Fixed: **Check** no longer says a damaged backup "was not restored" when no restore was requested.
- The backup details are written through to the drive before a backup is reported as finished.
- The simulated-device tests now also run on Windows, including the Windows encryption code.

## 1.1.0 - 2026-12-26

Initial public release of the supplied macOS and Windows builds under the WhatsApp Backup for iPhone project.

- USB backup of WhatsApp chats, photos, videos, and voice notes to local or external storage.
- Dated snapshots, optional backup encryption, and integrity checks.
- Restore workflow with prerequisites and a safety backup when the destination has existing chats.
- macOS universal DMG and Windows x64 MSI installers.
- MIT license for the original application code, contributor documentation, and automated simulated-device tests.

The supplied version 1.1.0 installers retain the application display name `Chat Backup for iPhone`. The repository name and documentation describe the project as `WhatsApp Backup for iPhone`.

Automated tests use synthetic backups and simulated device tools. A published installer and a passing test suite do not establish compatibility with every iPhone, iOS release, or WhatsApp version.
