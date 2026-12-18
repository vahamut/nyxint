from mtu import db
import subprocess
import sys
from enum import IntEnum, auto
import json
from datetime import datetime
from collections import defaultdict
from mtu.status import ScanStatus

class ShellCommandAlias(IntEnum):
    NONE = 0
    IP = auto()
    IP_SET = auto()
    PING = auto()
    IFUP = auto()
    IFDOWN = auto()


class Mtu:
    def __init__(self, mtu: int, range_top: int = 1500, range_bottom: int = 1200):
        if range_bottom > range_top:
            raise ValueError(f'Range is Wrong: Top: {range_top}/Bottom: {range_bottom}')
        allowed = range(range_bottom, range_top + 1)
        if mtu in allowed:
            self._raw = mtu
            self._payload = mtu - 28
        else:
            raise ValueError(f"Passing size not in properly range: {mtu} ({allowed})")

    @property
    def raw(self):
        return self._raw

    @property
    def payload(self):
        return self._payload


class MtuPulse:
    PING_RULES: list[tuple[str, str, ScanStatus]] = [
        ("1 received", "[ + ] SUCCESS", ScanStatus.SUCCESS),
        ("message too long", "[ - ] ERROR (Too Long)", ScanStatus.TOO_LONG),
        ("Frag needed", "[ - ] ERROR (Fragments)", ScanStatus.FRAGMENTS),
        ("unreachable", "[ ! ] UNREACHABLE (Network Lag)", ScanStatus.UNREACHABLE),
        ("No route", "[ - ] ERROR (No Route)", ScanStatus.NO_ROUTE),
        ("100% packet loss", "[ * ] LOSS", ScanStatus.LOSS),
    ]

    def __init__(self) -> None:
        self._results: dict[ScanStatus, set[db.DbTable]] = defaultdict(set)
        self.__is_success = False

    @property
    def is_success(self):
        return self.__is_success

    @is_success.setter
    def is_success(self, val: bool):
        self.__is_success = val

    @property
    def flags(self):
        return tuple(ScanStatus)

    def get_current_mtu(self) -> Mtu | None:
        command = ['/usr/bin/ip', '-j', 'link', 'show', 'dev', 'wlo1']
        try:
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            if result.stdout and result.stdout.strip():
                data = json.loads(result.stdout)
                if data[0] is None or data[0]['mtu'] is None:
                    raise ValueError("The `ip` command Failed to get current mtu value.")
                return Mtu(int(data[0]['mtu']))
            return None
        except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError, IndexError, ValueError) as e:
            print(f"🔒 Security/System Note: Failed to fetch current MTU safely: {e}", file=sys.stderr)
            return None

    def to_hex(self, val: int):
        return f"0x{val:04X}"

    def by_status(self, status: ScanStatus) -> set[db.DbTable]:
        return self._results.get(status, set())

    def max_mtu_by_status(self, status: ScanStatus) -> int | None:
        items = self.by_status(status)
        return max((r.mtu for r in items), default=None)

    def count_by_status(self) -> dict[ScanStatus, int]:
        return {status: len(items) for status, items in self._results.items()}

    def append_to_table(self, mtu: Mtu, status: ScanStatus):
        if not isinstance(status, ScanStatus):
            raise ValueError("The value `status` is not correctly.")
        result_node = db.DbTable(
            id=0,
            datetime=datetime.now(),
            mtu=mtu.raw,
            payload=mtu.payload,
            status=status
        )
        self._results[status].add(result_node)

    def scan(
        self,
        range_top: int = 1410,
        range_bottom: int = 1200,
        max_mtu: Mtu | None = None,
        interval: int = 10
    ):
        original_mtu = self.get_current_mtu()
        if max_mtu is None:
            max_mtu = Mtu(1500)

        self.command(ShellCommandAlias.IP, max_mtu)
        try:
            for mtu_raw in range(range_bottom, range_top + 1, interval):
                mtu = Mtu(mtu_raw)
                try:
                    output = self.command(ShellCommandAlias.PING, mtu=mtu)
                    for needle, label, status in self.PING_RULES:
                        if needle in output:
                            print(label, f"{mtu.raw} ({mtu.payload})")
                            self.append_to_table(mtu, status)
                            break
                    else:
                        print("[ ? ] UNKNOWN STATE", mtu.payload)
                        print(f"-> Debug output: {output.strip()}")
                        self.append_to_table(mtu, ScanStatus.ERROR)
                except subprocess.TimeoutExpired:
                    self.append_to_table(mtu, ScanStatus.TIMEOUT)
                    print(f"[ T ] TIMEOUT\tMTU: {mtu.raw}({mtu.payload})")
        finally:
            self.command(ShellCommandAlias.IP, original_mtu)

    def command(self, command_alias: ShellCommandAlias, mtu: Mtu | None = None):
        cmd = []
        if mtu is None:
            if command_alias == ShellCommandAlias.IFUP:
                cmd = ['ip', 'link', 'set', 'dev', 'wlo1', 'up']
            elif command_alias == ShellCommandAlias.IFDOWN:
                cmd = ['ip', 'link', 'set', 'dev', 'wlo1', 'down']
            else:
                raise ValueError(f"Unsupported command without MTU: {command_alias}")
        else:
            if command_alias == ShellCommandAlias.PING:
                cmd = ['/usr/bin/ping', '-M', 'do', '-s', str(mtu.payload), '-c', '1', '8.8.8.8']
            elif command_alias == ShellCommandAlias.IP:
                cmd = ['ip', 'link', 'set', 'dev', 'wlo1', 'mtu', str(mtu.raw)]
            else:
                raise ValueError(f"Unsupported command with MTU: {command_alias}")
        if cmd:
            print(f"Run: {"  ".join(cmd)}")
            result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=2)
            return result.stdout
        else:
            raise ValueError("Failed to run command: command is empty.")


    def check_pppoe(self):
        pathto = "/proc/net/dev"
        try:
            with open(pathto) as f:
                return "ppp" in f.read()
        except FileNotFoundError:
            raise FileNotFoundError(f"Checking PPPoE is failed: {pathto}")

    def update_config_mtu(self, mtu: Mtu):
        if self.check_pppoe():
            mtu = Mtu(1492)
        try:
            self.command(ShellCommandAlias.IP, mtu=mtu)
        except (subprocess.SubprocessError, ValueError) as e:
            print(f"Failed to update interface MTU: {e}")

    def update_config_mtu_with_iface(self, mtu: Mtu):
        if self.check_pppoe():
            mtu = Mtu(1492)
        try:
            self.command(ShellCommandAlias.IP, mtu=mtu)
            self.command(ShellCommandAlias.IFDOWN)
            self.command(ShellCommandAlias.IFUP)
        except (subprocess.SubprocessError, ValueError) as e:
            print(f"Failed to update interface MTU: {e}")
