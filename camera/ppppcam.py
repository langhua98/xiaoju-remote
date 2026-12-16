"""相机侧：把局域网里的 PPPP 相机封装成一个取 JPEG 帧的来源。

PPPP 是一大批便宜 Wi-Fi 相机（App 叫 365Cam / IPC365 / CloudEdge / YCC365 …，
设备 ID 前缀 DGOH / DGOK / PTZA 等）用的点对点协议。它们除了走厂商云，也支持
在同一个局域网里直接连——不经过任何云。协议细节和实现用现成的 aiopppp 库
（Apache-2.0），这里只封装成小橘要用的两件事：拍一张、连续取帧。

CameraSource 是抽象接口，离线测试时注入一个假相机（见 test/）。
PPPPCamera 是真的实现，要有相机硬件才能验证。
"""

from __future__ import annotations

import asyncio
import logging
from typing import AsyncIterator, Optional

logger = logging.getLogger("camera.pppp")


class CameraError(Exception):
    pass


class CameraSource:
    """相机来源接口。桥只认这个，不关心背后是真相机还是假相机。"""

    async def start(self) -> None:
        """连上相机，准备好取帧。"""
        raise NotImplementedError

    async def stop(self) -> None:
        """断开。"""
        raise NotImplementedError

    async def snapshot(self, timeout: float = 10.0) -> bytes:
        """取一张 JPEG（字节）。"""
        raise NotImplementedError

    def frames(self, stop: asyncio.Event) -> AsyncIterator[bytes]:
        """连续取 JPEG 帧，直到 stop 被设上。返回异步生成器。"""
        raise NotImplementedError

    async def info(self) -> dict:
        """相机信息（型号、在线、电量等，拿得到多少给多少）。"""
        return {}


class PPPPCamera(CameraSource):
    """用 aiopppp 连一台局域网 PPPP 相机。"""

    def __init__(self, ip: str, dev_id: str = "", user: str = "admin", password: str = "6666"):
        self.ip = ip
        self.dev_id = dev_id
        self.user = user
        self.password = password
        self._session = None  # aiopppp Session
        self._discovery = None

    async def start(self, connect_timeout: float = 15.0) -> None:
        # 延迟导入：没装 aiopppp 也能跑单元测试（测试用假相机）
        from aiopppp.discover import Discovery

        found: asyncio.Future = asyncio.get_running_loop().create_future()

        def on_found(device):
            if self._session is not None or found.done():
                return
            if self.dev_id and not device.dev_id.dev_id.startswith(self.dev_id.split("-")[0]):
                # 指定了设备 ID 就只认它（按前缀宽松匹配，不同固件序列号写法略有差别）
                if device.dev_id.dev_id != self.dev_id:
                    logger.debug("跳过不匹配的相机 %s", device.dev_id.dev_id)
                    return
            found.set_result(device)

        self._discovery = Discovery(remote_addr=self.ip)
        disc_task = asyncio.create_task(self._discovery.discover(on_found, period=2))
        try:
            device = await asyncio.wait_for(found, timeout=connect_timeout)
        except asyncio.TimeoutError:
            disc_task.cancel()
            raise CameraError(f"没找到相机（{self.ip}）：检查相机是否在同一局域网、是否 2.4G Wi-Fi")
        finally:
            disc_task.cancel()
            if self._discovery and self._discovery.transport:
                self._discovery.transport.close()

        from aiopppp.session import make_session

        self._session = make_session(
            device, on_device_lost=self._on_lost, login=self.user, password=self.password,
        )
        self._session.start()
        logger.info("相机已连上：%s @ %s", device.dev_id.dev_id, device.addr)

    def _on_lost(self, device) -> None:
        logger.warning("相机掉线：%s", device.dev_id)
        self._session = None

    async def stop(self) -> None:
        if self._session:
            try:
                self._session.stop()
            except Exception:  # noqa: BLE001
                pass
            self._session = None

    async def _next_frame(self, timeout: float) -> bytes:
        if not self._session:
            raise CameraError("相机没连上")
        frame = await asyncio.wait_for(self._session.frame_buffer.get(), timeout=timeout)
        return bytes(frame.data)

    async def snapshot(self, timeout: float = 10.0) -> bytes:
        if not self._session:
            raise CameraError("相机没连上")
        started_here = not self._session.is_video_requested
        if started_here:
            await self._session.start_video()
        try:
            # 丢掉第一帧可能是半截，取第二帧更稳
            await self._next_frame(timeout)
            return await self._next_frame(timeout)
        finally:
            if started_here:
                await self._session.stop_video()

    async def frames(self, stop: asyncio.Event) -> AsyncIterator[bytes]:
        if not self._session:
            raise CameraError("相机没连上")
        await self._session.start_video()
        try:
            while not stop.is_set():
                try:
                    yield await self._next_frame(timeout=10.0)
                except asyncio.TimeoutError:
                    if stop.is_set():
                        break
                    logger.debug("10 秒没取到帧，继续等")
        finally:
            if self._session:
                await self._session.stop_video()

    async def info(self) -> dict:
        d: dict = {"连接": "在线" if self._session else "离线"}
        if self._session:
            d["设备"] = str(getattr(self._session, "dev", "") or self.dev_id or self.ip)
        return d
