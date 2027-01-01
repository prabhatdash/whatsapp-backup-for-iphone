# Contributing to WhatsApp Backup for iPhone

Contributions from everyone are welcome. Useful contributions include fixes, clearer instructions, accessibility improvements, tests, and reports of behavior on different computers and iOS versions.

Please follow the [code of conduct](CODE_OF_CONDUCT.md). For a security issue, use [private reporting](SECURITY.md).

## Find something to work on

Search [existing issues](https://github.com/prabhatdash/whatsapp-backup-for-iphone/issues) before opening a new one. For a large feature or a change to the backup format or restore behavior, describe the proposal in an issue first so maintainers and contributors can agree on its scope. Documentation fixes and focused bug fixes can be submitted directly.

A good bug report includes the application version, macOS or Windows version, iOS version if relevant, expected behavior, actual behavior, and reproduction steps. Use synthetic data where possible. Remove passwords, phone numbers, device identifiers, private paths, and personal messages from logs and screenshots.

## Set up a development copy

1. Fork [the repository](https://github.com/prabhatdash/whatsapp-backup-for-iphone/fork) into your own GitHub account.
2. Clone your fork and create a branch. Replace `YOUR-USERNAME` below with your GitHub username.

```sh
git clone https://github.com/YOUR-USERNAME/whatsapp-backup-for-iphone.git
cd whatsapp-backup-for-iphone
git remote add upstream https://github.com/prabhatdash/whatsapp-backup-for-iphone.git
git switch -c describe-your-change
```

The engine and server use Python's standard library and operating system APIs. No pip runtime packages are needed for the source tests. Use macOS or Windows with Python 3.12 and the `openssl` command available on your PATH; on Windows, Git Bash includes it. The test suite does not run on Linux, because the application uses the cryptographic APIs of macOS and Windows.

You may create an isolated environment with:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python --version
openssl version
```

## Keep shared code synchronized

These directories must have matching contents under both `macos/source/` and `windows/source/`:

- `src/`
- `tests/`
- `native/`
- `icon/`
- `licenses/`

Apply a shared change to both copies. Keep platform-specific launcher and packaging changes in their corresponding `mac/`, `windows/`, and build script locations. The CI workflow checks shared directories before running tests.

## Validate your change

Run the existing suites from the repository root. On Windows, use Git Bash and `python` instead of `python3`:

```sh
(cd macos/source/tests && python3 -m unittest -v test_app)
(cd windows/source/tests && python3 -m unittest -v test_app)
```

Tests use synthetic backups and replacement device tools in temporary directories. They do not touch a real iPhone. The Tests workflow also runs them on Windows. They do not establish that an installer or a real iPhone works; describe any additional testing separately.

For changes to backup or restore behavior, include a focused test using synthetic fixtures. For documentation changes, check links and instructions. For an interface change, include a screenshot made with the simulated demo when helpful:

```sh
cd macos/source/tests
python3 demo.py
```

Open the local URL printed by the demo. Do not use screenshots containing real device or chat data.

## Submit a pull request

Commit your change, push your branch to your fork, and open a pull request targeting this repository's `main` branch. Explain the problem, what the change does, and how it was validated. Link the relevant issue and state any platform or device behavior that remains untested.

Keep each pull request focused. Preserve third-party license notices, update relevant documentation when behavior changes, and avoid committing personal backups, generated caches, or locally built installers. Maintainers review contributions before merging them.

## Build installers

Read [the Mac build guide](macos/source/BUILD.txt) or [the Windows build guide](windows/source/BUILD.txt). Both documented workflows run on a Mac and require separately built native dependencies and a work directory without spaces. The Windows workflow cross-compiles for x64.

The existing version 1.1.0 installers use the display name `Chat Backup for iPhone`. A source branding or packaging change must be checked against a newly built installer; changing the README does not change existing binaries.

## Contribution license

By submitting original code or documentation for inclusion, you agree to provide it under the repository's [MIT License](LICENSE). Contribute only material you have the right to share. Third-party files retain their own license terms; see [the dependency notices](THIRD_PARTY_NOTICES.md).
