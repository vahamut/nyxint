import sys
import sqlite3
import json
from enum import  IntEnum, auto
from datetime import datetime, timedelta
from pathlib import Path
import re
import subprocess


class DbColumn(IntEnum):
    NONE = 0
    ID = auto()
    TIMESTAMP = auto()
    GENRE = auto()
    CATEGORY = auto()
    TITLE = auto()
    CONTENT = auto()
    PRIORITY = auto()
    DONE = auto()
    ALL = auto()

class DbGenre(IntEnum):
    NONE = 0
    DEFAULT = auto()
    DEVELOP = auto()
    REVERSING = auto()
    SHOPPING = auto()


class DbCategory(IntEnum):
    NONE = 0
    DEFAULT = auto()
    SHAPEQUAKE = auto()
    NYX = auto()
    IT = auto()
    KITCHEN = auto()
    FOOD = auto()
    SPIDER = auto()
    BOTANICAL = auto()


class DbPriority(IntEnum):
    NONE = 0
    LEVEL_1 = auto()
    LEVEL_2 = auto()
    MAX_COUNT = auto()

TableGenre = {
    'DEFAULT': DbGenre.DEFAULT,
    'DEV': DbGenre.DEVELOP,
    'REVERSING': DbGenre.REVERSING,
    'SHOPPING': DbGenre.SHOPPING,
}

TableCategory = {
    'DEFAULT': DbCategory.DEFAULT,
    'SHAPEQUAKE': DbCategory.SHAPEQUAKE,
    'NYX': DbCategory.NYX,
    'IT': DbCategory.IT,
    'KITCHEN': DbCategory.KITCHEN,
    'FOOD': DbCategory.FOOD,
    'SPIDER': DbCategory.SPIDER,
    'BOTANICAL': DbCategory.BOTANICAL,
}

TablePriority = {
    'p0': DbPriority.NONE,
    'p1': DbPriority.LEVEL_1,
    'p2': DbPriority.LEVEL_2
}


class DbMan:
    def __init__(self):
        Path(self.homedir).mkdir(parents=True, exist_ok=True)
        self.__con = sqlite3.connect(self.dbpath)
        self.__cursor = self.__con.cursor()
        self._columns = "id, timestamp, title, genre, category, content, priority, done"
        self._insert_columns = "timestamp, title, genre, category, content, priority, done"
        # .cache to rollback removed row.

        self.__cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {self.dbname} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            genre INTEGER,
            category INTEGER,
            title TEXT,
            content TEXT,
            priority INTEGER,
            done INTEGER DEFAULT 0)
        """)
        self.__cursor.execute(f"PRAGMA table_info({self.dbname})")
        columns = [col[1] for col in self.__cursor.fetchall()]
        if "done" not in columns:
            self.__cursor.execute(
                f"ALTER TABLE {self.dbname} ADD COLUMN done INTEGER DEFAULT 0"
            )
        self.__con.commit()

    @property
    def homedir(self):
        return str(Path('~').expanduser())+'/.config/nyx/todo/'

    @property
    def dbname(self):
        return 'todo'

    @property
    def dbpath(self):
        return self.homedir + self.dbname + '.db'

    @property
    def cache_path(self):
        return self.homedir + 'restore.cache'

    @property
    def backup_dir(self):
        return self.homedir + 'backups'

    @property
    def con(self):
        if self.__con:
            return self.__con

    @property
    def cur(self):
        if self.__cursor:
            return self.__cursor
        else:
            # retry to get connection and cursor
            pass

    def _get_days_range(self, days_spec: str) -> tuple[str, str]:
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        if "-" in days_spec:
            start_s, end_s = days_spec.split("-", 1)
            d1, d2 = int(start_s), int(end_s)
            low_d, high_d = min(d1, d2), max(d1, d2)
            start_dt = (today_start - timedelta(days=high_d)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            end_dt = (today_start - timedelta(days=low_d)).replace(
                hour=23, minute=59, second=59, microsecond=0
            )
        else:
            days_ago = int(days_spec)
            start_dt = (today_start - timedelta(days=days_ago)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            end_dt = now

        return (
            start_dt.strftime("%Y-%m-%d %H:%M:%S"),
            end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        )

    def _exists_row(self, row_id: int) -> bool:
        if not self.cur or row_id <= 0:
            return False
        self.cur.execute(
            f"SELECT 1 FROM {self.dbname} WHERE id = ? LIMIT 1",
            (row_id,),
        )
        return self.cur.fetchone() is not None

    def _save_cache(self, row) -> None:
        if not row:
            return
        todo_id, timestamp, title, genre, category, content, priority, done = row
        record = {
            "id": todo_id,
            "timestamp": timestamp,
            "title": title,
            "genre": genre,
            "category": category,
            "content": content,
            "priority": priority,
            "done": done,
        }
        with open(self.cache_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _append_cache(self, row) -> None:
        if not row:
            return
        todo_id, timestamp, title, genre, category, content, priority, done = row
        record = {
            "id": todo_id,
            "timestamp": timestamp,
            "title": title,
            "genre": genre,
            "category": category,
            "content": content,
            "priority": priority,
            "done": done,
            "restored": False,
        }
        with open(self.cache_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def _load_cache_records(self) -> list[dict]:
        cache_file = Path(self.cache_path)
        if not cache_file.is_file():
            return []
        records: list[dict] = []
        with open(cache_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        return records

    def _save_cache_records(self, records: list[dict]) -> None:
        with open(self.cache_path, "w", encoding="utf-8") as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def get_cache_entries(self) -> list[tuple[int, dict]]:
        records = self._load_cache_records()
        return list(enumerate(reversed(records)))

    def restore_cache(self, times: int | None = None) -> int:
        records = self._load_cache_records()
        if not records:
            return 0

        unrestored_indices = [
            idx for idx, rec in enumerate(records) if not rec.get("restored", False)
        ]
        if not unrestored_indices:
            return 0

        newest_first = list(reversed(unrestored_indices))

        if times is None:
            target_indices = newest_first[:1]
        else:
            if times < 0:
                return 0
            target_indices = newest_first[: times + 1]

        restored_count = 0
        for rec_idx in target_indices:
            rec = records[rec_idx]
            self.insert_content(
                content=rec["content"],
                title=rec.get("title", "no title"),
                genre=rec.get("genre", DbGenre.DEFAULT),
                category=rec.get("category", DbCategory.DEFAULT),
                priority=rec.get("priority", DbPriority.NONE),
                done=rec.get("done", 0)
            )
            rec["restored"] = True
            restored_count += 1

        self._save_cache_records(records)
        return restored_count

    def remove_cache(self) -> bool:
        cache_file = Path(self.cache_path)
        if not cache_file.is_file():
            return False
        cache_file.unlink()
        return True

    def backup(self, backup_dir: str = "~/.config/nyx/todo/backups") -> Path | None:
        if not self.con:
            return None

        out_dir = Path(backup_dir).expanduser()
        out_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = out_dir / f"{self.dbname}_{stamp}.db"
  
        dest_con = sqlite3.connect(dest_path)
        try:
            self.con.backup(dest_con)
        finally:
            dest_con.close()
        return dest_path

    def restore(self, backup_file: str | None = None, backup_dir: str = "~/.config/nyx/todo/backups") -> Path | None:
        if not self.con:
            return None

        if backup_file:
            source_path = Path(backup_file)
        else:
            out_dir = Path(backup_dir).expanduser()
            candidates = sorted(out_dir.glob(f"{self.dbname}_*.db"))
            if not candidates:
                return None
            source_path = candidates[-1]

        if not source_path.is_file():
            return None

        src_con = sqlite3.connect(source_path)
        try:
            src_con.backup(self.con)
            self.con.commit()
        finally:
            src_con.close()
        return source_path

    def require_genre(self, genre_input: str) -> int:
        if not genre_input:
            return DbGenre.DEFAULT
        elif genre_input.strip().upper() not in TableGenre:
            print(f'Genre {genre_input} is not registry.\nGenre are below:')
            print(DbGenre)
            sys.exit(1)
        return TableGenre[genre_input.strip().upper()]

    def close(self):
        if self.con:
            self.con.close()

    def require_category(self, category_input: str) -> int:
        if not category_input:
            return DbCategory.DEFAULT
        elif category_input.strip().upper() not in TableCategory:
            print(f'Category {category_input} is not registry.\nCategories are below:')
            print(DbCategory)
            sys.exit(1)
        return TableCategory[category_input.strip().upper()]

    # insert
    def insert_content(
        self,
        content: str,
        title: str = "no title",
        genre: int = DbGenre.DEFAULT,
        category: int = DbCategory.DEFAULT,
        priority: int = DbPriority.NONE,
        done: int = 0,
    ):
        now = datetime.now()
        timestamp = now.strftime("%Y-%m-%d %H:%M:%S")

        if not content or content is None:
            return None
        if self.cur:
            self.cur.execute(
                f"INSERT INTO {self.dbname} ({self._insert_columns}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (timestamp, title, genre, category, content, priority, done),
            )
            if self.con:
                self.con.commit()

    def update_done(self, id: int, done: bool = True) -> bool:
        if self.cur and self.con and id > 0:
            self.cur.execute(
                f"UPDATE {self.dbname} SET done = ? WHERE id = ?",
                (1 if done else 0, id),
            )
            self.con.commit()
            return self.cur.rowcount > 0
        return False

    def update_content(self, id: int, content: str):
        if self.cur and self.con and id > 0 and content:
            self.cur.execute(f'update {self.dbname} set content=? where id = ?', (content, id,))
            self.con.commit()
            return self.cur.rowcount > 0
        return False

    def update_category(self, id: int, category_name: str):
        if self.cur and self.con and id > 0 and category_name:
            category = self.require_category(category_name)
            self.cur.execute(f'update {self.dbname} set category=? where id = ?', (category, id,))
            self.con.commit()
            return self.cur.rowcount > 0
        return False

    def update_priority(self, id: int, priority: int):
        if priority < DbPriority.NONE or priority >= DbPriority.MAX_COUNT:
            return False
        if self.cur and self.con:
            self.cur.execute(f'update {self.dbname} set priority = ? where id = ?', (priority, id,))
            self.con.commit()
            return True

    def remove(self, id: int, require_backup: bool=False):
        if self.cur and self.con and id > 0:
            if require_backup:
                row = self.fetchone(id)
                if row:
                    self._append_cache(row)
            self.cur.execute(f"DELETE FROM {self.dbname} WHERE id = ?", (id,))
            # self.cur.execute(
            #     f"UPDATE {self.dbname} SET id = id - 1 WHERE id > ?", (id,)
            # )
            # self.cur.execute(
            #     f"UPDATE sqlite_sequence SET seq = (SELECT COALESCE(MAX(id), 0) FROM {self.dbname}) WHERE name = ?",
            #     (self.dbname,),
            # )
            self.con.commit()

    def removeall(self, require_backup: bool = False):
        if self.cur and self.con:
            if require_backup:
                self.backup()
            self.cur.execute(f'DELETE FROM {self.dbname}')
            self.cur.execute('DELETE FROM sqlite_sequence WHERE name = ?', (self.dbname,))
            self.con.commit()

    # fetch
    def fetch_rows_limit(
        self, limit: int, days_spec: str | None = None, reverse_order: bool = True
    ):
      if not self.cur or limit < 0:
        return []

      if days_spec is None:
        self.cur.execute(
            f"SELECT {self._columns} "
            f"FROM {self.dbname} ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        rows = self.cur.fetchall()
        return list(reversed(rows)) if reverse_order else rows

      start_str, end_str = self._get_days_range(days_spec)
      self.cur.execute(
          f"SELECT {self._columns} "
          f"FROM {self.dbname} "
          f"WHERE timestamp BETWEEN ? AND ? "
          f"ORDER BY id DESC LIMIT ?",
          (start_str, end_str, limit),
      )
      rows = self.cur.fetchall()
      return list(reversed(rows)) if reverse_order else rows

    def fetchone(self, id: int):
        if self.cur:
            self.cur.execute(
                f"SELECT {self._columns}"
                f" FROM {self.dbname} WHERE id = ?",
                (id,),
            )
            return self.cur.fetchone()
        return None

    def fetchall(self):
        if self.cur:
            self.cur.execute(f"select {self._columns} from {self.dbname}")
            fetched = self.cur.fetchall()
            return fetched

    def fetch_with_id(self, id: int):
        if self.cur:
            self.cur.execute(
                f"SELECT content"
                f" FROM {self.dbname} WHERE id = ?",
                (id,),
            )
            return self.cur.fetchone()
        return None


    def fetch_with_genre(self, genre: int):
        if self.cur:
            self.cur.execute(f'select {self._columns} from {self.dbname} where genre = ?', (genre,))
            result = self.cur.fetchall()
            return result

    def fetch_with_category(self, category: int):
        if self.cur:
            self.cur.execute(f'select {self._columns} from {self.dbname} where category = ?', (category,))
            result = self.cur.fetchall()
            return result

    def fetch_with_priority(self, priority: int, id: int = -1):
        rows = []
        if self.cur and self.con:
            if id > 0:
                self.cur.execute(f'select {self._columns} from {self.dbname} where id = ? and priority = ?', (id, priority,))
                return self.cur.fetchall()

            self.cur.execute(f'select {self._columns} from {self.dbname} where priority = ?', (priority,))
            rows = self.cur.fetchall()
        return rows

    def search_keyword(self, keyword: str, days_spec: str | None = None):
        if not self.cur or not keyword:
            return []

        pattern = f"%{keyword}%"
        if days_spec:
            start_str, end_str = self._get_days_range(days_spec)
            self.cur.execute(
                f"SELECT {self._columns} "
                f"FROM {self.dbname} "
                f"WHERE (title LIKE ? OR content LIKE ?) "
                f"AND timestamp BETWEEN ? AND ? "
                f"ORDER BY id DESC",
                (pattern, pattern, start_str, end_str),
            )
        else:
            self.cur.execute(
                f"SELECT {self._columns} "
                f"FROM {self.dbname} "
                f"WHERE title LIKE ? OR content LIKE ? "
                f"ORDER BY id DESC",
                (pattern, pattern),
            )
        return self.cur.fetchall()

    def search_todos(
        self,
        keyword: str | None = None,
        genre: int | None = None,
        category: int | None = None,
        priority: int | None = None,
        done: int | None = 0,
        days_spec: str | None = None,
        limit: int | None = None,
        reverse_order: bool = True,
    ):
        if not self.cur:
            return []

        conditions = []
        params = []

        if keyword:
            pattern = f"%{keyword}%"
            conditions.append("(title LIKE ? OR content LIKE ?)")
            params.extend([pattern, pattern])

        if genre is not None:
            conditions.append("genre = ?")
            params.append(genre)

        if category is not None:
            conditions.append("category = ?")
            params.append(category)

        if priority is not None and priority != DbPriority.NONE:
            conditions.append("priority = ?")
            params.append(priority)

        if done is not None:
            conditions.append("done = ?")
            params.append(done)

        if days_spec:
            start_str, end_str = self._get_days_range(days_spec)
            conditions.append("timestamp BETWEEN ? AND ?")
            params.extend([start_str, end_str])

        sql = (
            f"SELECT id, timestamp, title, genre, category, content, priority, done "
            f"FROM {self.dbname}"
        )
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)

        sql += " ORDER BY id DESC"
        if limit is not None and limit > 0:
            sql += " LIMIT ?"
            params.append(limit)

        self.cur.execute(sql, params)
        rows = self.cur.fetchall()
        return list(reversed(rows)) if reverse_order else rows

    def get_count(self, genre: str | None = None, category: str | None = None):
        clauses: list[str] = []
        params: list[int] = []

        if genre:
            clauses.append("genre = ?")
            genre_id = self.require_genre(genre)
            params.append(genre_id)
        if category:
            clauses.append("category = ?")
            category_id = self.require_category(category)
            params.append(category_id)

        where = f" where {' and '.join(clauses)}" if clauses else ""
        sql = f"select count(*) from {self.dbname}{where}"

        if self.con:
            row = self.con.execute(sql, params).fetchone()
            return int(row[0]) if row else 0
        else:
            return 0

    def get_count_with_content(self, genre: str | None = None, category: str | None = None):
        clauses: list[str] = []
        params: list[int] = []

        if genre:
            clauses.append("genre = ?")
            genre_id = self.require_genre(genre)
            params.append(genre_id)
        if category:
            clauses.append("category = ?")
            category_id = self.require_category(category)
            params.append(category_id)

        where = f" where {' and '.join(clauses)}" if clauses else ""
        sql = f"select {self._columns}, count(*) over() from {self.dbname}{where}"

        if self.con:
            rows = self.con.execute(sql, params).fetchall()
            return rows
        return []

    def extract_urls(self, text: str) -> list[str]:
        return re.findall(r"https?://[^\s<>\"']+", text)


    def open_in_firefox(self, urls: list[str]) -> None:
        for url in urls:
            subprocess.Popen(
                ["firefox", url],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
        )


