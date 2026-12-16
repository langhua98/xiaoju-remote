"""小橘云盘客户端：即时信箱（收发指令/回执）+ 直播推流。

协议和 AGENTS.md、安卓被控端一致：
- 即时信箱：POST/GET /api/agent/v1/relay?box=<信箱名>，令牌放 Authorization: Bearer。
- 直播：WebSocket /api/agent/v1/stream?role=pub&room=<房间名>，一帧一条二进制消息，
  服务端发文本 {"subs":N} 告诉有几个人在看。帧格式见 stream.py。

只用 aiohttp（aiopppp 自带）。令牌不打进日志。
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Optional
from urllib.parse import quote

import aiohttp

logger = logging.getLogger("camera.cloud")


class CloudClient:
    """即时信箱收发。一个长连接的 aiohttp 会话。"""

    def __init__(self, base: str, token: str):
        self.base = base.rstrip("/")
        self.token = token
        self._session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self) -> "CloudClient":
        self._session = aiohttp.ClientSession(
            headers={"Authorization": f"Bearer {self.token}"},
        )
        return self

    async def __aexit__(self, *exc) -> None:
        if self._session:
            await self._session.close()
            self._session = None

    @property
    def session(self) -> aiohttp.ClientSession:
        if not self._session:
            raise RuntimeError("CloudClient 还没打开（用 async with）")
        return self._session

    def _relay_url(self, box: str, wait: Optional[int] = None) -> str:
        url = f"{self.base}/api/agent/v1/relay?box={quote(box, safe='')}"
        if wait is not None:
            url += f"&wait={wait}"
        return url

    async def relay_wait(self, box: str, wait: int = 25) -> list[dict[str, Any]]:
        """长轮询收件。返回每条消息的 body（已是 dict）。没消息时最多等 wait 秒返回空列表。"""
        url = self._relay_url(box, wait=min(25, wait))
        async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=wait + 10)) as r:
            if r.status != 200:
                text = await r.text()
                raise RelayError(r.status, text[:200])
            data = await r.json()
        out = []
        for m in data.get("messages", []):
            body = m.get("body")
            if isinstance(body, dict):
                out.append(body)
        return out

    async def relay_send(self, box: str, body: dict[str, Any]) -> None:
        """发一条消息到信箱（最多 8 MB）。"""
        url = self._relay_url(box)
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        async with self.session.post(
            url, data=raw, headers={"Content-Type": "application/json"},
            timeout=aiohttp.ClientTimeout(total=30),
        ) as r:
            if r.status not in (200, 204):
                text = await r.text()
                raise RelayError(r.status, text[:200])

    def stream_pub_url(self, room: str) -> str:
        b = self.base
        if b.startswith("https://"):
            b = "wss://" + b[len("https://"):]
        elif b.startswith("http://"):
            b = "ws://" + b[len("http://"):]
        return f"{b}/api/agent/v1/stream?role=pub&room={quote(room, safe='')}"


class RelayError(Exception):
    def __init__(self, status: int, text: str = ""):
        super().__init__(f"relay HTTP {status} {text}")
        self.status = status
        self.text = text

    @property
    def missing(self) -> bool:
        """服务端还是旧版本、没有即时信箱（该退回文件信箱）。"""
        return self.status in (404, 405, 501)


class StreamPublisher:
    """一个房间的直播推流端：连 WebSocket、发帧、知道有几个人在看、该不该停。"""

    # 发送缓冲积压超过这么多字节就丢帧（网络跟不上时，保证画面是新的）
    MAX_BUFFER = 256 * 1024

    def __init__(self, cloud: CloudClient, room: str):
        self.cloud = cloud
        self.room = room
        self.ws: Optional[aiohttp.ClientWebSocketResponse] = None
        self.subs = -1               # 几个人在看；-1 = 服务端还没说
        self.sent = 0
        self.dropped = 0
        self._ever_watched = False
        self._zero_since = 0.0
        self._reader: Optional[asyncio.Task] = None
        self.closed = False

    async def connect(self, timeout: float = 20.0) -> None:
        url = self.cloud.stream_pub_url(self.room)
        self.ws = await self.cloud.session.ws_connect(
            url, timeout=aiohttp.ClientWSTimeout(ws_close=timeout), heartbeat=20,
        )
        self._reader = asyncio.create_task(self._read_loop())

    async def _read_loop(self) -> None:
        assert self.ws is not None
        try:
            async for msg in self.ws:
                if msg.type == aiohttp.WSMsgType.TEXT:
                    try:
                        n = json.loads(msg.data).get("subs")
                    except (ValueError, AttributeError):
                        continue
                    if isinstance(n, int):
                        self.subs = n
                        if n > 0:
                            self._ever_watched = True
                            self._zero_since = 0.0
                        elif self._zero_since == 0.0:
                            self._zero_since = time.monotonic()
                elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSING,
                                  aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                    break
        except Exception as e:  # noqa: BLE001
            logger.debug("直播读循环结束：%s", e)
        finally:
            self.closed = True

    def _buffered_bytes(self) -> int:
        """发送缓冲里积压多少字节；取不到就当 0。"""
        try:
            tr = self.ws._writer.transport  # type: ignore[union-attr]
            return tr.get_write_buffer_size()
        except Exception:  # noqa: BLE001
            return 0

    async def send(self, frame: bytes) -> bool:
        """发一帧。积压太多就丢掉这一帧。"""
        if self.ws is None or self.closed or self.ws.closed:
            return False
        if self._buffered_bytes() > self.MAX_BUFFER:
            self.dropped += 1
            return False
        try:
            await self.ws.send_bytes(frame)
            self.sent += 1
            return True
        except Exception as e:  # noqa: BLE001
            logger.debug("发帧失败：%s", e)
            self.closed = True
            return False

    @property
    def watchers(self) -> int:
        return max(0, self.subs)

    def nobody_watching(self, start_wait_s: float, left_wait_s: float) -> bool:
        """该停了吗：开播后一直没人来看，或者看的人都走了一段时间。"""
        if self.subs != 0 or self._zero_since == 0.0:
            return False
        waited = time.monotonic() - self._zero_since
        return waited >= (left_wait_s if self._ever_watched else start_wait_s)

    async def close(self) -> None:
        self.closed = True
        if self._reader:
            self._reader.cancel()
        if self.ws and not self.ws.closed:
            try:
                await self.ws.close()
            except Exception:  # noqa: BLE001
                pass
