import sys
import argparse
import textwrap
from datetime import datetime
from pathlib import Path
from rich import print, box
from rich.console import Group
from rich.panel import Panel
from rich.rule import Rule
from .dbman import DbColumn, DbGenre, DbMan, DbPriority, TableCategory, TableGenre, DbCategory, TablePriority

# require feature search by title
# require feature listing by days

class CLI:
    def __init__(self, sub_args: list[str] | None = None) -> None:
        parent = argparse.ArgumentParser(prog="nyx todo", description="todo manager", add_help=False)
        subparsers = parent.add_subparsers(dest="action", help="sub-command help")

        parent.add_argument('-G', '--GENRE', action='store_true', help='Show genres')
        parent.add_argument('-C', '--CATEGORY', action='store_true', help='Show categories')
        parent.add_argument('-g', '--genre', help='Show data by genre.')
        parent.add_argument('-c', '--category', help='Show data by category.')
        parent.add_argument('-P1', '--PRIORITY1', action='store_true', help='Show data by priority level 1')
        parent.add_argument('-P2', '--PRIORITY2', action='store_true', help='Show data by priority level 2')
        parent.add_argument("-d", "--days", type=str, default=None, help="Filter by days from today 00:00 (e.g. '2' or '3-6')",)
        parent.add_argument('-R', '--REMOVE_ALL', action='store_true', help='Remove all rows.')
        parent.add_argument('-D', '--DONE', action='store_true', help='Show completed tasks.')
        parent.add_argument('-U', '--UNDONE', action='store_true', help='Show uncompleted tasks.')

        # Sub: Backup
        parser_backup = subparsers.add_parser("backup", help="backup database")
        parser_backup.add_argument("backup_path", type=str, nargs="?", default="backups", help="backup path")
        # Sub: Restore
        parser_restore = subparsers.add_parser("restore", help="restore database with backup")
        # parser_restore.add_argument("backup_path", type=str, nargs="?", default="backups", help="backup path")
        # Sub: Cache
        parser_cache = subparsers.add_parser("cache", help="list cache history")
        parser_restore_cache = subparsers.add_parser( "restore_cache", help="restore cached items" )
        parser_restore_cache.add_argument("times", type=int, nargs="?", default=None, help="restore from latest 0 up to N (default: latest only)",)
        # Sub: Remove
        parser_rm = subparsers.add_parser("rm", help="remove todo by id or 'cache'")
        parser_rm.add_argument("target", nargs="+", type=str, help="todo id or 'cache'",)
        # Sub: Cleanup
        subparsers.add_parser("cleanup", help="Remove db and cache file.")
        # Sub: Rows
        parser_rows = subparsers.add_parser("rows", help="show latest N rows")
        parser_rows.add_argument("limit", type=int, nargs="?", default=5, help="number of rows to show")
        # Sub: Search
        parser_search_keyword = subparsers.add_parser("search", help="search with keyword")
        parser_search_keyword.add_argument("keyword", type=str, help="keyword to search")
        # Sub: Add
        parser_add = subparsers.add_parser("add", help="add new todo")
        parser_add.add_argument("title", type=str, help="title of todo")
        parser_add.add_argument("-g", "--genre", type=str, default="DEFAULT", help="genre name")
        parser_add.add_argument("-c", "--category", type=str, default="DEFAULT", help="category name")
        parser_add.add_argument('-p1', '--priority1', action='store_true', help='set priority level 1')
        parser_add.add_argument('-p2', '--priority2', action='store_true', help='set priority level 2')
        # Sub: Update
        parser_update = subparsers.add_parser("update", help="update content")
        parser_update.add_argument("id", type=int, help="row id")
        parser_update.add_argument('-C', '--category', type=str, default=None, help="category name")
        parser_update.add_argument("-c", "--content", type=str, default=None, help="content")
        # Sub: Done / Undone
        parser_done = subparsers.add_parser("done", help="mark todo as done")
        parser_done.add_argument("id", type=int, help="row id")
        parser_undone = subparsers.add_parser("undone", help="mark todo as not done")
        parser_undone.add_argument("id", type=int, help="row id")
        # Sub: Amount
        parser_amount = subparsers.add_parser("amount", help='Amount rows with genre and category.')
        parser_amount.add_argument('-g', '--genre', type=str,  help='genre name')
        parser_amount.add_argument('-c', '--category', type=str,  help='category name')
        # Sub: Open URL
        parser_open = subparsers.add_parser("open", help="open URL in todo item with firefox")
        parser_open.add_argument("id", type=int, help="row id")
        parser_open.add_argument("-c", "--clip", action='store_true', help="Copy URLs to clipboard")

        self.__parent = parent
        args, remain = self.parent_parser.parse_known_args(sub_args)
        if remain:
            args = self.parent_parser.parse_args(remain, namespace=args)
        
        if args.PRIORITY1 and args.PRIORITY2:
            print('[red]Cannot use flags priority level one and two.[/red]')
            sys.exit(1)

        if args.DONE and args.UNDONE:
            print('[red]Cannot use flags DONE and UNDONE together.[/red]')
            sys.exit(1)

        if args.GENRE and not args.action:
            for k, _ in TableGenre.items():
                print(k)
            sys.exit(0)
        if args.CATEGORY and not args.action:
            for k, _ in TableCategory.items():
                print(k)
            sys.exit(0)

        if args.genre and args.genre.strip().upper() not in TableGenre:
            print("[red]Genre is wrong.[/red]")
            sys.exit(1)

        if args.category and args.category.strip().upper() not in TableCategory:
            print("[red]Category is wrong.[/red]")
            sys.exit(1)

        self.__args = args

    @property
    def parent_parser(self):
        return self.__parent

    @property
    def args(self):
        return self.__args
