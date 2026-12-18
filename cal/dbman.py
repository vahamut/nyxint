from configparser import ConfigParser
from datetime import datetime, timedelta
from enum import IntEnum
from pathlib import Path
import sqlite3
import sys
import unicodedata


DEFAULT_CAL_DIR = Path.home() / ".config/nyx/cal"
DEFAULT_CLASSIFICATION_PATH = DEFAULT_CAL_DIR / "classification.conf"

# Keywords act as a Google Calendar title whitelist for automatic DB classification.
# Example: "来客: 友人" matches `event` -> classified as LIFE / EVENT in nyx cal.
CLASSIFICATION_HELP_MESSAGE = f"""\
Missing or invalid classification config: {DEFAULT_CLASSIFICATION_PATH}

Create ~/.config/nyx/cal/classification.conf with [genres], [categories], [genre_map], and [keywords]:
Note: [keywords] acts as a Google Calendar title whitelist (e.g. "来客: ..." -> LIFE/EVENT).

[genres]
work = WORK
life = LIFE
dev = DEV

[categories]
shift = SHIFT
ops = OPS
event = EVENT
admin = ADMIN

[genre_map]
shift = WORK
ops = WORK
event = LIFE
admin = LIFE

[keywords]
shift = 勤務, 出勤, 現場, シフト, 業務, 担当
ops = 作業, 対応, 確認, メンテ, 準備
event = 予定, 来客, 飲み会, 打ち合わせ, 手伝い
admin = 申請, 手続き, 連絡, 締め, 精算
"""

def _fail_classification_config(detail: str | None = None) -> None:
    if detail:
        print(f"Classification config error: {detail}\n", file=sys.stderr)
    print(CLASSIFICATION_HELP_MESSAGE, file=sys.stderr)
    sys.exit(1)


def _parse_section_names(parser: ConfigParser, section: str) -> list[str]:
    if section not in parser:
        _fail_classification_config(f"missing [{section}] section")

    names: list[str] = []
    for raw_key, raw_val in parser[section].items():
        candidate = (raw_val or raw_key).strip().upper()
        if not candidate or candidate == "NONE":
            continue
        if candidate not in names:
            names.append(candidate)
    return names


def load_classification_config(conf_path: Path = DEFAULT_CLASSIFICATION_PATH):
    if not conf_path.exists():
        _fail_classification_config(f"file not found: {conf_path}")

    parser = ConfigParser()
    parser.read(conf_path, encoding="utf-8")

    genre_names = _parse_section_names(parser, "genres")
    category_names = _parse_section_names(parser, "categories")
    if not genre_names or not category_names:
        _fail_classification_config("[genres] or [categories] has no entries")

    genre_enum = IntEnum(
        "DbGenre",
        [("NONE", 0)] + [(name, idx) for idx, name in enumerate(genre_names, start=1)],
    )
    category_enum = IntEnum(
        "DbCategory",
        [("NONE", 0)] + [(name, idx) for idx, name in enumerate(category_names, start=1)],
    )

    if "genre_map" not in parser:
        _fail_classification_config("missing [genre_map] section")

    genre_map: dict[IntEnum, IntEnum] = {}
    for raw_cat, raw_genre in parser["genre_map"].items():
        cat_key = raw_cat.strip().upper()
        genre_key = raw_genre.strip().upper()
        if cat_key not in category_enum.__members__:
            _fail_classification_config(f"unknown category in [genre_map]: {raw_cat}")
        if genre_key not in genre_enum.__members__:
            _fail_classification_config(f"unknown genre in [genre_map]: {raw_genre}")
        genre_map[category_enum[cat_key]] = genre_enum[genre_key]

    if "keywords" not in parser:
        _fail_classification_config("missing [keywords] section")

    keywords_list: list[tuple[IntEnum, tuple[str, ...]]] = []
    for raw_cat, raw_keys in parser["keywords"].items():
        cat_key = raw_cat.strip().upper()
        if cat_key not in category_enum.__members__:
            _fail_classification_config(f"unknown category in [keywords]: {raw_cat}")
        keys = tuple(k.strip() for k in raw_keys.split(",") if k.strip())
        if keys:
            keywords_list.append((category_enum[cat_key], keys))

    return genre_enum, category_enum, genre_map, keywords_list


DbGenre, DbCategory, CATEGORY_TO_GENRE, _CATEGORY_KEYWORDS = load_classification_config()
TableGenre = {name: member.value for name, member in DbGenre.__members__.items()}
TableCategory = {name: member.value for name, member in DbCategory.__members__.items()}


def to_cat(kwd: str, conf_path: Path = DEFAULT_CLASSIFICATION_PATH) -> int:
    if not kwd:
        return -1

    if conf_path == DEFAULT_CLASSIFICATION_PATH:
        keywords_list = _CATEGORY_KEYWORDS
    else:
        _g, _c, _m, keywords_list = load_classification_config(conf_path)

    normalized = unicodedata.normalize("NFKC", kwd).lower()
    for category_val, keys in keywords_list:
        if any(key.lower() in normalized for key in keys):
            return int(category_val)

    return -1


class DbMan:
    def __init__(self):
        Path(self.homedir).mkdir(parents=True, exist_ok=True)
        self.__con = sqlite3.connect(self.dbpath)
        self.__cursor = self.__con.cursor()
        self._columns = "id, start_stamp, end_stamp, title, detail, genre, category, done, from_apts"
        self._insert_columns = "start_stamp, end_stamp, title, detail, genre, category, done, from_apts"
        self._placeholder = "(?, ?, ?, ?, ?, ?, ?, ?)"

        self.__cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {self.dbname} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_stamp TEXT,
                end_stamp TEXT,
                title TEXT,
                detail TEXT,
                genre INTEGER DEFAULT 0,
                category INTEGER,
                done INTEGER DEFAULT 0,
                from_apts INTEGER DEFAULT 0
            )
        """)
        self.__cursor.execute(f"PRAGMA table_info({self.dbname})")
        columns = [col[1] for col in self.__cursor.fetchall()]
        if "genre" not in columns:
            self.__cursor.execute(
                f"ALTER TABLE {self.dbname} ADD COLUMN genre INTEGER DEFAULT 0"
            )
        if "done" not in columns:
            self.__cursor.execute(
                f"ALTER TABLE {self.dbname} ADD COLUMN done INTEGER DEFAULT 0"
            )
        self.__cursor.execute(f"""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_{self.dbname}_unique_event
            ON {self.dbname} (start_stamp, end_stamp, title)
        """)
        self.__con.commit()

    @property
    def homedir(self):
        return str(DEFAULT_CAL_DIR) + "/"

    @property
    def dbname(self):
        return "calendar"

    @property
    def dbpath(self):
        return self.homedir + self.dbname + ".db"

    @property
    def cache_path(self):
        return self.homedir + "restore.cache"

    @property
    def backup_dir(self):
        return self.homedir + "backups"

    @property
    def con(self):
        return self.__con

    @property
    def cur(self):
        return self.__cursor

    def add_year(self, mmdd: str) -> str:
        if not mmdd:
            return ""
        current_year = str(datetime.now().year)
        return f"{current_year}-{mmdd}"

    def get_genre(self, kwd: str, category: int | None = None) -> int:
        cat_val = category if category is not None else self.get_category(kwd)
        try:
            cat_enum = DbCategory(cat_val)
        except ValueError:
            return DbGenre.NONE
        return CATEGORY_TO_GENRE.get(cat_enum, DbGenre.NONE)

    def get_genre_name(self, value: int, default: str | None = None) -> str | None:
        try:
            return DbGenre(value).name
        except ValueError:
            return default

    def require_genre(self, genre_input: str) -> int:
        if not genre_input:
            return DbGenre.NONE
        key = genre_input.strip().upper()
        if key not in DbGenre.__members__:
            print(f"Genre {genre_input} is not registry.")
            sys.exit(1)
        return DbGenre[key].value

    def require_category(self, category_input: str) -> int:
        if not category_input:
            return DbCategory.NONE
        key = category_input.strip().upper()
        if key not in DbCategory.__members__:
            print(f"Category {category_input} is not registry.")
            sys.exit(1)
        return DbCategory[key].value

    def get_category(self, kwd: str) -> int:
        cat = to_cat(kwd)
        if cat != -1:
            return cat
        return DbCategory.NONE

    def get_category_name(self, value: int, default: str | None = None) -> str | None:
        try:
            return DbCategory(value).name
        except ValueError:
            return default

    def sync_apts(self, events: list[dict], days: int = 30) -> tuple[int, int, int]:
        if not (self.cur and self.con):
            return 0, 0, 0

        start_dt = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        end_dt = start_dt + timedelta(days=days)
        start_str = start_dt.strftime("%Y-%m-%d %H:%M:%S")
        end_str = end_dt.replace(hour=23, minute=59, second=59).strftime("%Y-%m-%d %H:%M:%S")

        self.cur.execute(
            f"SELECT id, start_stamp FROM {self.dbname} "
            "WHERE from_apts = 1 AND start_stamp >= ? AND start_stamp <= ?",
            (start_str, end_str),
        )
        existing_by_start: dict[str, int] = {
            row[1]: row[0] for row in self.cur.fetchall() if row[1]
        }

        inserted = 0
        updated = 0
        seen_ids: set[int] = set()

        for ev in events:
            start_stamp = ev.get("start_at")
            if not start_stamp:
                continue
            end_stamp = ev.get("end_at")
            title = ev.get("title") or ""
            detail = ev.get("detail")

            category = ev.get("category")
            if category is None:
                category = self.get_category(title)

            genre = ev.get("genre")
            if genre is None:
                genre = self.get_genre(title, category)

            existing_id = existing_by_start.get(start_stamp)
            if existing_id is not None:
                self.cur.execute(
                    f"UPDATE {self.dbname} "
                    "SET end_stamp = ?, title = ?, detail = ?, genre = ?, category = ?, from_apts = 1 "
                    "WHERE id = ?",
                    (end_stamp, title, detail, genre, category, existing_id),
                )
                updated += 1
                seen_ids.add(existing_id)
            else:
                self.cur.execute(
                    f"INSERT INTO {self.dbname} ({self._insert_columns}) "
                    f"VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (start_stamp, end_stamp, title, detail, genre, category, 0, 1),
                )
                inserted += self.cur.rowcount
                if self.cur.lastrowid is not None:
                    seen_ids.add(self.cur.lastrowid)

        deleted = 0
        for row_id in existing_by_start.values():
            if row_id not in seen_ids:
                self.cur.execute(
                    f"DELETE FROM {self.dbname} WHERE id = ? AND from_apts = 1",
                    (row_id,),
                )
                deleted += self.cur.rowcount

        self.con.commit()
        return inserted, updated, deleted

    def insert(self, events: list[dict]) -> int:
        if not events or not (self.cur and self.con):
            return 0

        inserted = 0
        for ev in events:
            start_stamp = ev.get("start_at")
            end_stamp = ev.get("end_at")
            title = ev.get("title") or ""

            self.cur.execute(
                f"SELECT id FROM {self.dbname} "
                "WHERE start_stamp = ? AND COALESCE(end_stamp, '') = COALESCE(?, '') AND title = ?",
                (start_stamp, end_stamp, title),
            )
            if self.cur.fetchone():
                continue

            category = ev.get("category")
            if category is None:
                category = self.get_category(title)

            genre = ev.get("genre")
            if genre is None:
                genre = self.get_genre(title, category)

            self.cur.execute(
                f"INSERT INTO {self.dbname} ({self._insert_columns}) "
                f"VALUES {self._placeholder}",
                (
                    start_stamp,
                    end_stamp,
                    title,
                    ev.get("detail"),
                    genre,
                    category,
                    0,
                    0,
                ),
            )
            inserted += self.cur.rowcount
        self.con.commit()
        return inserted

    def fetchall(self):
        if not self.cur:
            return []
        self.cur.execute(f"SELECT {self._columns} FROM {self.dbname} ORDER BY start_stamp ASC")
        return self.cur.fetchall()

    def fetch_upcoming(self, days: int = 30):
        start_str = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")
        end_str = (datetime.now().replace(hour=23, minute=59, second=59, microsecond=0) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        if not self.cur:
            return []
        self.cur.execute(
            f"SELECT {self._columns} FROM {self.dbname} "
            "WHERE start_stamp >= ? AND start_stamp <= ? "
            "ORDER BY start_stamp ASC",
            (start_str, end_str),
        )
        return self.cur.fetchall()

    def test(self):
        if self.cur and self.con:
            sql = "PRAGMA index_list(calendar);"
            self.cur.execute(sql)
            rows = self.cur.fetchall()
            for r in rows:
                print(r)


if __name__ == "__main__":
    d = DbMan()
    d.test()
