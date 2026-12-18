from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from enum import IntEnum


class ScanStatus(IntEnum):
    SUCCESS = 0x0A01
    ERROR = 0x0E01
    LOSS = 0x0E02
    TIMEOUT = 0x0E03
    UNREACHABLE = 0x0E04
    FRAGMENTS = 0x0E05
    TOO_LONG = 0x0E06
    NO_ROUTE = 0x0E07


@dataclass(frozen=True)
class ScanResult:
    id: int
    datetime: datetime
    mtu: int
    payload: int
    status: ScanStatus


class ScanBuffer:
    def __init__(self) -> None:
        self._results: dict[ScanStatus, set[ScanResult]] = defaultdict(set)

    def add(self, mtu_actual: int, status: ScanStatus, record_id: int = 0) -> None:
        if mtu_actual < 0:
            raise ValueError("Invalid MTU value.")
        node = ScanResult(
            id=record_id,
            datetime=datetime.now(),
            mtu=mtu_actual,
            payload=mtu_actual - 28,
            status=status,
        )
        self._results[status].add(node)

    def by_status(self, status: ScanStatus) -> set[ScanResult]:
        return self._results.get(status, set())

    def all_results(self) -> list[ScanResult]:
        merged: list[ScanResult] = []
        for items in self._results.values():
            merged.extend(items)
        return merged

    def max_mtu(self, status: ScanStatus) -> int | None:
        items = self.by_status(status)
        return max((r.mtu for r in items), default=None)
