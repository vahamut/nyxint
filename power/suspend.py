import os
import subprocess
import sys
from time import sleep
import signal
from pathlib import Path
import dunst


def on_resume(timeout_sec: int = 300) -> None:
    sleep(1)
    env = ensure_x_env()
    print("Back to sleep.", flush=True)

    subprocess.run(["xset", "s", str(timeout_sec), str(timeout_sec)], env=env, check=False)
    subprocess.run(
        ["xset", "dpms", str(timeout_sec), str(timeout_sec), str(timeout_sec)],
        env=env,
        check=False,
    )

    from . import power
    power.configure_power_mode('zen')


def watch_sleep_resume(timeout_sec: int = 300) -> int:
    """
    """
    cmd = [
        "gdbus",
        "monitor",
        "--system",
        "--dest",
        "org.freedesktop.login1",
        "--object-path",
        "/org/freedesktop/login1",
    ]
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
    except FileNotFoundError:
        print("Not found `gdbus`. Check libglib2.0-bin.", file=sys.stderr)
        return 1

    assert proc.stdout is not None
    for line in proc.stdout:
        if "PrepareForSleep" in line and "false" in line:
            on_resume(timeout_sec=timeout_sec)

    return proc.wait()

def ensure_x_env() -> dict[str, str]:
    env = os.environ.copy()
    env.setdefault("DISPLAY", ":0")
    xauth = os.path.expanduser("~/.Xauthority")
    if os.path.exists(xauth):
        env.setdefault("XAUTHORITY", xauth)
    return env


def run_cmd(cmd: list[str], env: dict[str, str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, env=env, text=True, capture_output=True)


def is_xss_lock_running(env: dict[str, str]) -> bool:
    res = run_cmd(["pgrep", "-f", "xss-lock"], env)
    return res.returncode == 0 and bool(res.stdout.strip())


def is_suspend_enabled(env: dict[str, str]) -> bool | None:
    res = run_cmd(["xset", "q"], env)
    if res.returncode != 0:
        return None
    return "DPMS is Enabled" in res.stdout


def set_suspend_enabled(enabled: bool, timeout_sec: int = 300) -> int:
    env = ensure_x_env()

    if enabled:
        r1 = run_cmd(["xset", "s", str(timeout_sec), str(timeout_sec)], env)
        r2 = run_cmd(["xset", "dpms", str(timeout_sec), str(timeout_sec), str(timeout_sec)], env)
        if r1.returncode != 0 or r2.returncode != 0:
            print("Failed to set xset.:", r1.stderr or r2.stderr, file=sys.stderr)
            return 1

        if not is_xss_lock_running(env):
            subprocess.Popen(
                ["xss-lock", "--", "systemctl", "suspend"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        print(f"Set `ON` to auto suspend.（{timeout_sec}sec / systemctl suspend）")
        return 0

    else:
        r1 = run_cmd(["xset", "-dpms"], env)
        r2 = run_cmd(["xset", "s", "off"], env)
        if r1.returncode != 0 or r2.returncode != 0:
            print("Set off xset:", r1.stderr or r2.stderr, file=sys.stderr)
            return 1

        print("Set `OFF` auto suspend.")
        return 0


def toggle_suspend(timeout_sec: int = 300) -> int:
    env = ensure_x_env()
    current = is_suspend_enabled(env)
    if current is None:
        print("Failed to get status DPMS", file=sys.stderr)
        return 1
    return set_suspend_enabled(not current, timeout_sec)


def show_status() -> int:
    env = ensure_x_env()
    dpms_enabled = is_suspend_enabled(env)
    if dpms_enabled is None:
        res = run_cmd(["xset", "q"], env)
        print("Failed to get status.:", res.stderr, file=sys.stderr)
        return 1

    msg = ''
    xss_running = is_xss_lock_running(env)
    msg += f"* DPMS:\t\t {'ON' if dpms_enabled else 'OFF'}\n"
    if is_daemon_running():
        msg += "* WATCH:\t RUNNING\n"
    else:
        msg += "* WATCH:\t STOPPED\n"
    msg += f"* XSS-LOCK:\t {'RUNNING' if xss_running else 'STOPPED'}\n"
    print(msg)
    notify = dunst.Dunst()
    notify.notify(summary="[nyx] power", body=msg)
    return 0

def daemonize(pidfile: str | None = None) -> None:
    pid = os.fork()
    if pid > 0:
        sys.exit(0)
    os.setsid()
    pid = os.fork()
    if pid > 0:
        sys.exit(0)

    os.chdir("/")
    os.umask(0o022)

    sys.stdout.flush()
    sys.stderr.flush()
    with open("/dev/null", "r", encoding="utf-8") as devnull_in, \
         open("/dev/null", "a+", encoding="utf-8") as devnull_out:
        os.dup2(devnull_in.fileno(), sys.stdin.fileno())
        os.dup2(devnull_out.fileno(), sys.stdout.fileno())
        os.dup2(devnull_out.fileno(), sys.stderr.fileno())

    if pidfile:
        with open(pidfile, "w", encoding="utf-8") as f:
            f.write(f"{os.getpid()}\n")
    dunst_handle = dunst.Dunst()
    dunst_handle.notify("[nyx] power", f"Start to daemon watch process as {os.getpid()}.")

def run_sleep_watch_daemon(
    timeout_sec: int = 300,
    pidfile: str | None = "/tmp/nyx-sleep.pid",
) -> int:
    if pidfile and is_daemon_running(pidfile=pidfile):
        print("Daemon is already running.")
        return 1

    daemonize(pidfile=pidfile)
    try:
        return watch_sleep_resume(timeout_sec=timeout_sec)
    finally:
        if pidfile:
            Path(pidfile).unlink(missing_ok=True)

def kill_daemon(pidfile: str | None = "/tmp/nyx-sleep.pid") -> int:
    if not pidfile:
        print("PID file path is not set.")
        return 1

    path = Path(pidfile)
    if not path.is_file():
        print("Daemon is not running (no PID file).")
        return 1

    try:
        pid = int(path.read_text(encoding="utf-8").strip())
    except ValueError:
        print(f"Invalid PID in {pidfile}.")
        path.unlink(missing_ok=True)
        return 1

    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        print(f"Process {pid} not found. Cleaning up stale PID file.")
        path.unlink(missing_ok=True)
        return 1
    except PermissionError:
        print(f"Permission denied when killing process {pid}.")
        return 1

    for _ in range(10):
        sleep(0.1)
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
    else:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    path.unlink(missing_ok=True)
    print(f"Stopped daemon (PID {pid}).")
    return 0

def is_daemon_running(
    pidfile: str = "/tmp/nyx-sleep.pid",
    expected_tokens: tuple[str, ...] = ("nyx", "power", "--watch-daemon"),
) -> bool:
    path = Path(pidfile)
    if not path.is_file():
        return False

    pid = 0
    try:
        pid = int(path.read_text(encoding="utf-8").strip())
        if pid <= 0:
            return False
        os.kill(pid, 0)
    except PermissionError:
        pass
    except (ValueError, ProcessLookupError, OSError):
        path.unlink(missing_ok=True)
        return False

    cmdline_path = Path(f"/proc/{pid}/cmdline")
    try:
        raw = cmdline_path.read_bytes()
        if not raw:
            return False
        args = [arg.decode("utf-8", errors="replace") for arg in raw.split(b"\x00") if arg]
        if all(any(token in arg for arg in args) for token in expected_tokens):
            return True
        path.unlink(missing_ok=True)
        return False
    except (FileNotFoundError, ProcessLookupError, PermissionError, OSError):
        return False
