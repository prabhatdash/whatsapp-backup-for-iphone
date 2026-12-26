#!/bin/bash
# Turns icon.svg into the Mac, Windows and window icons. Usage: make_icons.sh OUTDIR
set -euo pipefail
cd "$(dirname "$0")"; O=$1; mkdir -p "$O/i.iconset"
cat > "$O/r.swift" <<'S'
import AppKit
let a = CommandLine.arguments, img = NSImage(contentsOfFile: a[1])!
for i in stride(from: 2, to: a.count, by: 3) {
  let n = Int(a[i + 1])!, crop = a[i + 2] == "crop"
  let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: n, pixelsHigh: n, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: r); NSGraphicsContext.current!.imageInterpolation = .high
  let s = CGFloat(n), m = crop ? s * 90 / 844 : 0   // Windows icons have no empty margin
  img.draw(in: NSRect(x: -m, y: -m, width: s + 2 * m, height: s + 2 * m))
  try! r.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: a[i]))
}
S
args=()
for s in 16 32 128 256 512; do args+=("$O/i.iconset/icon_${s}x$s.png" $s no "$O/i.iconset/icon_${s}x$s@2x.png" $((s*2)) no); done
for s in 16 20 24 32 40 48 64 256; do args+=("$O/w$s.png" $s crop); done
args+=("$O/icon.png" 256 crop)
swift "$O/r.swift" "$PWD/icon.svg" "${args[@]}"
iconutil -c icns "$O/i.iconset" -o "$O/app.icns"
python3 - "$O" <<'P'
import struct, sys
o = sys.argv[1]; sizes = [16, 20, 24, 32, 40, 48, 64, 256]
data = [open(f"{o}/w{s}.png", "rb").read() for s in sizes]
head, pos = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
for s, d in zip(sizes, data):
    head += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(d), pos); pos += len(d)
open(f"{o}/app.ico", "wb").write(head + b"".join(data))
P
