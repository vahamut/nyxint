import sys
import argparse
import textwrap
import threading
import time
from mtu.mtu import MtuPulse, ShellCommandAlias, ScanStatus, Mtu
from mtu.mtuplot import PulsePlot
from mtu.db import Db


class MtuCli:
    def __init__(self):
        self.db = Db()
        self.pulse = MtuPulse()
        self.plotter = PulsePlot()
        self.plotter.what_status = self.plotter.status_mapper

    def __build_parser(self) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(prog="nyx mtu", description="📶 MTU Analyzer and Config tool")

        parser.add_argument("--current", "-C", action="store_true", help="Show current MTU value")
        parser.add_argument("--set", "-s", type=int, help="Update specific MTU.")
        parser.add_argument("--SET", type=int, help="Update specific MTU and UP/DOWN Interface.")

        subparsers = parser.add_subparsers(dest="command", help="sub commands")

        sub_scan = subparsers.add_parser("scan", help="Scan MTU range")
        sub_scan.add_argument("-r", "--range", type=int, nargs=2, default=[1400, 1200], metavar="(TOP BOTTOM)")
        sub_scan.add_argument("-i", "--interval", type=int, default=10)
        sub_scan.add_argument("--commit", "-c", action="store_true")
        sub_scan.add_argument("--update", "-u", action="store_true")

        subparsers.add_parser("plot", help="Show graph")

        sub_max = subparsers.add_parser("max", help="Show max MTU value")
        sub_max.add_argument("--succeed", "-S", action="store_true")
        sub_max.add_argument("--error", "-E", action="store_true")
        sub_max.add_argument("--loss", "-L", action="store_true")
        sub_max.add_argument("--timeout", "-T", action="store_true")
        sub_max.add_argument("--all", "-A", action="store_true")

        return parser

    def execute(self, sub_args: list[str]):
        parser = self.__build_parser()

        if not sub_args:
            parser.print_help()
            return

        args = parser.parse_args(sub_args)

        if args.current:
            current = self.pulse.get_current_mtu()
            print(f"Current MTU: {current.raw if current else 'Unknown'}")
            return

        if args.set is not None:
            self.pulse.update_config_mtu(Mtu(args.set))
            return
        if args.SET is not None:
            self.pulse.update_config_mtu_with_iface(Mtu(args.SET))
            return

        if args.command == "scan":
            current = self.pulse.get_current_mtu()
            current_mtu = current.raw if current else None

            self.pulse.scan(
                range_top=args.range[0],
                range_bottom=args.range[1],
                interval=args.interval,
            )

            if args.commit:
                self.db.save_all_logs(self.pulse._results)
                print("Done commit.")

            if args.update:
                best_mtu = self.pulse.max_mtu_by_status(ScanStatus.SUCCESS)
                if best_mtu is not None:
                    self.pulse.update_config_mtu(Mtu(best_mtu))
                    print(f"Update succeeded: {current_mtu} -> {best_mtu}")

        elif args.command == "plot":
            raw_logs = self.db.fetch_raw_logs()
            if raw_logs:
                self.plotter.generate_timeline(raw_logs=raw_logs)
            else:
                print("No Data.")

        elif args.command == "max":
            if args.succeed:
                print(self.db.fetch_max_mtu(ScanStatus.SUCCESS))
            elif args.error:
                print(self.db.fetch_max_mtu(ScanStatus.FRAGMENTS))
            elif args.loss:
                print(self.db.fetch_max_mtu(ScanStatus.LOSS))
            elif args.timeout:
                print(self.db.fetch_max_mtu(ScanStatus.TIMEOUT))
            elif args.all:
                current = self.pulse.get_current_mtu()
                max_succeed = self.db.fetch_max_mtu(ScanStatus.SUCCESS)
                max_error = self.db.fetch_max_mtu(ScanStatus.FRAGMENTS)
                max_loss = self.db.fetch_max_mtu(ScanStatus.LOSS)
                max_timeout = self.db.fetch_max_mtu(ScanStatus.TIMEOUT)

                s = textwrap.dedent(f"""
                    Max values:
                        <Current> {current.raw if current else "Empty"}
                        Stats:
                            * Succeed: {max_succeed if max_succeed is not None else "Empty"}
                            * Error: {max_error if max_error is not None else "Empty"}
                            * Loss: {max_loss if max_loss is not None else "Empty"}
                            * Timeout: {max_timeout if max_timeout is not None else "Empty"}
                """)
                print(s)

    def close(self):
        self.db.close_db()
