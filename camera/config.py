"""相机桥的配置。

从环境变量读，方便在家里电脑上用一个 .env 或 systemd 单元跑。
令牌和口令是秘密，只从环境变量来，不写进仓库、不打进日志。
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Config:
    # —— 小橘云盘 ——
    cloud_base: str          # 云盘地址，如 https://node.tail823dbd.ts.net
    token: str               # agent 令牌 xa_…（要有 read + upload 权限）
    device_name: str         # 这台相机在小橘里的设备名（控制端按这个名字发指令）
    pair: str                # 配对口令（控制端发的 pair 要和这个一致）

    # —— 局域网里的 PPPP 相机 ——
    camera_ip: str           # 相机 IP；255.255.255.255 = 广播自动发现
    camera_id: str           # 相机设备 ID（如 DGOH-xxxxxx-xxxxx）；留空 = 发现到哪台用哪台
    camera_user: str         # PPPP 流用户名（通常 admin）
    camera_pass: str         # PPPP 流密码（通常 6666，和 App 登录密码不是一回事）
    rotation: int            # 画面旋转角度（0/90/180/270），装倒了就改这里

    # —— 行为 ——
    poll_wait: int           # 即时信箱长轮询等待秒数（<=25）
    idle_stop_s: float       # 开播后多久没人看就停
    left_stop_s: float       # 有人看过、人走了多久就停

    @staticmethod
    def from_env() -> "Config":
        def need(key: str) -> str:
            v = os.environ.get(key, "").strip()
            if not v:
                raise SystemExit(f"缺少环境变量 {key}")
            return v

        return Config(
            cloud_base=need("XJ_CLOUD").rstrip("/"),
            token=need("XJ_TOKEN"),
            device_name=os.environ.get("XJ_DEVICE", "门口").strip(),
            pair=os.environ.get("XJ_PAIR", "0").strip(),
            camera_ip=os.environ.get("CAM_IP", "255.255.255.255").strip(),
            camera_id=os.environ.get("CAM_ID", "").strip(),
            camera_user=os.environ.get("CAM_USER", "admin").strip(),
            camera_pass=os.environ.get("CAM_PASS", "6666").strip(),
            rotation=int(os.environ.get("CAM_ROTATION", "0")),
            poll_wait=min(25, int(os.environ.get("XJ_POLL_WAIT", "25"))),
            idle_stop_s=float(os.environ.get("XJ_IDLE_STOP", "20")),
            left_stop_s=float(os.environ.get("XJ_LEFT_STOP", "8")),
        )

    def inbox(self) -> str:
        return f"遥控/{self.device_name}/收件"

    def receipt_box(self, cmd_id: str) -> str:
        return f"遥控/{self.device_name}/回执/{cmd_id}"
