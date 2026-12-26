# Third-Party Notices

The root [MIT License](LICENSE) covers the original application code and project documentation. It does not replace the licenses of bundled third-party software.

The supplied application packages include native iPhone tools and a Python runtime. Their existing license texts are preserved in both platform source trees and are copied into the packaged app by the build scripts.

| Component | Version recorded by the build recipe | License notices | Upstream project |
| --- | --- | --- | --- |
| libimobiledevice and its tools | 1.4.0 | [GPL](macos/source/licenses/libimobiledevice-1.4.0-COPYING.txt) and [LGPL](macos/source/licenses/libimobiledevice-1.4.0-COPYING.LESSER.txt), according to the component | [libimobiledevice](https://github.com/libimobiledevice/libimobiledevice) |
| libimobiledevice-glue | 1.3.2 | [LGPL](macos/source/licenses/libimobiledevice-glue-1.3.2-COPYING.txt) | [libimobiledevice-glue](https://github.com/libimobiledevice/libimobiledevice-glue) |
| libusbmuxd | 2.1.1 | [LGPL](macos/source/licenses/libusbmuxd-2.1.1-COPYING.txt) | [libusbmuxd](https://github.com/libimobiledevice/libusbmuxd) |
| libplist | 2.7.0 | [GPL](macos/source/licenses/libplist-2.7.0-COPYING.txt) and [LGPL](macos/source/licenses/libplist-2.7.0-COPYING.LESSER.txt), according to the component | [libplist](https://github.com/libimobiledevice/libplist) |
| OpenSSL | 3.5.4 | [Apache License 2.0](macos/source/licenses/openssl-LICENSE.txt) | [OpenSSL](https://github.com/openssl/openssl) |
| Python | 3.12; Windows embed package 3.12.10 | [Python license and included notices](macos/source/licenses/python-LICENSE.txt) | [Python](https://www.python.org/) |

Equivalent notice files are available in [windows/source/licenses](windows/source/licenses/). The native build recipe also expects the libtatsu 1.0.5 source directory, although it does not build a libtatsu tool for this app.

The [native build script](macos/source/native/build_native.sh) records the compiler configuration and the change that makes `idevicebackup2` flush its progress output immediately. It is also included in each platform's `licenses` directory. The [Mac](macos/source/BUILD.txt) and [Windows](windows/source/BUILD.txt) build guides describe the expected upstream source layout.

When redistributing bundled dependencies or modified builds, retain the applicable notices and satisfy their respective source and redistribution requirements. The project's MIT license applies to the project's original files, not to every component inside an installer.

Apple Mobile Device Support is downloaded separately on Windows when the user requests it. Apple's terms apply to that driver. WhatsApp, Apple, Microsoft, and other product names belong to their respective owners; references do not imply endorsement or affiliation.
