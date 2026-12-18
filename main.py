#!/usr/bin/env python3
import sys
import argparse
from pathlib import Path
from helpdoc import show_nyx_help
from theme import defines, helix, alacritty, fastfetch
from theme import tmux, background, posh
from power import power
from power import suspend
from health import health
from mtu.main import MtuCli
from todo.todo import Todo
from cal import cal, dbman
from upgrade import upgrade_helix, upgrade_nushell, upgrade_rustc


class Nyx:
    def __init__(self) -> None:
        self.__table = [
            helix.build,
            alacritty.build,
            fastfetch.build,
            tmux.build,
            background.build,
            posh.build
        ]

    @property
    def function_table(self):
        return self.__table

    @property
    def list_subcmds(self):
        return ['theme', 'power', 'health', 'mtu', 'do', 'cal', 'upgrade']

    def exit_with_notfound(self, path_to: Path, f = None, status: int = 1):
        if f is not None:
            print(f'`{f.__name__}`: ', end='')
        print(f'Not found the path: {path_to}')
        sys.exit(status)

    def __build_parser(self) -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(prog='nyx', add_help=False)
        subparser = parser.add_subparsers(dest='command')

        sub_theme = subparser.add_parser('theme', add_help=False)
        sub_theme.add_argument('--list', '-l', type=str, choices=['background', 'theme', 'asciiart'])
        sub_theme.add_argument('--set', '-s', type=str, nargs=3, default=['spring', 'blossom', 'butterfly'])
        sub_theme.add_argument('--background', '-B', nargs=2, default=['spring', 'blossom'])

        sub_power = subparser.add_parser('power', add_help=False)
        group = sub_power.add_mutually_exclusive_group(required=True)
        group.add_argument('--forge', '-f', action='store_true')
        group.add_argument('--zen', '-z', action='store_true')
        group.add_argument('--napon', '-n', action='store_true')
        group.add_argument('--napoff', '-N', action='store_true')
        group.add_argument('--watch', '-w', action='store_true')
        group.add_argument('--toggle', '-t', action='store_true')
        group.add_argument('--current', '-C', action='store_true')
        group.add_argument('--watch-daemonize', action='store_true')
        group.add_argument('--kill-daemon', action='store_true')

        sub_health = subparser.add_parser('health', add_help=False)
        sub_health.add_argument('--verbose', '-v', action='store_true')
        sub_health.add_argument('--memory', '-m', action='store_true')
        sub_health.add_argument('--zombie', '-z', action='store_true')
        sub_health.add_argument('--memfrag', '-M', action='store_true')
        sub_health.add_argument('--drop', '-D', action='store_true')

        subparser.add_parser('mtu', add_help=False)
        subparser.add_parser('do', add_help=False)
        subparser.add_parser('cal', add_help=False)

        sub_update = subparser.add_parser('upgrade', add_help=False)
        sub_update.add_argument('--helix', action='store_true')
        sub_update.add_argument('--nushell', action='store_true')
        sub_update.add_argument('--rustc', action='store_true')


        return parser

    def execute(self):
        if len(sys.argv) == 1 or (len(sys.argv) == 2 and sys.argv[1] in ('-h', '--help')):
            show_nyx_help()
            sys.exit(0)

        if len(sys.argv) >= 3 and (sys.argv[2] in ('-h', '--help')):
            subcmd = sys.argv[1]
            if subcmd in self.list_subcmds:
                show_nyx_help(subcmd)
                sys.exit(0)

        if len(sys.argv) == 2 and sys.argv[1] in self.list_subcmds:
            if sys.argv[1] == 'do':
                pass
            else:
                help_key = 'pulse' if sys.argv[1] == 'mtu' else sys.argv[1]
                show_nyx_help(help_key)
                sys.exit(0)

        parser = self.__build_parser()
        args, remaining_args = parser.parse_known_args()

        if args.command == 'theme':
            self.execute_sub_theme(args)
        elif args.command == 'power':
            self.execute_sub_power(args)
        elif args.command == 'mtu':
            self.execute_sub_mtu(remaining_args)
        elif args.command == 'do':
            sys.exit(self.execute_sub_todo(remaining_args))
        elif args.command == 'cal':
            sys.exit(self.execute_sub_cal(remaining_args))
        elif args.command == 'health':
            if args.drop:
                health.drop_caches()
                exit(0)
            show_all = not (args.memory or args.zombie or args.memfrag)
            if show_all or args.memory:
                pass
            if show_all or args.zombie:
                health.scan_zombie_processes()
            if show_all or args.memfrag:
                health.analyze_buddyinfo()
        elif args.command == 'upgrade':
            self.execute_sub_upgrade(args)
        else:
            breakpoint()

    def execute_sub_mtu(self, sub_args):
        cli = MtuCli()
        try:
            cli.execute(sub_args)
        finally:
            cli.close()

    def execute_sub_todo(self, sub_args: list[str]) -> int:
        todo = Todo(sub_args)
        try:
            return todo.run()
        finally:
            todo.db.close()

    def execute_sub_power(self, args):
        if args.zen or args.forge:
            mode = 'zen' if args.zen else 'forge'
            power.configure_power_mode(mode)
            return 0
        elif args.napon:
            return suspend.set_suspend_enabled(True)
        elif args.napoff:
            return suspend.set_suspend_enabled(False)
        elif args.watch:
            return suspend.watch_sleep_resume()
        elif args.watch_daemonize:
            return suspend.run_sleep_watch_daemon()
        elif args.kill_daemon:
            return suspend.kill_daemon()
        elif args.toggle:
            return suspend.toggle_suspend()
        elif args.current:
            return suspend.show_status()

    def execute_sub_cal(self, sub_args: list[str]):
        from cal.cli import CLI
        from cal import cal as cal_mod
        from cal import dbman as cal_dbman
        from cal import daemon as daemon_mod
        from rich import print

        parsed = CLI(sub_args).args
        db = cal_dbman.DbMan()
        try:
            if parsed.run_daemon:
                daemon_mod.run_daemon()
                print("Created daemon.")
                return 0
            if parsed.kill_daemon:
                daemon_mod.kill_daemon()
                print("Killed daemon.")
                return 0

            if parsed.sync:
                cal_mod.run_caldav_sync()
                events = cal_mod.get_upcoming(30)
                inserted, updated, deleted = db.sync_apts(events, days=30)
                print(
                    f"Synced: +{inserted} added, ~{updated} updated, -{deleted} deleted."
                )
                return 0

            if parsed.action == "list":
                days = 3 if parsed.latest else 30
                rows = db.fetch_upcoming(days)
                if not rows:
                    print("[red]No Events.[/red]")
                    return 1
                cal_mod.dump_events(rows, db)
                return 0

            if parsed.action == "add":
                genre_val = db.require_genre(parsed.genre) if getattr(parsed, "genre", None) else None
                cat_val = db.require_category(parsed.category) if getattr(parsed, "category", None) else None
                to_end = getattr(parsed, "end_at", None) or getattr(parsed, "to_end", None)

                line, detail_text = cal_mod.add_event_to_apts(
                    title=parsed.title,
                    start_at=parsed.start_at,
                    to_end=to_end,
                )
                cal_mod.run_caldav_sync()
                events = cal_mod.get_upcoming(30)
                db.sync_apts(events, days=30)
                print(f"[green]Appended to apts:[/green] {line}")
                print(f"[dim]Detail:[/dim] {detail_text}")
                if genre_val is not None or cat_val is not None:
                    print(
                        f"[dim]Genre/Category checked: genre={genre_val}, category={cat_val}[/dim]"
                    )
                return 0

            print("[yellow]Specify --sync, list, or add.[/yellow]")
            return 0
        finally:
            db.con.close()

    def execute_sub_upgrade(self, args):
        if args.helix:
            upgrade_helix.execute_upgrade()
        elif args.nushell:
            upgrade_nushell.execute_upgrade()
        elif args.rustc:
            upgrade_rustc.execute_upgrade()
        else:
            print('failed')

    def execute_sub_theme(self, args) -> None:
        if args.list:
            if args.list == 'background':
                self.list_background()
            elif args.list == 'theme':
                self.list_theme()
            elif args.list == 'asciiart':
                self.list_asciiart()
        elif args.background and ('--background' in sys.argv or '-B' in sys.argv):
            season, image = args.background
            background.build(season, image)
        elif args.set and ('--set' in sys.argv or '-s' in sys.argv):
            self.set_theme_entire(args) 

    def list_background(self):
        root = defines.PATH_DIR_BACKGROUND
        if not root.exists():
            print(f'The path is not found: {root}')

        for parent in root.glob('*'):
            if parent.is_dir():
                print(f'{parent.name}:')
                for child in parent.glob('*'):
                    print(f'    {child.name}')
            else:
                print(parent.name)

    def list_theme(self):
        root = defines.PATH_DIR_THEME_SOURCE
        if not root.exists():
            self.exit_with_notfound(root)

        for season_dir in root.glob('*'):
            if not season_dir.is_dir():
                continue
            print(f'{season_dir.name}:')
            for theme_dir in season_dir.glob('*'):
                if not theme_dir.is_dir():
                    continue                                    
                print(f'    {theme_dir.name}')

    def list_asciiart(self):
        root = defines.PATH_DIR_ASCIIART
        if not root.exists():
            self.exit_with_notfound(root)

        for asciiart in root.glob('*'):
            if asciiart.is_file():
                print(f'{asciiart.stem}')

    def set_theme_entire(self, args):
        season_name, theme_name, ascii_name = args.set
        root = defines.PATH_DIR_THEME_SOURCE
        if not root.exists():
            self.exit_with_notfound(root)

        theme = root / season_name / theme_name
        if not theme.exists():
            self.exit_with_notfound(theme)

        for f in self.function_table:
            print(f'[*] Loading {f.__name__}')
            if f == fastfetch.build:
                f(season_name, theme_name, ascii_name)
            else:
                f(season_name, theme_name)

if __name__ == '__main__':
    c = Nyx()
    c.execute()
