import sys
import argparse
import textwrap
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from rich import print, box
from rich.console import Group
from rich.panel import Panel
from rich.rule import Rule
from .dbman import DbColumn, DbGenre, DbMan, DbPriority, TableCategory, TableGenre, DbCategory, TablePriority
from .cli import CLI

# require feature search by title
# require feature listing by days


class Todo:
    def __init__(self, sub_args: list[str] | None = None) -> None:
        self.__cli = CLI(sub_args)
        self.__db = DbMan()

    @property
    def db(self):
        return self.__db

    @property
    def args(self):
        return self.__cli.args

    def _sort_by_priority_asc(self, rows):
        return sorted(rows, key=lambda r: r[6])

    def _parse_rm_ids(self, targets: list[str]) -> tuple[list[int], bool]:
        ids: list[int] = []
        has_error = False

        for token in targets:
            if token.isdigit():
                val = int(token)
                if val > 0:
                    ids.append(val)
                else:
                    print(f"[red]Invalid id: {token}[/red]")
                    has_error = True
            elif "-" in token:
                parts = token.split("-", 1)
                if parts[0].isdigit() and parts[1].isdigit():
                    start, end = int(parts[0]), int(parts[1])
                    if start <= end and start > 0:
                        ids.extend(range(start, end + 1))
                    else:
                        print(f"[red]Invalid range: {token}[/red]")
                        has_error = True
                else:
                    print(f"[red]Invalid target: {token}[/red]")
                    has_error = True
            else:
                print(f"[red]Invalid target: {token}[/red]")
                has_error = True

        return list(dict.fromkeys(ids)), has_error

    def _resolve_enum_value(self, label: str, cli_value: str | None, require_fn) -> int:
        if cli_value:
            return require_fn(cli_value)

        retry_count = 0
        while retry_count <= 2:
            print(f'{label} ([yellow]{retry_count + 1}/2[/yellow] or q key)> ', end='')
            user_input = input().strip()
            if user_input == 'q':
                return -1
            resolved = require_fn(user_input)
            if resolved >= 0:
                return resolved
            retry_count += 1
        return -1

    def _build_panel(self, row) -> Panel:
        todo_id, timestamp, title, genre, category, content, priority, done = row
        genre_name = next(
        (k.lower() for k, v in TableGenre.items() if v == genre),
        "[yellow]UNKNOWN[/yellow]",
        )
        category_name = next(
        (k.lower() for k, v in TableCategory.items() if v == category),
        "[yellow]UNKNOWN[/yellow]",
        )

        txt_header = (
            f"[dim][green] {timestamp} [/green][/dim]"
            f" [[green]{genre_name}[/green] [white]▶[/white]"
            f" [magenta]{category_name}[/magenta]]"
        )
        indented_content = textwrap.indent(content.strip(), "    ")

        if done:
            title_format = f"[dim][green]✔[/green] [strike]{title}[/strike][/dim]"
            border_color = "bright_black"
        elif priority == DbPriority.LEVEL_1:
            title_format = f"[bold][bright_yellow]●[/bright_yellow] {title}[/bold]"
            border_color = "yellow"
        elif priority == DbPriority.LEVEL_2:
            title_format = f"[bold][red]●[/red] {title}[/bold]"
            border_color = "red"
        else:
            title_format = f"[bold][white]● [/white]{title}[/bold]"
            border_color = "bright_blue"

        panel_content = Group(
            title_format,
            Rule(style="#6E6E6E"),
            indented_content,
        )

        return Panel(
            panel_content,
            title=txt_header,
            title_align="left",
            subtitle=f"[dim][bold][white] {todo_id} [/white][/bold][/dim]",
            subtitle_align="right",
            border_style=border_color,
        )

    def _build_panel_with_count(self, rows) -> Panel | None:
        if not rows:
            return None

        first_row = rows[0]
        if len(first_row) >= 8:
            total_count = first_row[-1]
            data_rows = [r[:-1] for r in rows]
        else:
            total_count = len(rows)
            data_rows = rows

        first_genre = data_rows[0][3]
        first_category = data_rows[0][4]
        genre_name = next(
            (k.lower() for k, v in TableGenre.items() if v == first_genre),
            "[yellow]UNKNOWN[/yellow]",
        )
        category_name = next(
            (k.lower() for k, v in TableCategory.items() if v == first_category),
            "[yellow]UNKNOWN[/yellow]",
        )
        header_title = (
            f"[bold white on dark_green] {genre_name} "
            f"[/bold white on dark_green][bold bright_cyan on grey23] ▶ "
            f"[/bold bright_cyan on grey23][bold white on dark_magenta] {category_name} [/bold white on dark_magenta]"
        )
        child_panels = [self._build_panel(row) for row in data_rows]
        body = Group(*child_panels)

        return Panel(
            body,
            title=header_title,
            title_align="left",
            subtitle=f"[bold][cyan]Total: {total_count}[/cyan][/bold]",
            subtitle_align="right",
            border_style="bright_cyan",
        )

    def _filter_and_dump(
        self,
        keyword: str | None = None,
        limit: int | None = None,
        empty_message: str = "[red]No Results found.[/red]",
    ):
        genre = (
            self.db.require_genre(self.args.genre) if self.args.genre else None
        )
        category = (
            self.db.require_category(self.args.category)
            if self.args.category
            else None
        )

        if genre is not None and genre < 0:
            return
        if category is not None and category < 0:
            return

        priority = None
        if self.args.PRIORITY1 and not self.args.PRIORITY2:
            priority = DbPriority.LEVEL_1
        elif self.args.PRIORITY2 and not self.args.PRIORITY1:
            priority = DbPriority.LEVEL_2

        done_filter = 1 if self.args.DONE else 0

        rows = self.db.search_todos(
            keyword=keyword,
            genre=genre,
            category=category,
            priority=priority,
            done=done_filter,
            days_spec=self.args.days,
            limit=limit,
        )

        if rows:
            self.dump(rows)
        else:
            print(empty_message)

    def run(self) -> int:
        if self.args.REMOVE_ALL:
            self.removeall(True)
            return 0

        if self.args.action == 'amount':
            rows = self.db.get_count_with_content(self.args.genre, self.args.category)
            self.dump_with_count(rows)
            return 0
        if self.args.action is None:
            self._filter_and_dump(empty_message="[red]No data found.[/red]")
            return 0
        elif self.args.action == "add":
            self.add()
            return 0
        elif self.args.action == "rows":
            if self.args.limit and self.args.limit > 0:
                self._filter_and_dump(
                    limit=self.args.limit, empty_message="[red]None.[/red]"
                )
            return 0
        elif self.args.action == "update":
            self.update(self.args.id, self.args.content, self.args.category)
            return 0
        elif self.args.action == "search":
            self._filter_and_dump(
                keyword=self.args.keyword,
                empty_message="[red]No Results found.[/red]",
            )
            return 0
        elif self.args.action == 'open':
            if self.args.clip:
                self.copy_urls_to_clipboard(self.args.id)
                return 0
            self.open_url(self.args.id)
            return 0
        elif self.args.action == 'backup':
            self.db.backup()
            return 0
        elif self.args.action == 'restore':
            self.db.restore()
            return 0
        elif self.args.action == 'cache':
            self.cache()
            return 0
        elif self.args.action == 'restore_cache':
            self.restore_cache(self.args.times)
            return 0
        elif self.args.action == "rm":
            if self.rm(self.args.target, True) == 1:
                print("[red]error: give id; todo rm 1[/red]")
                return 1
            return 0
        elif self.args.action == 'cleanup':
            self.cleanup()
        elif self.args.action == "done":
            return self.done(self.args.id, True)
        elif self.args.action == "undone":
            return self.done(self.args.id, False)
        return 0

    def genre(self):
        genre = self.db.require_genre(self.args.GENRE)
        rows = self.db.fetch_with_genre(genre)
        self.dump(rows)

    def category(self):
        category = self.db.require_category(self.args.CATEGORY)
        if category < 0:
            print('[red]Category is wrong.[/red]')
        rows = self.db.fetch_with_category(category)
        self.dump(rows)

    def priority(self):
        if self.args.PRIORITY1 and not self.args.PRIORITY2:
            rows = self.db.fetch_with_priority(DbPriority.LEVEL_1)
            self.dump(rows)
        elif self.args.PRIORITY2 and not self.args.PRIORITY1:
            rows = self.db.fetch_with_priority(DbPriority.LEVEL_2)
            self.dump(rows)

    def done(self, todo_id: int, done: bool) -> int:
        if todo_id <= 0:
            print("[red]error: give valid id.[/red]")
            return 1
        updated = self.db.update_done(todo_id, done)
        if updated:
            state_label = "done" if done else "undone"
            print(f"[green]Marked #{todo_id} as {state_label}.[/green]")
            return 0
        print(f"[yellow]No row updated for id {todo_id}.[/yellow]")
        return 1

    def cache(self) -> int:
        entries = self.db.get_cache_entries()
        if not entries:
            print("Cache is empty.")
            return 0

        for idx, record in entries:
            title = record.get("title", "no title")
            mark = "[green]✔ restored [/green] ──▶ " if record.get("restored", False) else ""
            header = '* '
            if mark:
                header = f'{mark}'
            print(f"{header}[{idx}]: {title}")
        return 0

    def restore_cache(self, times: int | None) -> int:
        if times is not None and times < 0:
            print("times must be 0 or greater.")
            return 1

        restored_count = self.db.restore_cache(times)
        print(f"Restored {restored_count} item(s) from cache.")
        return 0

    def removeall(self, require_backup: bool):
        self.db.removeall(require_backup)

    def rm(self, targets: list[str], require_cache: bool = False) -> int:
        exit_code = 0
        id_tokens: list[str] = []

        for target in targets:
            if target == "cache":
                removed = self.db.remove_cache()
                if removed:
                    print("Removed .cache.")
                else:
                    print("No .cache file found.")
                    exit_code = 1
            else:
                id_tokens.append(target)
        if id_tokens:
            ids, parse_error = self._parse_rm_ids(id_tokens)
            if parse_error:
                exit_code = 1
            for todo_id in ids:
                self.db.remove(todo_id, require_cache)
        return exit_code

    def rows(self):
        if self.args.limit and self.args.limit> 0:
            rows = self.db.fetch_rows_limit(self.args.limit, self.args.days)
            if rows:
                self.dump(rows)
            else:
                print('[red]None.[/red]')

    def search(self):
        rows = self.db.search_keyword(self.args.keyword, self.args.days)
        if rows:
            self.dump(rows)
        else:
            print('[red]No Results found.[/red]')

    def add(self):
        genre = self._resolve_enum_value("genre", self.args.genre, self.db.require_genre)
        category = self._resolve_enum_value("category", self.args.category, self.db.require_category)

        if self.args.priority1:
            priority = DbPriority.LEVEL_1
        elif self.args.priority2:
            priority = DbPriority.LEVEL_2
        else:
            priority = DbPriority.NONE

        print("content (C-d): ")
        content = sys.stdin.read()
        if not content:
            print('[red]Content is empty. Abort.[/red]')
            return

        self.db.insert_content(content, self.args.title, genre, category, priority)

    def update(self, todo_id: int | None, content: str | None, category_name: str | None = None) -> int:
        if todo_id is None or todo_id <= 0:
            print("[red]error: give valid id; todo update -i 1 -c '...'[/red]")
            return 1

        if content is None and category_name is None:
            print("content (C-d): ")
            content = sys.stdin.read()

        if (not content or not content.strip()) and category_name is None:
            print("[red]Content is empty. Abort.[/red]")
            return 1

        if content:
            updated = self.db.update_content(todo_id, content)
            if updated:
                print(f"[green]Updated #{todo_id}.[/green]")
                return 0
        elif category_name:
            updated = self.db.update_category(todo_id, category_name)
            if updated:
                print(f"[green]Updated #{todo_id}.[/green]")
                return 0

        print(f"[yellow]No row updated for id {todo_id}.[/yellow]")
        return 1

    def open_url(self, todo_id: int):
        row = self.db.fetch_with_id(todo_id)
        if not row or not row[0]:
            print('[bold red]There\'s no urls.[/bold red]')
            return 1
        urls = self.db.extract_urls(row[0])
        if not urls or urls is None:
            print('[bold red]There\'s no URL[/bold red]')
            return 0
        self.db.open_in_firefox(self.db.extract_urls(row[0]))
        return 1

    def copy_urls_to_clipboard(self, todo_id: int):
        row = self.db.fetch_with_id(todo_id)
        if not row or not row[0]:
            print('[bold red]There\'s no urls.[/bold red]')
            return 1
        urls = self.db.extract_urls(row[0])
        if not urls:
            return False
        if shutil.which("xclip") is None:
            print("[bold red]xclip not found in PATH.[/bold red]")
            return False

        payload = "\n".join(urls) + "\n"
        proc = subprocess.run(
            ["xclip", "-selection", "clipboard"],
            input=payload,
            text=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return proc.returncode == 0

    def dump(self, rows):
        if not rows:
            return
        ordered_rows = self._sort_by_priority_asc(rows)
        print()
        for row in ordered_rows:
            print(self._build_panel(row))
            print()
        print(
            "─────────────────────────────────────────────────────────────────────────────────────────────────────────────"
        )

    def dump_with_count(self, rows):
        if not rows:
            print('[red]No rows found.[/red]')
            return
        ordered_rows = self._sort_by_priority_asc(rows)
        print()
        print(self._build_panel_with_count(ordered_rows))
        print()

    def cleanup(self):
        print(
            "[bold red]Remove following?[/bold red]\n"
            "[yellow]* All of Rows in the table[/yellow]\n"
            "[yellow]* Backup Directory[/yellow]\n"
            "[yellow]* Cache File[/yellow]\n"
        )
        res = input("Y/n> ")
        if res == 'Y':
            self.removeall(False)
            backupdir = Path(self.db.homedir+'backups')
            if backupdir.exists():
                import shutil
                shutil.rmtree(backupdir)
            self.db.remove_cache()
            print("[green]Done cleanup.[/green]")
        else:
            print('[green]Aborted to cleanup.[/green]')
