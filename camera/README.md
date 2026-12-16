# 小橘相机桥（camera/）

把一台**便宜的 Wi-Fi 相机**接进小橘，**不用它原配的 App，也不经过相机厂商的云**。
实时画面只在「你家局域网 → 小橘云盘 → 查看端」之间走。

这台相机在小橘里就是多出来的一台**被控端**：控制端（小橘推送 / `scripts/遥控.py`）
照常按设备名发指令，它用现有协议回执。

## 能接哪些相机

用 **PPPP / CS2** 协议的那一大批便宜相机——App 常叫 **365Cam / IPC365 / iMiniCam /
CloudEdge / YCC365** 等，设备 ID 前缀是 **`DGOH` / `DGOK` / `PTZA`** 这类。
这类相机除了走厂商云，也支持在同一局域网里直连，协议已被公开逆清楚。

> ⚠️ **Kemo / Aiwit（EKEN 门铃）不属于这一类**。它的实时画面在原生库 `libVCTP2P.so`
> 里加密，目前没有公开的本地直连办法（见仓库里关于路线选择的讨论）。要实时画面、
> 又要脱离厂商云，就用上面这类 PPPP 相机。

判断你的相机是不是 PPPP 家：App 里的设备 ID 像 `DGOH-xxxxxx-xxxxx`；相机在局域网里
对 UDP 32108 的发现广播有回应；连的是 32100 端口的 P2P 服务器。

## 原理

- 相机侧：用 [aiopppp](https://github.com/devbis/aiopppp)（Apache-2.0）在局域网里发现、
  连接相机，XOR1 解混淆后取出 JPEG 帧。流用户名/密码默认 `admin` / `6666`
  （和 App 登录密码不是一回事）。
- 云侧：登录小橘云盘，盯着即时信箱 `遥控/<设备名>/收件`。
  - `info` → 相机信息
  - `photo` → 取一帧 JPEG，base64 放回执
  - `video`（带 `room`）→ 把 JPEG 帧按**类型 3** 推进 `role=pub&room=` 直播通道，
    小橘推送的查看器直接能看（和安卓被控端走同一条直播通道）
  - `cancel` → 停直播

帧格式（`stream.py`）和安卓 `StreamClient.kt`、小橘推送查看器字节级一致：
`[3][角度/90][8 字节毫秒时间戳，大端][JPEG]`。

## 跑

在**家里电脑**（和相机同一局域网、也能上小橘云盘）上：

```bash
pip install -r camera/requirements.txt
cp camera/.env.example camera/.env     # 填好云盘地址、令牌、设备名、口令、相机密码
set -a; . ./camera/.env; set +a
python3 camera/bridge.py               # 加 --log-level DEBUG 看详细日志
```

令牌、口令是秘密：只放环境变量 / `.env`，不要提交进仓库，也不要打进日志。

## 测

不用真相机、不用真云盘，离线跑：

```bash
python3 camera/test/test_stream.py     # 直播帧格式（只用标准库）
python3 camera/test/test_bridge.py     # 假云盘 + 假相机，全链路 info/photo/video/cancel
```

## 文件

- `stream.py`：把 JPEG 包成直播通道的帧（类型 1 / 3）。只用标准库。
- `cloud.py`：小橘云盘客户端——即时信箱收发 + 直播推流 `StreamPublisher`。用 aiohttp。
- `ppppcam.py`：相机来源。`CameraSource` 是接口，`PPPPCamera` 是 aiopppp 的实现。
- `config.py`：配置（从环境变量读）。
- `bridge.py`：被控端主循环，指令分发、回执、直播管理。入口。
- `test/`：离线测试。

## 还没做 / 已知限制

- 只走**即时信箱**。云盘服务端太旧（没有 `/api/agent/v1/relay`）时相机桥暂时不工作，
  日志会提示。文件信箱兜底还没接。
- 还没有**声音**和双向对讲（协议支持，桥还没做）。
- 还没有**移动侦测 / 事件录像**（可以在桥这侧用 JPEG 帧做，和安卓被控端对齐，后续再加）。
- `info` 的字段比较少（在线、设备）。相机的电量、Wi-Fi 信号等要再解析 PPPP 的设备状态。
- `PPPPCamera` 只在有真相机时才能验证；`stream.py`、`cloud.py`、`bridge.py` 的逻辑有离线测试覆盖。
- 不同型号对清晰度、旋转、PTZ 的支持不一样，`video_set` 这类调节还没接。
