#!/bin/bash
# 在苹果模拟器里打开 App 自动测（不画图）：从“听你说”开口、实时通话断声。记录放 out/。日志谁都能看，这里只打印数字。
set -uo pipefail
app=$1; id=com.langhua98.yukitest; here=$(dirname "$0"); mkdir -p out
rt=$(xcrun simctl list runtimes | grep -i '^iOS' | tail -1 | grep -oE 'com\.apple\.[^ ]+')
ty=$(xcrun simctl list devicetypes | grep -E 'iPhone 1[5-9] Pro Max' | head -1 | grep -oE 'com\.apple\.[^)]+'); echo "$rt $ty"
dev=$(xcrun simctl create yuki "$ty" "$rt"); xcrun simctl boot "$dev"; xcrun simctl bootstatus "$dev" -b >/dev/null 2>&1
xcrun simctl install "$dev" "$app" || { echo "::error::装不上"; exit 1; }
xcrun simctl privacy "$dev" grant microphone $id
say -o out/long.wav --data-format=LEI16@24000 "Hey, I missed you today. I was thinking about what we could do together this weekend. Maybe we could go for a walk, or watch a movie, or just stay in and talk all night. What do you feel like doing? Tell me everything, I really want to know."
say -o out/short.wav --data-format=LEI16@24000 "Hey, I missed you today. What do you feel like doing tonight?"
data=$(xcrun simctl get_app_container "$dev" $id data)
steady() { # 等到连续 3 秒都是“听”的姿势、动画占满、没在说话，最多等 60 秒
  local i; for i in $(seq 60); do sleep 1; tail -n 91 "$log" | sed '$d' | awk -F, '$3!=0||$5!=0||$6!="Listening"||$7<1{b=1} END{exit b}' && { echo "站稳了，等了 $i 秒"; return; }; done; echo "60 秒还没站稳"
}
put() { cp "out/$1" "$home/t.tmp" && mv "$home/t.tmp" "$home/$2"; sleep "$3"; }
one() { # 名字 不画图 等多久
  local n=$1 log= i pid
  find "$data" -name sim_log.csv -delete; find "$data" -name sim_fix -delete
  SIMCTL_CHILD_SIM_NOPIC=$2 xcrun simctl launch --terminate-running-process --stdout="$PWD/out/$n.app.txt" --stderr="$PWD/out/$n.err.txt" "$dev" $id > out/$n.pid || { echo "::error::打不开"; return; }
  pid=$(grep -oE '[0-9]+$' out/$n.pid)
  for i in $(seq "$3"); do log=$(find "$data" -name sim_log.csv | head -1); [ -n "$log" ] && [ "$(wc -l < "$log")" -gt 30 ] && break; sleep 1; done
  echo "== ${n}：等了 $i 秒，记录 $([ -n "$log" ] && wc -l < "$log") 行，还开着：$(kill -0 "$pid" 2>/dev/null && echo 是 || echo 否)"
  if [ -z "$log" ] || [ "$(wc -l < "$log")" -le 30 ]; then
    sample "$pid" 5 -file out/$n.sample.txt >/dev/null 2>&1; xcrun simctl io "$dev" screenshot out/$n.png >/dev/null 2>&1; return; fi
  home=$(dirname "$log"); sleep 6; touch "$home/sim_listen"
  for k in 1 2 3; do      # 从“听你说”开口：现在的、改后的轮着来，各三遍，每次都等她站稳
    rm -f "$home/sim_fix"; steady; put short.wav sim_talk.wav 10
    touch "$home/sim_fix"; steady; put short.wav sim_talk.wav 10
  done
  rm -f "$home/sim_fix"; steady; put long.wav sim_slow.wav 32      # 实时通话，中途断声
  echo "最后还开着：$(kill -0 "$pid" 2>/dev/null && echo 是 || echo 否)"
  cp "$log" out/$n.csv; grep -E '^\[(Sim|Live|Yuki)\]' out/$n.app.txt | head -60; python3 "$here/report.py" out/$n.csv
}
one nopic 1 60      # 画图那遍不跑了：能画，但第一个画面就要好几分钟
cp ~/Library/Logs/DiagnosticReports/YukiTest*.ips out/ 2>/dev/null
exit 0
