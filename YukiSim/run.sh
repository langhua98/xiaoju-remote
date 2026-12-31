#!/bin/bash
# 在苹果模拟器里打开 App：她自己打招呼 → 说一段长的 → 再说一段、中途打断。录像和记录放 out/。日志谁都能看，这里只打印数字。
set -uo pipefail
app=$1; id=com.langhua98.yukitest; mkdir -p out
rt=$(xcrun simctl list runtimes | grep -i '^iOS' | tail -1 | grep -oE 'com\.apple\.[^ ]+'); echo "$rt"
ty=$(xcrun simctl list devicetypes | grep -E 'iPhone [0-9]+ Pro Max' | tail -1 | grep -oE 'com\.apple\.[^)]+'); echo "$ty"
dev=$(xcrun simctl create yuki "$ty" "$rt"); xcrun simctl boot "$dev"; xcrun simctl bootstatus "$dev" -b >/dev/null 2>&1
xcrun simctl install "$dev" "$app" || { echo "::error::装不上"; exit 1; }
say -o out/talk.wav --data-format=LEI16@24000 "Hey, I missed you today. I was thinking about what we could do together this weekend. Maybe we could go for a walk, or watch a movie, or just stay in and talk all night. What do you feel like doing? Tell me everything, I really want to know."
afinfo out/talk.wav | grep -i duration
xcrun simctl launch --terminate-running-process --stdout="$PWD/out/app.txt" --stderr="$PWD/out/err.txt" "$dev" $id || { echo "::error::打不开"; exit 1; }
xcrun simctl io "$dev" recordVideo --codec h264 --force out/sim.mov >/dev/null 2>&1 & rec=$!
data=$(xcrun simctl get_app_container "$dev" $id data); log=
for i in $(seq 90); do log=$(find "$data" -name sim_log.csv | head -1); [ -n "$log" ] && break; sleep 1; done
alive() { xcrun simctl spawn "$dev" launchctl list 2>/dev/null | grep -c "$id"; }
echo "等了 $i 秒，她醒了：$([ -n "$log" ] && echo 是 || echo 否)，还开着：$(alive)"
if [ -n "$log" ]; then
  home=$(dirname "$log"); sleep 20
  cp out/talk.wav "$home/t.tmp"; mv "$home/t.tmp" "$home/sim_talk.wav"; sleep 26
  xcrun simctl io "$dev" screenshot out/shot.png >/dev/null 2>&1
  cp out/talk.wav "$home/t.tmp"; mv "$home/t.tmp" "$home/sim_talk.wav"; sleep 9
  touch "$home/sim_stop"; sleep 8
  cp "$log" out/sim_log.csv
else xcrun simctl io "$dev" screenshot out/shot.png >/dev/null 2>&1; fi
kill -INT $rec; wait $rec 2>/dev/null
echo "最后还开着：$(alive)"
grep -E '^\[Sim\]' out/app.txt | head -40
cp ~/Library/Logs/DiagnosticReports/YukiTest*.ips out/ 2>/dev/null
[ -f out/sim_log.csv ] && python3 "$(dirname "$0")/report.py" out/sim_log.csv
exit 0
