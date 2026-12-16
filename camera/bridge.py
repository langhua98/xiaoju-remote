"""相机桥主程序：把一台局域网 PPPP 相机，变成小橘里的一台被控端。

它登录小橘云盘，盯着自己的即时信箱收指令，用现有协议回执：
  info   → 相机信息
  photo  → 拍一张（从相机取一帧 JPEG，base64 放回执里）
  video  → 开始直播：把相机的 JPEG 帧按类型 3 推进 role=pub&room= 直播通道，
           小橘推送的查看器就能看到，和安卓被控端的直播是同一条通道。
  cancel → 停止直播

控制端（小橘推送 / scripts/遥控.py）基本不用改：这台相机就是多出来的一台设备。
实时画面全程只在「你家局域网 → 云盘 → 查看端」之间走，不经过相机厂商的云。

依赖 aiohttp（aiopppp 自带）。令牌、口令不打进日志。
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import logging
import time
from typing import Any, Optional

try:
    from . import stream
    from .cloud import CloudClient, RelayError, StreamPublisher
    from .config import Config
    from .ppppcam import CameraError, CameraSource, PPPPCamera
except ImportError:  # 直接当脚本跑
    import stream
    from cloud import CloudClient, RelayError, StreamPublisher
    from config import Config
    from ppppcam import CameraError, CameraSource, PPPPCamera

logger = logging.getLogger("camera.bridge")

MAX_INLINE = 5 * 1024 * 1024  # 回执里内联文件的上限（和 iPhone/安卓一致，5 MB）


def _now_str() -> str:
    return time.strftime("%m-%d %H:%M:%S")


class Bridge:
    """被控端循环。注入 cloud 和 camera，方便离线测试。"""

    def __init__(self, cfg: Config, cloud: CloudClient, camera: CameraSource):
        self.cfg = cfg
        self.cloud = cloud
        self.camera = camera
        self._seen: set[str] = set()           # 处理过的指令 id，防重复执行
        self._seen_order: list[str] = []
        self._live_task: Optional[asyncio.Task] = None
        self._live_stop: Optional[asyncio.Event] = None
        self._live_room: str = ""

    # —— 去重 ——
    def _already_done(self, cmd_id: str) -> bool:
        if cmd_id in self._seen:
            return True
        self._seen.add(cmd_id)
        self._seen_order.append(cmd_id)
        if len(self._seen_order) > 500:
            old = self._seen_order.pop(0)
            self._seen.discard(old)
        return False

    # —— 回执 ——
    async def _reply(self, cmd_id: str, body: dict[str, Any]) -> None:
        body.setdefault("id", cmd_id)
        body.setdefault("at", _now_str())
        try:
            await self.cloud.relay_send(self.cfg.receipt_box(cmd_id), body)
        except Exception as e:  # noqa: BLE001
            logger.warning("回执发不出去（%s）：%s", cmd_id, e)

    # —— 指令分发 ——
    async def handle(self, cmd: dict[str, Any]) -> None:
        cmd_id = str(cmd.get("id") or "")
        do = str(cmd.get("do") or "")
        if not cmd_id or not do:
            return
        if self._already_done(cmd_id):
            return

        # 配对口令
        if str(cmd.get("pair", "")) != self.cfg.pair:
            await self._reply(cmd_id, {"do": do, "ok": False, "text": "配对口令不对"})
            return

        logger.info("收到指令 %s：%s", cmd_id, do)
        try:
            if do == "info":
                await self._do_info(cmd_id, do)
            elif do == "photo":
                await self._do_photo(cmd_id, do)
            elif do in ("video", "live"):
                await self._do_video(cmd_id, do, cmd)
            elif do in ("cancel", "stop", "video_stop"):
                await self._do_cancel(cmd_id, do)
            else:
                await self._reply(cmd_id, {"do": do, "ok": False, "text": f"相机不支持指令 {do}"})
        except CameraError as e:
            await self._reply(cmd_id, {"do": do, "ok": False, "text": f"相机：{e}"})
        except Exception as e:  # noqa: BLE001
            logger.exception("处理 %s 出错", do)
            await self._reply(cmd_id, {"do": do, "ok": False, "text": f"出错：{e}"})

    async def _do_info(self, cmd_id: str, do: str) -> None:
        info = await self.camera.info()
        parts = "，".join(f"{k} {v}" for k, v in info.items())
        await self._reply(cmd_id, {"do": do, "ok": True, "text": parts or "相机在线", "info": info})

    async def _do_photo(self, cmd_id: str, do: str) -> None:
        jpeg = await self.camera.snapshot()
        if len(jpeg) > MAX_INLINE:
            await self._reply(cmd_id, {"do": do, "ok": False,
                                       "text": f"照片太大（{len(jpeg)//1024} KB），超过内联上限"})
            return
        b64 = base64.b64encode(jpeg).decode("ascii")
        await self._reply(cmd_id, {
            "do": do, "ok": True, "text": f"拍了一张（{len(jpeg)//1024} KB）",
            "files": [{"name": "photo.jpg", "data": b64}],
        })

    async def _do_video(self, cmd_id: str, do: str, cmd: dict[str, Any]) -> None:
        room = str(cmd.get("room") or "")
        if not room:
            await self._reply(cmd_id, {"do": do, "ok": False, "text": "直播指令缺少房间名 room"})
            return
        # 已经在直播：先停掉旧的，再开新的房间
        await self._stop_live()
        self._live_stop = asyncio.Event()
        self._live_room = room
        self._live_task = asyncio.create_task(self._live_loop(room, self._live_stop))
        await self._reply(cmd_id, {"do": "video", "ok": True, "text": "开始直播", "relay": False})

    async def _do_cancel(self, cmd_id: str, do: str) -> None:
        was = self._live_room
        await self._stop_live()
        await self._reply(cmd_id, {"do": do, "ok": True,
                                   "text": f"停了直播（{was}）" if was else "现在没在直播"})

    async def _stop_live(self) -> None:
        if self._live_stop:
            self._live_stop.set()
        if self._live_task:
            try:
                await asyncio.wait_for(self._live_task, timeout=10)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._live_task.cancel()
            except Exception as e:  # noqa: BLE001
                logger.debug("停直播时：%s", e)
        self._live_task = None
        self._live_stop = None
        self._live_room = ""

    async def _live_loop(self, room: str, stop: asyncio.Event) -> None:
        """连直播通道，把相机的帧推上去，直到 stop 或没人看。"""
        pub = StreamPublisher(self.cloud, room)
        try:
            await pub.connect()
        except Exception as e:  # noqa: BLE001
            logger.warning("连不上直播通道：%s", e)
            return
        logger.info("直播开始：房间 %s", room)
        try:
            async for jpeg in self.camera.frames(stop):
                if stop.is_set() or pub.closed:
                    break
                await pub.send(stream.frame_ts(jpeg, rotation=self.cfg.rotation))
                if pub.nobody_watching(self.cfg.idle_stop_s, self.cfg.left_stop_s):
                    logger.info("没人看了，停直播：房间 %s", room)
                    break
        except CameraError as e:
            logger.warning("直播取帧出错：%s", e)
        finally:
            await pub.close()
            logger.info("直播结束：房间 %s（发了 %d 帧，丢 %d）", room, pub.sent, pub.dropped)

    # —— 主循环 ——
    async def run_once(self) -> int:
        """收一轮信箱并处理。返回这一轮处理了几条。"""
        cmds = await self.cloud.relay_wait(self.cfg.inbox(), wait=self.cfg.poll_wait)
        for cmd in cmds:
            await self.handle(cmd)
        return len(cmds)

    async def run_forever(self) -> None:
        backoff = 1.0
        while True:
            try:
                await self.run_once()
                backoff = 1.0
            except RelayError as e:
                if e.missing:
                    logger.error("云盘服务端没有即时信箱（HTTP %d）。相机桥暂时只支持即时信箱，"
                                 "请把云盘服务端更新到带 /api/agent/v1/relay 的版本。", e.status)
                    await asyncio.sleep(30)
                else:
                    logger.warning("收信箱出错：%s", e)
                    await asyncio.sleep(backoff)
                    backoff = min(30.0, backoff * 2)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                logger.warning("收信箱出错：%s", e)
                await asyncio.sleep(backoff)
                backoff = min(30.0, backoff * 2)

    async def close(self) -> None:
        await self._stop_live()


async def amain(cfg: Config) -> None:
    camera = PPPPCamera(cfg.camera_ip, cfg.camera_id, cfg.camera_user, cfg.camera_pass)
    logger.info("连相机中…（%s）", cfg.camera_ip)
    await camera.start()
    async with CloudClient(cfg.cloud_base, cfg.token) as cloud:
        bridge = Bridge(cfg, cloud, camera)
        logger.info("相机桥就绪：设备名「%s」，盯着信箱 %s", cfg.device_name, cfg.inbox())
        try:
            await bridge.run_forever()
        finally:
            await bridge.close()
            await camera.stop()


def main() -> None:
    parser = argparse.ArgumentParser(description="小橘相机桥：把局域网 PPPP 相机接进小橘")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    cfg = Config.from_env()
    try:
        asyncio.run(amain(cfg))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
