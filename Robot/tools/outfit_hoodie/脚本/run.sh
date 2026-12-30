#!/bin/bash
# 用法：bash run.sh [最多等几秒]：让 Marvelous Designer 执行 step.py，等它做完，打印结果
cd "$(dirname "$0")"; t=$(date +%s%N); printf %s "$t" > go.txt; n=$(( ${1:-60} * 4 ))
for ((i=0;i<n;i++)); do [ "$(cat done.txt 2>/dev/null)" = "$t" ] && { cat log.txt; exit; }; sleep .25; done; echo "还没做完（等了 ${1:-60} 秒）"; exit 1
