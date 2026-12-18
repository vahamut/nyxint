from datetime import datetime, timedelta
from pathlib import Path
import os
import re
import sys
import textwrap
import subprocess
from rich import print
from rich.console import Group
from rich.panel import Panel
from rich.rule import Rule
from .dbman import TableCategory, DbCategory, DbGenre, DbMan


APTS_PATH = Path.home() / ".local/share/calcurse/apts"
NOTES_DIR = Path.home() / ".local/share/calcurse/notes"
CALDAV_BIN = Path("/usr/bin/calcurse-caldav")
CALDAV_VENV = Path.home() / ".local/share/calcurse/caldav/.venv"


def run_caldav_sync(
    caldav_bin: Path = CALDAV_BIN,
    venv_dir: Path = CALDAV_VENV,
    timeout: int | None = 120,
) -> subprocess.CompletedProcess[str]:
    cmd_path = caldav_bin if caldav_bin.exists() else Path("calcurse-caldav")
    env = os.environ.copy()

    if venv_dir.exists():
        venv_bin = venv_dir / "bin"
        if venv_bin.exists():
            env["PATH"] = f"{venv_bin}:{env.get('PATH', '')}"
            env["VIRTUAL_ENV"] = str(venv_dir)

        site_packages = list(venv_dir.glob("lib/python*/site-packages"))
        if site_packages:
            existing_pp = env.get("PYTHONPATH", "")
            sp_paths = ":".join(str(p) for p in site_packages)
            env["PYTHONPATH"] = f"{sp_paths}:{existing_pp}" if existing_pp else sp_paths

    proc = subprocess.run(
        [str(cmd_path)],
        text=True,
        capture_output=True,
        env=env,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        err_msg = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"calcurse-caldav failed (code={proc.returncode}): {err_msg}")
    return proc


def _format_days_left(start_stamp: str) -> str:
    if not start_stamp:
        return "Date Unknown"
    try:
        ev_date = datetime.fromisoformat(start_stamp[:10]).date()
    except ValueError:
        return start_stamp

    diff_days = (ev_date - datetime.now().date()).days
    if diff_days == 0:
        return "TODAY"
    if diff_days == 1:
        return "[red][bold]TOMORROW[/bold][/red]"
    if diff_days > 1:
        return f"[yellow][bold]{diff_days}[/bold][/yellow] days left"
    return f"Before {abs(diff_days)}"


def _format_month_day(start_stamp: str) -> str:
    if not start_stamp:
        return ""
    try:
        ev_date = datetime.fromisoformat(start_stamp[:10]).date()
    except ValueError:
        return start_stamp

    if ev_date.year == datetime.now().year:
        return ev_date.strftime("%m/%d")
    return ev_date.strftime("%Y/%m/%d")


def _calc_days_diff(start_stamp: str) -> tuple[int | None, str]:
    if not start_stamp:
        return None, "UNKNOWN"
    try:
        ev_date = datetime.fromisoformat(start_stamp[:10]).date()
    except ValueError:
        return None, start_stamp

    diff = (ev_date - datetime.now().date()).days
    if diff == 0:
        return diff, "TODAY"
    if diff == 1:
        return diff, "TOMORROW"
    if diff > 1:
        return diff, f"{diff} days left"
    return diff, f"Before {abs(diff)}"


def _format_registered_datetime(start_stamp: str | None, end_stamp: str | None) -> str:
    start_str = (start_stamp or "").strip()
    end_str = (end_stamp or "").strip()
    if start_str and end_str:
        return f"{start_str} -> {end_str}"
    if start_str:
        return start_str
    if end_str:
        return f"-> {end_str}"
    return "No datetime."


def _build_cal_panel(row, db) -> Panel:
    cal_id, start_stamp, end_stamp, title, detail, genre, category, done, _from_apts = row
    genre_name = (db.get_genre_name(genre) or "NONE").lower()
    cat_name = (db.get_category_name(category) or "NONE").lower()
    diff_days, days_label = _calc_days_diff(start_stamp)
    md_label = _format_month_day(start_stamp)

    genre_color = "bright_green" if genre == DbGenre.JOB else "bright_black"

    if category == DbCategory.RENAISSANS:
        cat_color = "bright_cyan"
    elif category == DbCategory.KITCHEN:
        cat_color = "magenta"
    else:
        cat_color = "bright_black"

    if diff_days is None:
        days_styled = f"[bold bright_white on grey15] {days_label} [/bold bright_white on grey15]"
    elif diff_days <= 1:
        days_styled = f"[bold bright_red on grey15] {days_label} [/bold bright_red on grey15]"
    elif diff_days <= 7:
        days_styled = f"[bold bright_yellow on grey15] {days_label} [/bold bright_yellow on grey15]"
    else:
        days_styled = f"[bold bright_white on grey15] {days_label} [/bold bright_white on grey15]"

    header = (
        f" {days_styled} "
        f"[[{genre_color}]{genre_name}[/{genre_color}] [white]▶[/white] [{cat_color}]{cat_name}[/{cat_color}]]"
    )

    if detail and detail.strip():
        body_text = detail.strip()
    else:
        dt_text = _format_registered_datetime(start_stamp, end_stamp)
        body_text = f"[dim]{dt_text}[/dim]"

    indented_detail = textwrap.indent(body_text, "    ")

    date_suffix = f" [cyan]▶[/cyan] [yellow]{md_label}[/yellow]" if md_label else ""

    if done:
        title_line = f"[dim][green]✔[/green] [strike]{title}[/strike]{date_suffix}[/dim]"
        border_color = "bright_black"
    elif category == DbCategory.RENAISSANS:
        title_line = f"[bold][bright_cyan]●[/bright_cyan] {title}{date_suffix}[/bold]"
        border_color = "cyan"
    elif category == DbCategory.KITCHEN:
        title_line = f"[bold][magenta]●[/magenta] {title}{date_suffix}[/bold]"
        border_color = "magenta"
    else:
        title_line = f"[bold][white]●[/white] {title}{date_suffix}[/bold]"
        border_color = "bright_blue"

    panel_body = Group(
        title_line,
        Rule(style="#6E6E6E"),
        indented_detail,
    )

    return Panel(
        panel_body,
        title=header,
        title_align="left",
        subtitle=f"[dim][bold][white] #{cal_id} [/white][/bold][/dim]",
        subtitle_align="right",
        border_style=border_color,
    )


def dump_events(rows, db) -> None:
    if not rows:
        print("[red]No Events.[/red]")
        return

    print()
    for row in rows:
        print(_build_cal_panel(row, db))
        print()
    print(
        "─────────────────────────────────────────────────────────────────────────────────────────────────────────────"
    )


def parse_dt_token(token: str, fallback_date: str | None = None) -> tuple[str | None, bool]:
    cleaned = re.sub(r"\[[^\]]*\]|\{[^}]*\}", "", token).rstrip(" -").strip()
    if not cleaned:
        return None, False

    if fallback_date and re.fullmatch(r"\d{1,2}:\d{2}", cleaned):
        cleaned = f"{fallback_date} {cleaned}"

    for fmt, has_time in (
        ("%m/%d/%Y @ %H:%M", True),
        ("%m/%d/%Y %H:%M", True),
        ("%Y-%m-%d %H:%M", True),
        ("%m/%d/%Y", False),
    ):
        try:
            dt = datetime.strptime(cleaned, fmt)
            if has_time:
                return dt.strftime("%Y-%m-%d %H:%M:%S"), True
            return dt.strftime("%Y-%m-%d"), False
        except ValueError:
            continue
    return None, False


def read_note(note_id: str | None) -> str | None:
    if not note_id:
        return None
    note_path = NOTES_DIR / note_id
    if not note_path.exists():
        return None
    text = note_path.read_text(encoding="utf-8").strip()
    return text or None


def split_line(line: str) -> tuple[str, str | None, str]:
    if ">" in line:
        sched_part, rest = line.split(">", 1)
        if "!" in rest:
            id_part, title_part = rest.split("!", 1)
            note_id = id_part.strip() or None
            title = title_part.strip()
        else:
            note_id = None
            title = rest.strip()
        return sched_part.strip(), note_id, title
    if "|" in line:
        sched_part, title = line.split("|", 1)
        return sched_part.strip(), None, title.strip()
    return line.strip(), None, ""


def get_upcoming(days: int = 30, apts_path: Path = APTS_PATH) -> list[dict[str, str | int | None]]:
    start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=days)
    items: list[dict[str, str | int | None]] = []

    if not apts_path.exists():
        return items

    for raw_line in apts_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        sched_part, note_id, title = split_line(line)
        cleaned_sched = sched_part.rstrip(" -").strip()
        if "->" in cleaned_sched:
            start_raw, end_raw = [p.strip().rstrip(" -").strip() for p in cleaned_sched.split("->", 1)]
            end_raw = end_raw or None
        else:
            start_raw, end_raw = cleaned_sched, None

        start_sql, has_time = parse_dt_token(start_raw)
        if not start_sql:
            continue

        start_dt = datetime.fromisoformat(start_sql)
        fallback_date = start_dt.strftime("%Y-%m-%d")
        end_sql, _ = parse_dt_token(end_raw, fallback_date=fallback_date) if end_raw else (None, False)

        dt_day = datetime.fromisoformat(start_sql[:10])
        if start <= dt_day <= end:
            items.append(
                {
                    "start_at": start_sql,
                    "end_at": end_sql,
                    "has_time": 1 if has_time else 0,
                    "title": title,
                    "detail": read_note(note_id),
                }
            )

    items.sort(key=lambda x: str(x["start_at"]))
    return items


def _parse_hhmm4(hhmm: str) -> tuple[int, int]:
    cleaned = hhmm.strip()
    if not (len(cleaned) == 4 and cleaned.isdigit()):
        raise ValueError(f"Time must be specified as a 4-digit number: {hhmm}")
    hour = int(cleaned[:2])
    minute = int(cleaned[2:])
    if minute < 0 or minute > 59:
        raise ValueError(f"Minutes must be between 00 and 59: {hhmm}")
    return hour, minute


def _resolve_date_parts(date_part: str, default_year: int, default_month: int) -> tuple[int, int, int]:
    parts = [p.strip() for p in date_part.split("-") if p.strip()]
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return int(parts[0]), int(parts[1]), int(parts[2])
    if len(parts) == 2 and all(p.isdigit() for p in parts):
        return default_year, int(parts[0]), int(parts[1])
    if len(parts) == 1 and parts[0].isdigit():
        return default_year, default_month, int(parts[0])
    raise ValueError(f"Invalid date format: {date_part}")


def parse_start_at(spec: str, now: datetime | None = None) -> tuple[datetime, bool]:
    base = now or datetime.now()
    if "--" in spec:
        date_part, time_part = spec.split("--", 1)
        year, month, day = _resolve_date_parts(date_part, base.year, base.month)
        hour, minute = _parse_hhmm4(time_part)
        dt = datetime(year, month, day, 0, 0, 0) + timedelta(hours=hour, minutes=minute)
        return dt, True

    year, month, day = _resolve_date_parts(spec, base.year, base.month)
    return datetime(year, month, day, 0, 0, 0), False


def parse_to_end(spec: str | None, start_dt: datetime, has_start_time: bool) -> tuple[datetime | None, bool]:
    if not spec:
        return None, False

    if "--" in spec:
        date_part, time_part = spec.split("--", 1)
        hour, minute = _parse_hhmm4(time_part)
        if not date_part.strip():
            year, month, day = start_dt.year, start_dt.month, start_dt.day
        else:
            year, month, day = _resolve_date_parts(date_part, start_dt.year, start_dt.month)
        dt = datetime(year, month, day, 0, 0, 0) + timedelta(hours=hour, minutes=minute)
        return dt, True

    year, month, day = _resolve_date_parts(spec, start_dt.year, start_dt.month)
    if has_start_time:
        return datetime(year, month, day, start_dt.hour, start_dt.minute, 0), True
    return datetime(year, month, day, 0, 0, 0), False


def format_apts_line(
    title: str,
    start_dt: datetime,
    has_start_time: bool,
    end_dt: datetime | None = None,
    has_end_time: bool = False,
) -> str:
    clean_title = title.strip()
    if not has_start_time and not has_end_time:
        return f"{start_dt.strftime('%m/%d/%Y')} [1] > {clean_title}"

    start_fmt = start_dt.strftime("%m/%d/%Y @ %H:%M")
    if end_dt is not None:
        end_fmt = end_dt.strftime("%m/%d/%Y @ %H:%M")
        return f"{start_fmt} -> {end_fmt}> !{clean_title}"
    return f"{start_fmt}> !{clean_title}"


def prompt_multiline_detail() -> str:
    print("detail (Ctrl-D to finish, empty for 'No details.'): ")
    raw = sys.stdin.read()
    stripped = raw.strip()
    return stripped if stripped else "No details."


def add_event_to_apts(
    title: str,
    start_at: str,
    to_end: str | None = None,
    detail: str | None = None,
    apts_path: Path = APTS_PATH,
) -> tuple[str, str]:
    start_dt, has_start_time = parse_start_at(start_at)
    end_dt, has_end_time = parse_to_end(to_end, start_dt, has_start_time)
    line = format_apts_line(title, start_dt, has_start_time, end_dt, has_end_time)
    resolved_detail = detail if detail is not None else prompt_multiline_detail()

    apts_path.parent.mkdir(parents=True, exist_ok=True)
    prefix = ""
    if apts_path.exists() and apts_path.stat().st_size > 0:
        existing = apts_path.read_text(encoding="utf-8")
        if not existing.endswith("\n"):
            prefix = "\n"

    with open(apts_path, "a", encoding="utf-8") as f:
        f.write(f"{prefix}{line}\n")

    return line, resolved_detail


def main() -> None:
    events = get_upcoming(30)
    if not events:
        print("No upcoming events found in the next 30 days.")
        return

    for ev in events:
        print(f"{ev['start_at']} -> {ev['end_at']} | {ev['title']} | detail={ev['detail']}")


if __name__ == "__main__":
    main()
