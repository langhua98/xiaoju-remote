#!/bin/bash
# 在苹果模拟器里打开 App 测两遍：第一遍不画图，只跑动作和声音；第二遍试画图。记录放 out/。日志谁都能看，这里只打印数字。
set -uo pipefail
app=$1; id=com.langhua98.yukitest; here=$(dirname "$0"); mkdir -p out
rt=$(xcrun simctl list runtimes | grep -i '^iOS' | tail -1 | grep -oE 'com\.apple\.[^ ]+')
ty=$(xcrun simctl list devicetypes | grep -E 'iPhone 1[5-9] Pro Max' | head -1 | grep -oE 'com\.apple\.[^)]+'); echo "$rt $ty"
dev=$(xcrun simctl create yuki "$ty" "$rt"); xcrun simctl boot "$dev"; xcrun simctl bootstatus "$dev" -b >/dev/null 2>&1
xcrun simctl install "$dev" "$app" || { echo "::error::装不上"; exit 1; }
say -o out/talk.wav --data-format=LEI16@24000 "Hey, I missed you today. I was thinking about what we could do together this weekend. Maybe we could go for a walk, or watch a movie, or just stay in and talk all night. What do you feel like doing? Tell me everything, I really want to know."
data=$(xcrun simctl get_app_container "$dev" $id data)
one() { # 名字 不画图 等多久
  local n=$1 log= home i pid
  find "$data" -name sim_log.csv -delete
  SIMCTL_CHILD_SIM_NOPIC=$2 xcrun simctl launch --terminate-running-process --stdout="$PWD/out/$n.app.txt" --stderr="$PWD/out/$n.err.txt" "$dev" $id > out/$n.pid || { echo "::error::打不开"; return; }
  pid=$(grep -oE '[0-9]+$' out/$n.pid)
  for i in $(seq "$3"); do log=$(find "$data" -name sim_log.csv | head -1); [ -n "$log" ] && [ "$(wc -l < "$log")" -gt 30 ] && break; sleep 1; done
  echo "== $n：等了 $i 秒，记录 $([ -n "$log" ] && wc -l < "$log") 行，还开着：$(kill -0 "$pid" 2>/dev/null && echo 是 || echo 否)"
  if [ -z "$log" ] || [ "$(wc -l < "$log")" -le 30 ]; then
    sample "$pid" 5 -file out/$n.sample.txt >/dev/null 2>&1; xcrun simctl io "$dev" screenshot out/$n.png >/dev/null 2>&1; return; fi
  home=$(dirname "$log"); sleep 15
  cp out/talk.wav "$home/t.tmp"; mv "$home/t.tmp" "$home/sim_talk.wav"; sleep 12
  xcrun simctl io "$dev" screenshot out/$n.png >/dev/null 2>&1; sleep 12
  cp out/talk.wav "$home/t.tmp"; mv "$home/t.tmp" "$home/sim_talk.wav"; sleep 9
  touch "$home/sim_stop"; sleep 8
  echo "最后还开着：$(kill -0 "$pid" 2>/dev/null && echo 是 || echo 否)"
  cp "$log" out/$n.csv; grep -E '^\[(Sim|Yuki)\]' out/$n.app.txt | head -40; python3 "$here/report.py" out/$n.csv
}
one nopic 1 60
one pic 0 240
cp ~/Library/Logs/DiagnosticReports/YukiTest*.ips out/ 2>/dev/null
exit 0
