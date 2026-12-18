from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import signal
import sys
import time

from .cal import get_upcoming
from .dbman import DbMan
from .mail import send_mail


PID_PATH = Path.home() / ".config/nyx/cal/daemon.pid"
STATE_PATH = Path.home() / ".config/nyx/cal/notified.json"
LOG_PATH = Path.home() / ".config/nyx/cal/daemon.log"
# LOG_PATH = Path("/tmp/nyx-cal-daemon.log")
NOTIFY_TO = "vahamut@inbox.lv"


def _load_notified() -> set[str]:
    if not STATE_PATH.exists():
        return set()
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return set(data) if isinstance(data, list) else set()
    except (json.JSONDecodeError, OSError):
        return set()


def _save_notified(keys: set[str]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(
        json.dumps(sorted(keys), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def run_apts_sync_job(db: DbMan, days: int = 30) -> tuple[int, int, int]:
    events = get_upcoming(days)
    return db.sync_apts(events, days=days)


def _daemon_loop(
    poll_seconds: int = 60,
    notify_hour: int | None = 8,
    target_days_list: tuple[int, ...] = (0, 1, 2, 3),
) -> None:
    PID_PATH.parent.mkdir(parents=True, exist_ok=True)
    PID_PATH.write_text(str(os.getpid()), encoding="utf-8")

    running = True

    def _handle_stop(_signum, _frame):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)

    db = DbMan()
    notified = _load_notified()

    try:
        while running:
            try:
                inserted, updated, deleted = run_apts_sync_job(db)
                if inserted or updated or deleted:
                    print(
                        f"[apts sync] +{inserted} ~{updated} -{deleted}",
                        flush=True,
                    )
            except Exception as e:
                print(f"[apts sync error] {e}", file=sys.stderr, flush=True)

            now = datetime.now()
            if notify_hour is None or now.hour >= notify_hour:
                try:
                    run_reminder_job(db, notified, target_days_list=target_days_list)
                except Exception as e:
                    print(f"[daemon error] {e}", file=sys.stderr, flush=True)

            for _ in range(poll_seconds):
                if not running:
                    break
                time.sleep(1)
    finally:
        if PID_PATH.exists():
            try:
                if int(PID_PATH.read_text(encoding="utf-8").strip()) == os.getpid():
                    PID_PATH.unlink(missing_ok=True)
            except (ValueError, OSError):
                PID_PATH.unlink(missing_ok=True)
        db.con.close()


def run_daemon(
    poll_seconds: int = 60,
    notify_hour: int | None = 8,
    target_days_list: tuple[int, ...] = (0, 1, 2, 3),
    foreground: bool = False,
) -> None:
    if PID_PATH.exists():
        try:
            old_pid = int(PID_PATH.read_text(encoding="utf-8").strip())
            if _is_pid_running(old_pid):
                print(f"Daemon is already running (PID={old_pid}).")
                return
        except ValueError:
            pass
        PID_PATH.unlink(missing_ok=True)

    if foreground:
        _daemon_loop(
            poll_seconds=poll_seconds,
            notify_hour=notify_hour,
            target_days_list=target_days_list,
        )
        return

    pid = os.fork()
    if pid > 0:
        return

    os.setsid()

    pid2 = os.fork()
    if pid2 > 0:
        os._exit(0)

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    devnull = os.open(os.devnull, os.O_RDWR)
    log_fd = os.open(str(LOG_PATH), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)

    os.dup2(devnull, 0)
    os.dup2(log_fd, 1)
    os.dup2(log_fd, 2)

    if devnull > 2:
        os.close(devnull)
    if log_fd > 2:
        os.close(log_fd)

    try:
        _daemon_loop(
            poll_seconds=poll_seconds,
            notify_hour=notify_hour,
            target_days_list=target_days_list,
        )
    finally:
        os._exit(0)


def kill_daemon(timeout_sec: float = 3.0) -> None:
    if not PID_PATH.exists():
        print("The daemon is not running yet.")
        return

    try:
        pid = int(PID_PATH.read_text(encoding="utf-8").strip())
    except ValueError as e:
        print(f"Invalid PID file: {e}")
        PID_PATH.unlink(missing_ok=True)
        return

    if not _is_pid_running(pid):
        print(f"Process (PID={pid}) is not running. Cleaning up stale PID file.")
        PID_PATH.unlink(missing_ok=True)
        return

    try:
        os.kill(pid, signal.SIGTERM)
        print(f"Sent SIGTERM to (PID={pid}).")
    except (ProcessLookupError, PermissionError) as e:
        print(f"Encountered error when sending SIGTERM: {e}")
        return

    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if not _is_pid_running(pid):
            PID_PATH.unlink(missing_ok=True)
            print(f"Stopped daemon (PID={pid}).")
            return
        time.sleep(0.1)

    try:
        os.kill(pid, signal.SIGKILL)
        PID_PATH.unlink(missing_ok=True)
        print(f"Sent SIGKILL to (PID={pid}).")
    except (ProcessLookupError, PermissionError) as e:
        print(f"Encountered error when sending SIGKILL: {e}")

def _days_left_label(days_left: int) -> str:
    if days_left == 0:
        return "TODAY"
    if days_left == 1:
        return "!!! TOMORROW !!!"
    if days_left == 2:
        return "2 days left"
    if days_left == 3:
        return "3 days left"
    if days_left > 0:
        return f"{days_left} days left"
    return f"{abs(days_left)} days ago"


def _format_event_block(db: DbMan, label: str, row) -> str:
    _cal_id, start_stamp, end_stamp, title, detail, genre, category, _done, _from_apts = row
    genre_name = db.get_genre_name(genre) or "NONE"
    cat_name = db.get_category_name(category) or "NONE"
    return (
        f"[{label}]\n"
        f"* {title}\n"
        f"  * Start: {start_stamp}\n"
        f"  * Finish: {end_stamp or '-'}\n"
        f"  * Genre/Category: {genre_name.lower()} / {cat_name.lower()}\n"
        f"  * Detail: {detail or 'No detail.'}\n"
    )


def collect_pending_reminders(
    db: DbMan,
    notified: set[str],
    *,
    base_date: date | None = None,
    target_days_list: tuple[int, ...] = (0, 1, 2, 3),
) -> tuple[list[tuple[str, int, str, tuple]], list[str]]:
    today = base_date or datetime.now().date()
    entries: list[tuple[str, int, str, tuple]] = []
    keys: list[str] = []

    for days_left in target_days_list:
        target_date = (today + timedelta(days=days_left)).isoformat()
        db.cur.execute(
            f"SELECT {db._columns} FROM {db.dbname} "
            "WHERE substr(start_stamp, 1, 10) = ? AND done = 0 "
            "ORDER BY start_stamp ASC",
            (target_date,),
        )
        rows = db.cur.fetchall()
        label = _days_left_label(days_left)

        for row in rows:
            cal_id = row[0]
            key = f"{cal_id}:{days_left}:{target_date}"
            if key in notified:
                continue
            entries.append((label, days_left, target_date, row))
            keys.append(key)

    return entries, keys


def build_digest_mail(
    db: DbMan,
    entries: list[tuple[str, int, str, tuple]],
    *,
    base_date: date | None = None,
) -> tuple[str, str]:
    """Build a combined subject and body for multiple scheduled events."""
    today_str = (base_date or datetime.now().date()).isoformat()
    subject = f"Reminder: Ent={len(entries)} @ {today_str}"
    blocks = [_format_event_block(db, label, row) for label, _days, _tdate, row in entries]
    body = (
        f"Reminder from nyxint {today_str}\n"
        f"Listing: {len(entries)}\n\n"
        + "\n---\n\n".join(blocks)
    )
    return subject, body


def run_reminder_job(
    db: DbMan,
    notified: set[str],
    target_days_list: tuple[int, ...] = (0, 1, 2, 3),
    to_addr: str = NOTIFY_TO,
) -> bool:
    entries, keys = collect_pending_reminders(db, notified, target_days_list=target_days_list)
    if not entries:
        return False

    subject, body = build_digest_mail(db, entries)
    send_mail(to_addr, subject, body)
    notified.update(keys)
    _save_notified(notified)
    return True


# --- Test helper functions ---

def preview_reminder_digest(
    base_date: date | None = None,
    target_days_list: tuple[int, ...] = (0, 1, 2, 3),
    ignore_notified: bool = True,
) -> tuple[str, str] | None:
    """Return the generated subject and body without sending email or updating notified.json."""
    db = DbMan()
    try:
        notified = set() if ignore_notified else _load_notified()
        entries, _keys = collect_pending_reminders(
            db,
            notified,
            base_date=base_date,
            target_days_list=target_days_list,
        )
        if not entries:
            return None
        return build_digest_mail(db, entries, base_date=base_date)
    finally:
        db.con.close()


def send_test_reminder(
    *,
    base_date: date | None = None,
    target_days_list: tuple[int, ...] = (0, 1, 2, 3),
    to_addr: str = NOTIFY_TO,
    record_sent: bool = False,
) -> bool:
    """Send a test digest email for the given base date (defaults to today).

    If record_sent is False, notified.json is left untouched for repeated testing.
    """
    db = DbMan()
    try:
        notified = _load_notified()
        entries, keys = collect_pending_reminders(
            db,
            notified,
            base_date=base_date,
            target_days_list=target_days_list,
        )
        if not entries:
            print("No matching events found for test reminder.")
            return False

        subject, body = build_digest_mail(db, entries, base_date=base_date)
        send_mail(to_addr, subject, body)

        if record_sent:
            notified.update(keys)
            _save_notified(notified)
        return True
    finally:
        db.con.close()

if __name__ == "__main__":
    send_test_reminder()
