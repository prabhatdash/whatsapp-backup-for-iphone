#!/bin/bash
# Builds the Windows .msi (on a Mac or Linux). Usage: build_windows.sh WORK VERSION OUTDIR
# WORK holds: nb/win-x64/out, icons/, bv/ (venv with ziglang) and python-3.12.10-embed-amd64.zip
set -euo pipefail
cd "$(dirname "$0")"; W=$1 V=$2 O=$3; Z=$W/bv/lib/python3.12/site-packages/ziglang/zig
echo "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3  $W/python-3.12.10-embed-amd64.zip" | shasum -a 256 -c -
rm -rf "$W/win"; F=$W/win/files; mkdir -p "$F/python" "$F/app/tools" "$O"
unzip -q "$W/python-3.12.10-embed-amd64.zip" -d "$F/python"
printf 'python312.zip\r\n.\r\n..\\app\r\n' > "$F/python/python312._pth"   # find the app's own files
cp src/*.py "$F/app/"; cp -R src/ui "$F/app/ui"; cp "$W"/nb/win-x64/out/*.exe "$F/app/tools/"
cp README-Windows.txt "$F/README.txt"; cp -R licenses "$F/licenses"
cp windows/launcher.c windows/License.rtf "$W/icons/app.ico" "$W/win/"
cat > "$W/win/r.rc" <<R
1 ICON "app.ico"
1 VERSIONINFO
FILEVERSION ${V//./,},0
PRODUCTVERSION ${V//./,},0
BEGIN
 BLOCK "StringFileInfo"
 BEGIN
  BLOCK "040904b0"
  BEGIN
   VALUE "FileDescription", "Chat Backup for iPhone"
   VALUE "ProductName", "Chat Backup for iPhone"
   VALUE "FileVersion", "$V"
   VALUE "ProductVersion", "$V"
  END
 END
 BLOCK "VarFileInfo"
 BEGIN
  VALUE "Translation", 0x409, 1200
 END
END
R
(cd "$W/win" && "$Z" rc r.rc r.res && "$Z" cc -target x86_64-windows-gnu -Os -s -municode -Wl,--subsystem,windows launcher.c r.res -luser32 -o "$F/Chat Backup.exe")
python3 windows/make_wxs.py "$F" "$W/win/app.ico" "$V" > "$W/win/app.wxs"
(cd "$W/win" && wixl -a x64 --ext ui -o app.msi app.wxs)
cp "$W/win/app.msi" "$O/Chat-Backup-for-iPhone-$V.msi"; cp README-Windows.txt "$O/README.txt"; ls -la "$O"
