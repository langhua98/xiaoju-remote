"""相机桥离线链路测试。

不用真相机、不用真云盘：
- 假云盘：aiohttp 起一个服务端，实现即时信箱（收发）和直播 WebSocket。
- 假相机：吐固定的 JPEG 帧。
把 Bridge 接上去，验证 info / photo / 错口令 / video 直播 全链路。

跑：python3 camera/test/test_bridge.py
"""

from __future__ import annotations

import asyncio
import base64
import os
import struct
import sys

from aiohttp import web

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import stream  # noqa: E402
from cloud import CloudClient  # noqa: E402
from config import Config  # noqa: E402
from ppppcam import CameraSource  # noqa: E402
import bridge as bridge_mod  # noqa: E402

FAKE_JPEG = b"\xff\xd8\xff\xe0" + b"JFIF-fake-photo" + b"\xff\xd9"


# —————————————————————— 假云盘 ——————————————————————
class MockCloud:
    def __init__(self):
        self.boxes: dict[str, list] = {}          # 信箱名 → 消息体列表
        self.stream_frames: dict[str, list] = {}  # 房间 → 收到的二进制帧
        self.ws_rooms: dict[str, web.WebSocketResponse] = {}
        self.runner = None
        self.port = 0

    async def _get_relay(self, request):
        box = request.query.get("box", "")
        msgs = self.boxes.pop(box, [])
        return web.json_response({"messages": [{"at": 0, "body": b} for b in msgs]})

    async def _post_relay(self, request):
        box = request.query.get("box", "")
        body = await request.json()
        self.boxes.setdefault(box, []).append(body)
        return web.json_response({"ok": True})

    async def _stream(self, request):
        room = request.query.get("room", "")
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self.ws_rooms[room] = ws
        self.stream_frames.setdefault(room, [])
        await ws.send_str('{"subs":1}')  # 假装有 1 个人在看
        async for msg in ws:
            if msg.type == web.WSMsgType.BINARY:
                self.stream_frames[room].append(msg.data)
            elif msg.type in (web.WSMsgType.CLOSE, web.WSMsgType.ERROR):
                break
        return ws

    async def start(self):
        app = web.Application()
        app.router.add_get("/api/agent/v1/relay", self._get_relay)
        app.router.add_post("/api/agent/v1/relay", self._post_relay)
        app.router.add_get("/api/agent/v1/stream", self._stream)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "127.0.0.1", 0)
        await site.start()
        self.port = site._server.sockets[0].getsockname()[1]

    async def stop(self):
        if self.runner:
            await self.runner.cleanup()

    def base(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def seed_inbox(self, box: str, cmd: dict):
        self.boxes.setdefault(box, []).append(cmd)


# —————————————————————— 假相机 ——————————————————————
class FakeCamera(CameraSource):
    def __init__(self):
        self.started = False

    async def start(self):
        self.started = True

    async def stop(self):
        self.started = False

    async def snapshot(self, timeout: float = 10.0) -> bytes:
        return FAKE_JPEG

    async def frames(self, stop: asyncio.Event):
        while not stop.is_set():
            yield FAKE_JPEG
            await asyncio.sleep(0.01)

    async def info(self) -> dict:
        return {"连接": "在线", "设备": "假相机"}


def make_cfg(base: str) -> Config:
    return Config(
        cloud_base=base, token="xa_test", device_name="门口", pair="0",
        camera_ip="127.0.0.1", camera_id="", camera_user="admin", camera_pass="6666",
        rotation=0, poll_wait=1, idle_stop_s=20, left_stop_s=8,
    )


# —————————————————————— 测试 ——————————————————————
async def _run():
    cloud_srv = MockCloud()
    await cloud_srv.start()
    cfg = make_cfg(cloud_srv.base())
    results = []

    def receipts(cmd_id: str) -> list:
        return cloud_srv.boxes.get(cfg.receipt_box(cmd_id), [])

    async with CloudClient(cfg.cloud_base, cfg.token) as cloud:
        bridge = bridge_mod.Bridge(cfg, cloud, FakeCamera())

        # 1. info
        await bridge.handle({"id": "c1", "do": "info", "pair": "0"})
        r = receipts("c1")
        assert r and r[0]["ok"] is True and "在线" in r[0]["text"], r
        assert r[0]["info"]["设备"] == "假相机"
        results.append("info")

        # 2. photo：回执里 base64 解回来就是那张假 JPEG
        await bridge.handle({"id": "c2", "do": "photo", "pair": "0"})
        r = receipts("c2")
        assert r and r[0]["ok"] is True, r
        got = base64.b64decode(r[0]["files"][0]["data"])
        assert got == FAKE_JPEG, "照片字节应原样回来"
        assert r[0]["files"][0]["name"] == "photo.jpg"
        results.append("photo")

        # 3. 错口令
        await bridge.handle({"id": "c3", "do": "info", "pair": "9999"})
        r = receipts("c3")
        assert r and r[0]["ok"] is False and r[0]["text"] == "配对口令不对", r
        results.append("错口令")

        # 4. 去重：同一个 id 第二次不再回
        n_before = len(receipts("c1"))
        await bridge.handle({"id": "c1", "do": "info", "pair": "0"})
        assert len(receipts("c1")) == n_before, "同一指令 id 不该处理两次"
        results.append("去重")

        # 5. video：开播 → 直播通道收到类型 3 帧，里面是假 JPEG → cancel 停
        await bridge.handle({"id": "c4", "do": "video", "pair": "0", "room": "遥控/门口/直播"})
        r = receipts("c4")
        assert r and r[0]["ok"] is True and r[0]["text"] == "开始直播", r
        # 等几帧到服务端
        for _ in range(100):
            if len(cloud_srv.stream_frames.get("遥控/门口/直播", [])) >= 3:
                break
            await asyncio.sleep(0.02)
        frames = cloud_srv.stream_frames.get("遥控/门口/直播", [])
        assert len(frames) >= 3, f"直播通道应收到帧，实际 {len(frames)}"
        f0 = frames[0]
        assert f0[0] == 3, "直播帧应是类型 3"
        ts = struct.unpack(">Q", f0[2:10])[0]
        assert ts > 0
        assert f0[10:] == FAKE_JPEG, "帧里应是相机的 JPEG"
        results.append("video 推流")

        # 6. cancel：停直播
        await bridge.handle({"id": "c5", "do": "cancel", "pair": "0"})
        r = receipts("c5")
        assert r and r[0]["ok"] is True, r
        assert bridge._live_task is None, "直播任务应已停"
        results.append("cancel")

        await bridge.close()

    await cloud_srv.stop()
    return results


def main():
    results = asyncio.run(_run())
    for name in results:
        print("ok", name)
    print(f"\n全部通过（{len(results)} 项）")


if __name__ == "__main__":
    main()
