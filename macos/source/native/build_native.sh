#!/bin/bash
# Builds the iPhone tools (libimobiledevice 1.4.0) from source as self-contained programs.
#   build_native.sh mac-arm64|mac-x86_64|win-x64  SRC  WORK
# SRC holds the unpacked source packages; WORK must have no spaces in its path.
# ZIG must point to a zig executable for win-x64.
set -euo pipefail
T=$1 SRC=$2 W=$3/$1
P=$W/prefix
if [ "${KEEP_SSL:-}" ] && [ -f "$P/lib/libssl.a" ]; then rm -rf "$W/src" "$W/out"; else KEEP_SSL=; rm -rf "$W"; fi
mkdir -p "$W/src" "$W/out"
for d in libplist-2.7.0 libimobiledevice-glue-1.3.2 libusbmuxd-2.1.1 libtatsu-1.0.5 libimobiledevice-1.4.0 openssl-3.5.4; do
  cp -R "$SRC/$d" "$W/src/"
done
export PKG_CONFIG_LIBDIR=$P/lib/pkgconfig PKG_CONFIG="pkg-config --static"
J=3
case $T in
  mac-*) A=${T#mac-}
    export CC="clang -arch $A -mmacosx-version-min=12.0" CXX="clang++ -arch $A -mmacosx-version-min=12.0"
    export CFLAGS="-O2" LDFLAGS=""
    HOST="--host=${A/arm64/aarch64}-apple-darwin"; SSL=darwin64-$A-cc; X=""; NOCONF=/System/Library/no-openssl-config ;;
  win-x64)
    mkdir -p "$W/bin"
    for n in cc c++ ar ranlib rc; do printf '#!/bin/sh\nexec "%s" %s "$@"\n' "$ZIG" "$n" > "$W/bin/z$n"; done
    printf '#!/bin/sh\nexec "%s" cc -target x86_64-windows-gnu "$@"\n' "$ZIG" > "$W/bin/zcc"
    printf '#!/bin/sh\nexec "%s" c++ -target x86_64-windows-gnu "$@"\n' "$ZIG" > "$W/bin/zc++"
    chmod +x "$W"/bin/*
    # libtool must see a GNU-style linker, or it assumes Microsoft's tools.
    printf '#!/bin/sh\nexec "%s" ld.lld "$@"\n' "$ZIG" > "$W/bin/zld"; chmod +x "$W/bin/zld"
    export LD=$W/bin/zld lt_cv_prog_gnu_ld=yes CC=$W/bin/zcc CXX=$W/bin/zc++ AR=$W/bin/zar RANLIB=$W/bin/zranlib CFLAGS="-O2 -DLIBPLIST_STATIC -DLIMD_GLUE_STATIC -DLIBUSBMUXD_STATIC -DLIBTATSU_STATIC -DLIBIMOBILEDEVICE_STATIC" LDFLAGS=""
    HOST=--host=x86_64-w64-mingw32; SSL=mingw64; X=.exe; NOCONF=C:/Windows/System32/no-openssl-config ;;
esac
export CXXFLAGS=$CFLAGS
[ "$KEEP_SSL" ] || (cd "$W/src/openssl-3.5.4"
 # Never read a settings file: a built-in folder that others can write to would be unsafe.
 ./Configure $SSL no-shared no-tests no-apps no-docs no-module no-engine no-asm no-autoload-config \
   --openssldir="$NOCONF" --prefix="$P" --libdir=lib >/dev/null
 make -j$J build_libs >/dev/null 2>"$W/ssl.log" || { tail -20 "$W/ssl.log"; exit 1; }
 make install_dev >/dev/null 2>&1)
# Show output at once when it is read by another program (the passcode prompt was held back).
perl -0pi -e 's/(int main\(int argc, char \*argv\[\]\)\s*\{)/$1\n\tsetvbuf(stdout, NULL, _IONBF, 0);/' "$W/src/libimobiledevice-1.4.0/tools/idevicebackup2.c"
grep -q "setvbuf(stdout" "$W/src/libimobiledevice-1.4.0/tools/idevicebackup2.c"
for d in libplist-2.7.0 libimobiledevice-glue-1.3.2 libusbmuxd-2.1.1 libimobiledevice-1.4.0; do
  cd "$W/src/$d"
  EX=""; [ $d = libplist-2.7.0 ] && EX=--without-cython
  if [ $d = libimobiledevice-1.4.0 ]; then
    # libtatsu is only used by a tool that is not built here.
    EX="--without-cython libtatsu_CFLAGS=-I. libtatsu_LIBS=-L."
    [ "$X" ] && export LIBS="-lws2_32 -lcrypt32 -liphlpapi -lole32 -lshell32 -luser32 -ladvapi32 -lgdi32"
    if [ "$X" ]; then
      # UTF-8 for passwords and folder names on Windows.
      printf '<?xml version="1.0" encoding="UTF-8"?><assembly manifestVersion="1.0" xmlns="urn:schemas-microsoft-com:asm.v1"><application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><activeCodePage xmlns="http://schemas.microsoft.com/SMI/2019/WindowsSettings">UTF-8</activeCodePage></windowsSettings></application></assembly>' > "$W/utf8.manifest"
      printf '1 24 "utf8.manifest"\n' > "$W/utf8.rc"
      (cd "$W" && "$ZIG" rc utf8.rc utf8.res)
    fi
  fi
  ./configure $HOST --prefix="$P" --disable-shared --enable-static --disable-dependency-tracking $EX > "$W/$d.log" 2>&1 || { tail -15 "$W/$d.log"; exit 1; }
  if [ $d = libimobiledevice-1.4.0 ]; then
    make -j$J -C common >> "$W/$d.log" 2>&1 && make -j$J -C 3rd_party >> "$W/$d.log" 2>&1 && make -j$J -C src >> "$W/$d.log" 2>&1 || { grep -iE "error" "$W/$d.log" | head; exit 1; }
    make -C tools idevicebackup2$X idevice_id$X ideviceinfo$X idevicepair$X ${X:+LDFLAGS=$W/utf8.res} >> "$W/$d.log" 2>&1 || { grep -iE "error|undefined" "$W/$d.log" | head -20; exit 1; }
    for b in idevicebackup2 idevice_id ideviceinfo idevicepair; do
      f=tools/$b$X; [ -f tools/.libs/$b$X ] && f=tools/.libs/$b$X; cp $f "$W/out/"
    done
  else
    make -j$J >> "$W/$d.log" 2>&1 && make install >> "$W/$d.log" 2>&1 || { grep -iE "error|undefined" "$W/$d.log" | head -20; exit 1; }
  fi
done
ls -la "$W/out"
