#!/bin/bash
# 编译前跑：取实时动作要的三样东西，放到 Motion/（不进仓库）。
#   Motion/src            推理核心的代码        ┐ 家里电脑的 yuki-motion-<版本>.pck（其实是 tar，直传服务只认这个后缀）
#   Motion/motion_models  10 个模型和 3 份数据  ┘
#   Motion/TensorFlowLiteC.xcframework          谷歌官方发布的推理库（LiteRT v2.5.0，和电脑上对过数的是同一版）
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p Motion/lib
python3 cloud.py fget yuki-motion-0.20b.pck Motion/motion.tar "$(cat motion.sha256)"
tar -xf Motion/motion.tar -C Motion
[ "$(ls Motion/motion_models/*.tflite | wc -l | tr -d ' ')" = 10 ] || { echo "::error::模型不齐"; exit 1; }
for n in v3_1_codebooks_body v3_1_codebooks_face v3_normalizers; do [ -s "Motion/motion_models/$n.bin" ] || { echo "::error::少了 $n.bin"; exit 1; }; done
curl -fsSL --retry 5 -o Motion/lib.zip https://github.com/google-ai-edge/LiteRT/releases/download/v2.5.0/TensorFlowLiteC.xcframework.zip
echo "0fb8e5ff99cf2f566655f611589f8b02147670f67ed1ee9e23aa9318c8c7c0b7  Motion/lib.zip" | shasum -a 256 -c -
unzip -q Motion/lib.zip -d Motion/lib
mv "$(find Motion/lib -type d -name 'TensorFlowLiteC.xcframework' | head -1)" Motion/TensorFlowLiteC.xcframework
bin=$(find Motion/TensorFlowLiteC.xcframework -path '*/ios-arm64*' ! -path '*simulator*' -type f -name TensorFlowLiteC | head -1)
[ -s "$bin" ] || { echo "::error::没找到手机用的推理库"; exit 1; }
file "$bin"
{ nm -g "$bin" 2>/dev/null || true; } | grep -c ' T _TfLiteInterpreterInvoke$' >/dev/null || { echo "::error::推理库里没有要用的函数"; exit 1; }
if file "$bin" | grep -c 'ar archive' >/dev/null; then
  python3 - <<'PY'
s = open("project.yml", encoding="utf8").read()
assert s.count("embed: true ") == 1
open("project.yml", "w", encoding="utf8").write(s.replace("embed: true ", "embed: false "))
PY
fi
