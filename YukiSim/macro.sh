#!/bin/bash
# 引擎附带的宏工具只有苹果电脑版，给模拟器编译时会报"没有这个平台的库"。它只在编译时用，不进 App，这里补一个空的。
set -euo pipefail
x=$(find build/SourcePackages/artifacts -type d -name SwiftGodotMacroPlugin.xcframework | head -1)
[ -n "$x" ] || { echo "::error::没找到宏工具"; exit 1; }
d="$x/ios-arm64_x86_64-simulator"; mkdir -p "$d"
echo 'void yuki_sim_empty(void) {}' > /tmp/e.c
for a in arm64 x86_64; do xcrun --sdk iphonesimulator clang -target $a-apple-ios17.0-simulator -c /tmp/e.c -o /tmp/e-$a.o; xcrun libtool -static -o /tmp/e-$a.a /tmp/e-$a.o; done
lipo -create /tmp/e-arm64.a /tmp/e-x86_64.a -output "$d/libSwiftGodotMacroPlugin.a"
python3 - "$x/Info.plist" <<'PY'
import plistlib, sys
p = plistlib.load(open(sys.argv[1], "rb"))
p["AvailableLibraries"].append({"BinaryPath": "libSwiftGodotMacroPlugin.a", "LibraryPath": "libSwiftGodotMacroPlugin.a", "LibraryIdentifier": "ios-arm64_x86_64-simulator",
    "SupportedArchitectures": ["arm64", "x86_64"], "SupportedPlatform": "ios", "SupportedPlatformVariant": "simulator"})
plistlib.dump(p, open(sys.argv[1], "wb"))
PY
echo 补好了
