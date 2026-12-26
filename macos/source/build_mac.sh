#!/bin/bash
# Builds the Mac .dmg. Usage: build_mac.sh WORK VERSION OUTDIR
# WORK holds: nb/mac-*/out (from build_native.sh), icons/ (make_icons.sh), bv/ (venv with pyinstaller)
set -euo pipefail
cd "$(dirname "$0")"; W=$1 V=$2 O=$3; N="Chat Backup for iPhone"
rm -rf "$W/mac"; mkdir -p "$W/mac/tools" "$W/mac/src" "$O"
cp -R src/*.py src/ui "$W/mac/src/"   # built from a copy so no personal folder names end up in the app
for b in idevicebackup2 idevice_id ideviceinfo idevicepair; do
  lipo -create "$W/nb/mac-arm64/out/$b" "$W/nb/mac-x86_64/out/$b" -output "$W/mac/tools/$b"
  strip -Sx "$W/mac/tools/$b"; codesign -f -s - "$W/mac/tools/$b"
done
(cd "$W/mac" && "$W/bv/bin/pyinstaller" --noconfirm --clean --log-level ERROR --name engine --onedir --console \
  --target-arch universal2 --osx-bundle-identifier org.chatbackup.iphone.engine --distpath dist --workpath build --specpath . \
  --add-data src/ui:ui --add-binary "tools/*:tools" --exclude-module tkinter --exclude-module ssl --exclude-module unittest src/server.py)
A="$W/mac/$N.app/Contents"; mkdir -p "$A/MacOS" "$A/Resources"
for a in arm64 x86_64; do swiftc -O -swift-version 5 -target $a-apple-macos12.0 mac/main.swift -o "$W/mac/host-$a"; done
lipo -create "$W/mac/host-arm64" "$W/mac/host-x86_64" -output "$A/MacOS/ChatBackup"; strip -Sx "$A/MacOS/ChatBackup"
cp -R "$W/mac/dist/engine" "$A/Resources/engine"; cp "$W/icons/app.icns" "$A/Resources/"; cp -R licenses "$A/Resources/licenses"
cat > "$A/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>$N</string><key>CFBundleDisplayName</key><string>$N</string>
<key>CFBundleIdentifier</key><string>org.chatbackup.iphone</string><key>CFBundleExecutable</key><string>ChatBackup</string>
<key>CFBundleIconFile</key><string>app</string><key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$V</string><key>CFBundleVersion</key><string>$V</string>
<key>LSMinimumSystemVersion</key><string>12.0</string><key>NSHighResolutionCapable</key><true/>
<key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
<key>NSRemovableVolumesUsageDescription</key><string>To save your backups on the drive you choose and restore them.</string>
<key>NSNetworkVolumesUsageDescription</key><string>To save your backups in the location you choose and restore them.</string>
<key>NSDocumentsFolderUsageDescription</key><string>To save your backups in the folder you choose and restore them.</string>
<key>NSDesktopFolderUsageDescription</key><string>To save your backups in the folder you choose and restore them.</string>
<key>NSDownloadsFolderUsageDescription</key><string>To save your backups in the folder you choose and restore them.</string>
<key>NSHumanReadableCopyright</key><string>Not made by, or connected with, WhatsApp or Apple.</string>
</dict></plist>
P
codesign -f -s - "$W/mac/$N.app"; codesign --verify --strict "$W/mac/$N.app"
mkdir "$W/mac/dmg"; cp -R "$W/mac/$N.app" "$W/mac/dmg/"; ln -s /Applications "$W/mac/dmg/Applications"; cp README-Mac.txt "$W/mac/dmg/README.txt"
hdiutil create -quiet -ov -volname "$N" -srcfolder "$W/mac/dmg" -format UDZO "$O/Chat-Backup-for-iPhone-$V.dmg"
cp README-Mac.txt "$O/README.txt"; ls -la "$O"
