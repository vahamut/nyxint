from enum import IntEnum


class ScanStatus(IntEnum):
    SUCCESS = 0x0A01
    ERROR   = 0x0E01
    LOSS    = 0x0E02
    TIMEOUT = 0x0E03
    UNREACHABLE = 0x0E04
    FRAGMENTS = 0x0E05
    TOO_LONG = 0x0E06
    NO_ROUTE = 0x0E07

