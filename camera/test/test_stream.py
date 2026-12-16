"""直播帧格式自测。只用标准库，直接跑：python3 camera/test/test_stream.py"""

import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import stream  # noqa: E402


def test_frame_ts_layout():
    jpeg = b"\xff\xd8\xff\xe0JFIF\xff\xd9"
    msg = stream.frame_ts(jpeg, rotation=0, ts=0x0102030405060708)
    assert msg[0] == 3, "第 1 字节应是类型 3"
    assert msg[1] == 0, "角度 0 → 0"
    assert msg[2:10] == bytes([1, 2, 3, 4, 5, 6, 7, 8]), "时间戳应是 8 字节大端"
    assert msg[10:] == jpeg, "后面就是原样 JPEG"
    assert len(msg) == len(jpeg) + 10


def test_rotation_byte():
    jpeg = b"x"
    assert stream.frame_ts(jpeg, rotation=0)[1] == 0
    assert stream.frame_ts(jpeg, rotation=90)[1] == 1
    assert stream.frame_ts(jpeg, rotation=180)[1] == 2
    assert stream.frame_ts(jpeg, rotation=270)[1] == 3
    assert stream.frame_ts(jpeg, rotation=360)[1] == 0, "360 回到 0"
    assert stream.frame_ts(jpeg, rotation=-90)[1] == 3, "负角度归一化"


def test_frame_plain_layout():
    jpeg = b"\xff\xd8abc\xff\xd9"
    msg = stream.frame_plain(jpeg, rotation=90)
    assert msg[0] == 1
    assert msg[1] == 1
    assert msg[2:] == jpeg


def test_ts_default_is_monotonic_ms():
    a = stream.monotonic_ms()
    b = stream.monotonic_ms()
    assert isinstance(a, int) and b >= a
    # 默认时间戳就是单调毫秒，能被解析成 8 字节大端
    msg = stream.frame_ts(b"x")
    ts = struct.unpack(">Q", msg[2:10])[0]
    assert ts >= a


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"\n全部通过（{len(tests)} 项）")


if __name__ == "__main__":
    main()
