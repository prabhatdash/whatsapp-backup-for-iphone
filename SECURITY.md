# Security Policy

This application handles private device backups. Security maintenance focuses on the latest published release; older versions may require an upgrade to receive a fix.

## Report a vulnerability

Use GitHub's [private vulnerability reporting](https://github.com/prabhatdash/whatsapp-backup-for-iphone/security/advisories/new) for a suspected security issue. If that route is unavailable, contact the maintainer at [prabhatdash0376@gmail.com](mailto:prabhatdash0376@gmail.com), the address publicly listed on the maintainer's GitHub profile.

Include the affected version, platform, relevant component, expected and observed behavior, and reproduction steps using synthetic data. Describe the possible impact and any suggested fix. Do not include passwords, real device backups, personal messages, device identifiers, or access tokens.

Please keep vulnerability details private while the report is assessed and a fix is coordinated. Ordinary installation questions and non-security bug reports belong in [Discussions](https://github.com/prabhatdash/whatsapp-backup-for-iphone/discussions) or [Issues](https://github.com/prabhatdash/whatsapp-backup-for-iphone/issues/new/choose).

## Data handling notes

Backup encryption does not encrypt the separate JSON snapshot metadata. Device names, identifiers, dates, and available message counts can remain readable. Diagnostic logs and retained full-device working copies also need appropriate file access controls.

Checksums detect changes relative to the recorded values; they do not establish that an untrusted backup is safe or guarantee successful restoration. Read [the README](README.md#privacy-and-storage) for the current storage behavior and restore limitations.
