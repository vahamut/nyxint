from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Literal

Urgency = Literal["low", "normal", "critical"]


class DunstError(RuntimeError):
    """dunstify / dunstctl Error"""


class Dunst:
    def __init__(self):
        pass

    @property
    def default_time_low(self):
        return 300

    @property
    def default_time_normal(self):
        return 300

    @property
    def default_time_critical(self):
        return 500

    def _x_env(self) -> dict[str, str]:
        env = os.environ.copy()
        env.setdefault("DISPLAY", ":0")
        xauth = Path("~/.Xauthority").expanduser()
        if xauth.exists():
            env.setdefault("XAUTHORITY", str(xauth))
        return env

    def notify_with_actions(
        summary: str,
        body: str = "",
        *,
        actions: list[tuple[str, str]] | None = None,
        timeout_ms: int | None = None,
        app_name: str = "nyx",
    ) -> str | None:
        """
        """
        if shutil.which("dunstify") is None:
            raise RuntimeError("not found dunstify")

        cmd = ["dunstify", "-a", app_name]
        if timeout_ms is not None:
            cmd.extend(["-t", str(timeout_ms)])

        for key, label in actions or []:
            cmd.extend(["-A", f"{key},{label}"])

        cmd.append(summary)
        if body:
            cmd.append(body)

        proc = subprocess.run(cmd, text=True, capture_output=True, check=False)
        choice = proc.stdout.strip()
        return choice or None

    def notify(
        self,
        summary: str,
        body: str = "",
        *,
        urgency: Urgency = "normal",
        timeout_ms: int | None = None,
        app_name: str = "nyx",
        icon: str | Path | None = None,
        replace_id: int | None = None,
        progress: int | None = None,
        hints: dict[str, str] | None = None,
    ) -> int | None:
        """
        """
        if shutil.which("dunstify") is None:
            raise DunstError("`dustify` is not found.")

        cmd: list[str] = [
            "dunstify",
            "-a",
            app_name,
            "-u",
            urgency,
            "--printid",
        ]

        if timeout_ms is not None:
            cmd.extend(["-t", str(timeout_ms)])
        if icon is not None:
            cmd.extend(["-i", str(Path(icon).expanduser())])
        if replace_id is not None:
            cmd.extend(["-r", str(replace_id)])
        if progress is not None:
            clamped = max(0, min(100, progress))
            cmd.extend(["-h", f"int:value:{clamped}"])
        if hints:
            for k, v in hints.items():
                cmd.extend(["-h", f"{k}:{v}"])

        cmd.append(summary)
        if body:
            cmd.append(body)

        proc = subprocess.run(cmd, env=self._x_env(), text=True, capture_output=True, check=False)
        if proc.returncode != 0:
            raise DunstError(f"Failed to send notification: {proc.stderr.strip()}")

        out = proc.stdout.strip()
        return int(out) if out.isdigit() else None


    def close_all(self) -> None:
        if shutil.which("dunstctl") is None:
            raise DunstError("dunstify not found.")
        proc = subprocess.run(["dunstctl", "close-all"], env=self._x_env(), text=True, capture_output=True, check=False)
        if proc.returncode != 0:
            raise DunstError(f"Failed to close notification: {proc.stderr.strip()}")


    def set_paused(self, paused: bool) -> None:
        if shutil.which("dunstctl") is None:
            raise DunstError("dunstctl not found")
        state = "true" if paused else "false"
        proc = subprocess.run(
            ["dunstctl", "set-paused", state],
            env=self._x_env(),
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            raise DunstError(f"Failed to change indling: {proc.stderr.strip()}")


if __name__ == "__main__":
    from dunst import notify, set_paused

    notify("auto suspend", "ON（300sec）", urgency="low", timeout_ms=3000)

    notif_id = notify("processing", "1/3", replace_id=None)
    notify("processing", "2/3", replace_id=notif_id, progress=66)

    set_paused(True)
    set_paused(False)
