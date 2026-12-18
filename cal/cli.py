import argparse
import re


_END_TIME_PREFIX = "__NYX_TO_END_TIME__:"
_END_TIME_RE = re.compile(r"^--(\d{4})$")


def _normalize_add_end_time(sub_args: list[str] | None) -> list[str] | None:
    if not sub_args:
        return sub_args

    normalized: list[str] = []
    in_add = False
    positional_count = 0
    seen_double_dash = False

    for token in sub_args:
        if token == "--":
            seen_double_dash = True
            normalized.append(token)
            continue

        if not in_add:
            if not token.startswith("-") and token == "add":
                in_add = True
                positional_count = 0
            normalized.append(token)
            continue

        # Inside 'add' subcommand
        if not seen_double_dash:
            m = _END_TIME_RE.match(token)
            if m and positional_count >= 1:
                # Rescue --HHMM following title (0) and start_at (1) as the positional end_at argument
                normalized.append(f"{_END_TIME_PREFIX}{m.group(1)}")
                positional_count += 1
                continue

        if not token.startswith("-") and not seen_double_dash:
            positional_count += 1

        normalized.append(token)

    return normalized


def _restore_add_end_time(val: str | None) -> str | None:
    if isinstance(val, str) and val.startswith(_END_TIME_PREFIX):
        return f"--{val[len(_END_TIME_PREFIX):]}"
    return val


class CLI:
    def __init__(self, sub_args: list[str] | None = None) -> None:
        parent = argparse.ArgumentParser(prog="nyx cal", description="Calendar", add_help=False)
        subparsers = parent.add_subparsers(dest="action", help="sub-command help")

        parent.add_argument("-D", "--run-daemon", action="store_true", help="Run daemon")
        parent.add_argument("-K", "--kill-daemon", action="store_true", help="Kill Daemon")
        parent.add_argument("-S", "--sync", action="store_true", help="Sync with calcurse apts.")

        # Sub: List
        parser_list = subparsers.add_parser("list", help="List schedules.")
        parser_list.add_argument("-l", "--latest", action="store_true", help="List schedules for three days.")

        # Sub: Add
        parser_add = subparsers.add_parser("add", help="Add new schedule.")
        parser_add.add_argument("title", type=str, help="Title of schedule")
        parser_add.add_argument("start_at", type=str, help="Start at (e.g. 2026-12-6--1000, 12-6--1000, 6--1000)")
        parser_add.add_argument("end_at", type=str, nargs="?", default=None, help="End at (e.g. --1500, 7--1500, 2026-12-6--1500)")
        parser_add.add_argument("-d", "--detail", type=str, default=None, help="Detail of schedule")
        parser_add.add_argument("-g", "--genre", type=str, default=None, help="genre name")
        parser_add.add_argument("-c", "--category", type=str, default=None, help="category name")

        prepared_args = _normalize_add_end_time(sub_args)
        self.__parent = parent
        args, remain = self.parent_parser.parse_known_args(prepared_args)
        if remain:
            args = self.parent_parser.parse_args(remain, namespace=args)

        if hasattr(args, "end_at"):
            args.end_at = _restore_add_end_time(args.end_at)

        self.__args = args

    @property
    def parent_parser(self):
        return self.__parent

    @property
    def args(self):
        return self.__args
