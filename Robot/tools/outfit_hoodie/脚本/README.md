# 卫衣是怎么做出来的

成品是 [`Robot/live2d/outfits/hoodie.glb`](../../../live2d/outfits/hoodie.glb)：卫衣、裙子（连腰带、颈圈）、打底短裤三个网格，加上头发的偏移量。里面没有原模型的网格。

## 重新做一遍

在这个文件夹里运行。需要 Python（`numpy`、`scipy`、`Pillow`、`bpy`；Windows 上先设 `PYTHONUTF8=1`）、Marvelous Designer（企业离线版，带 Python 编辑器）和校服模型（`Robot/live2d/fetch-assets.sh` 下载）。

```sh
python avatar.py ../../../live2d/models/Yuki_outfit1.glb   # 人台 Yuki_人台_cm.obj
python collider.py 8 avatar_skirt.obj                       # 人台 + 裙子外形，模拟时撑着卫衣下摆
python skirt.py && python hoodie.py                         # 版片和缝线（改版型就改这两个）
bash run.sh 60                                              # 让 Marvelous Designer 缝合、模拟，导出 all.obj，存 yuki_hoodie.zprj
python build.py all.obj ../../../live2d/outfits/hoodie.glb  # 修网格、绑骨骼、画贴图，约 10 秒
```

`run.sh` 之前，先把 `job.py` 里的 `W` 改成这个文件夹的完整路径，贴进 Marvelous Designer 的 Python 编辑器运行一次。它每半秒看一眼 `go.txt`，内容变了就执行 `step.py`；放一个 `stop.txt` 就停。

`all.obj`、`yuki_hoodie.zprj` 不进仓库，留在做衣服的那台电脑上。

## 想改什么，改哪里

| 想改 | 位置 |
|------|------|
| 卫衣宽松、长短、帽子大小 | `hoodie.py` 开头的参数。帽子两侧太宽会把头发推开，现在特意收窄、放低 |
| 裙子的褶数、长短 | `skirt.py` 开头的 `YT`、`YH` 和褶数（20） |
| 蝴蝶结、抽绳、方扣的形状 | `parts.py`；位置在 `build.py` |
| 腰带、颈圈、颜色、爱心 | `build.py` |
| 头发离布多远 | `hairfix.py` 的 `gap`（毫米） |
| 跳舞时头发或手陷进布里 | `build.py` 里写进 `_TUCK` 的几个数，`--side`（裙子两侧，现在是 0）、`--up`（裙子上沿）。加大能盖住更多，太大腿或脖子会露出来 |
| 裙子左右多宽 | `build.py` 的 `--wide`（比校服的裙子宽几毫米）。太宽，手垂下来会被裙子挡住；太窄，胯会顶出来 |
| 去掉原模型哪些部分 | `Robot/live2d/src/garment.js` |

## 检查穿模

`检查/` 里的脚本要 `playwright`（用本机 Edge 就设 `CHANNEL=msedge`），并先在 8123 端口开网页：`python -m http.server 8123 --bind 127.0.0.1 --directory ../../../live2d`。

- `node 检查/mktest.cjs`：先打一个测试用的包。
- `node 检查/clip.cjs out/yuki_test.js dance_120bpm,hello 4`：按 60 帧推进物理，每 0.25 秒从 5 个角度数「不该看到的像素」（腿露出裙子、裙子露出卫衣、布盖住头发……）。设 `DUMP=图.png`，动作写成 `hello@2@45`（动作@秒@角度），就把这些像素标成橙色存图。
- `node 检查/real.cjs hoodie 图.png hello@2@45,Kiss@1.75@180`：同样推进物理，存 App 真正画出来的画面。
- `node 检查/same.cjs default`：原来的衣服在改动前后逐像素比。

「裙子盖住手」会把手本来就在身后的情况也算进去，只适合改动前后对比，不要求是 0。
