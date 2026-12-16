"""把一帧 JPEG 包成小橘直播通道的二进制消息。

小橘的直播通道（云盘服务端 /api/agent/v1/stream，查看端是小橘推送）里，
每一帧是一条 WebSocket 二进制消息，第 1 字节是类型。格式和安卓被控端
StreamClient.kt、小橘推送的查看器完全一致：

  1 = 画面（旧查看器）：     [1][角度/90][JPEG]
  3 = 画面带时间戳（新）：   [3][角度/90][采集时间 8 字节，毫秒，大端][JPEG]
  2 = 声音：                [2][格式][采集时间 8 字节][数据]
  4 = H.264 画面：          [4][角度/90][采集时间 8 字节][标志][Annex-B]

相机桥只发 JPEG，所以这里只做类型 1 和类型 3。时间戳是桥自己的单调时钟
（毫秒），只用来让查看端把画面排在一条时间线上，不是真实时间。

这个文件只用标准库，单独可测（见 test/test_stream.py）。
"""

from __future__ import annotations

import struct
import time


def monotonic_ms() -> int:
    """单调时钟，毫秒。画面都用同一个。"""
    return time.monotonic_ns() // 1_000_000


def _rotation_byte(rotation: int) -> int:
    """角度 → 角度/90（0、1、2、3）。和 StreamClient.kt 的算法一致。"""
    return ((rotation % 360 + 360) % 360) // 90


def frame_ts(jpeg: bytes, rotation: int = 0, ts: int | None = None) -> bytes:
    """类型 3：[3][角度/90][时间 8 字节，大端][JPEG]。"""
    if ts is None:
        ts = monotonic_ms()
    return bytes([3, _rotation_byte(rotation)]) + struct.pack(">Q", ts & 0xFFFFFFFFFFFFFFFF) + jpeg


def frame_plain(jpeg: bytes, rotation: int = 0) -> bytes:
    """类型 1（旧查看器）：[1][角度/90][JPEG]。"""
    return bytes([1, _rotation_byte(rotation)]) + jpeg
