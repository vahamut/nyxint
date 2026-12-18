#!/usr/bin/env python3

import sqlite3
from sys import exit
from enum import IntEnum
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from mtu.status import ScanStatus

@dataclass(frozen=True)
class DbTable:
    id: int
    datetime: datetime
    mtu: int
    payload: int
    status: int


class ColumnIdx(IntEnum):
    ID = 0
    TIMESTAMP = 1
    MTU = 2
    PAYLOAD_SIZE = 3
    STATUS = 4
    ALL = 5


class DbConnectionError(Exception):
    pass


class UndefinedError(Exception):
    pass


class Db:
    def __init__(self) -> None:
        self._dbname = "mtu"
        self._dbpath = Path(f"~/.config/nyx/mtupulse/{self._dbname}.db").expanduser()
        self._dbpath.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self._dbpath)
        self._con = con
        self._cur = con.cursor()
        if self._cur:
            self._cur.execute(f'''
                CREATE TABLE IF NOT EXISTS {self._dbname} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT (datetime('now', 'localtime')),
                    mtu INTEGER,
                    payload INTEGER,
                    status INTEGER
                )
            ''')
        else:
            print("No connection to db")
            exit(1)

    @property
    def con(self):
        return self._con

    @property
    def cur(self):
        return self._cur

    def _get_selection(self, column_indexes: list[ColumnIdx]) -> str | None:
        if not column_indexes:
            return None

        if len(column_indexes) == 1 and column_indexes[0] == ColumnIdx.ALL:
            return "*"

        mapping = {
            ColumnIdx.ID: "id",
            ColumnIdx.TIMESTAMP: "timestamp",
            ColumnIdx.MTU: "mtu",
            ColumnIdx.PAYLOAD_SIZE: "payload",
            ColumnIdx.STATUS: "status",
        }

        selection_stack = []
        for idx in column_indexes:
            if idx == ColumnIdx.ALL:
                raise ValueError("reject all index in multi-selection")

            col_name = mapping.get(idx)
            if col_name is None:
                return None

            selection_stack.append(col_name)

        return ", ".join(selection_stack)

    def close_db(self):
        if self.con:
            self.con.close()

    def insert_log(self, mtu_raw: int, mtu_payload: int, status: int):
        if self._cur:
            self._cur.execute(f"insert into {self._dbname} (mtu, payload, status) values(?, ?, ?)",
                (mtu_raw, mtu_payload, status))
            self._con.commit()

    def save_all_logs(self, results: dict[ScanStatus, set[DbTable]]) -> None:
        if not self._cur:
            raise DbConnectionError("There is no connection to SQLite3.")

        rows = [
            (item.mtu, item.payload, int(item.status))
            for items in results.values()
            for item in items
        ]
        if not rows:
            return

        self._cur.executemany(
            f"INSERT INTO {self._dbname} (mtu, payload, status) VALUES (?, ?, ?)",
            rows,
        )
        self._con.commit()

    def fetch_with_status(self, column_indexes: list[ColumnIdx], stat_flag: int) -> list[dict[ColumnIdx, object]] | None:
        if not self._con or not isinstance(column_indexes, list):
            return None

        selection = self._get_selection(column_indexes)
        if not selection:
            return None

        sql = f"SELECT {selection} FROM {self._dbname} WHERE status = ?"
        cursor = self._con.execute(sql, (stat_flag,))
        results = []

        for row in cursor:
            mapped: dict[ColumnIdx, object] = {
                ColumnIdx.ID: 0,
                ColumnIdx.TIMESTAMP: None,
                ColumnIdx.MTU: 0,
                ColumnIdx.PAYLOAD_SIZE: 0,
                ColumnIdx.STATUS: 0,
            }
            if len(column_indexes) == 1 and column_indexes[0] == ColumnIdx.ALL:
                for i in range(min(len(row), 5)):
                    mapped[ColumnIdx(i)] = row[i]
            else:
                for i in range(min(len(column_indexes), len(row))):
                    mapped[column_indexes[i]] = row[i]
            results.append(mapped)

        return results

    def fetch_success_rows(self, success_status: int) -> list[tuple]:
        if not self._con:
            raise DbConnectionError("There is no connection to SQLite3.")
        sql = f"SELECT id, timestamp, mtu, payload, status FROM {self._dbname} WHERE status = ? ORDER BY id ASC"
        cursor = self._con.execute(sql, (success_status,))
        return list(cursor)

    def clear_table(self) -> None:
        if not self._cur or not self._con:
            raise DbConnectionError("There is no connection to SQLite3.")
        try:
            self._cur.execute(f"DELETE FROM {self._dbname}")
            self._cur.execute("DELETE FROM sqlite_sequence WHERE name = ?", (self._dbname,))
            self._con.commit()
        except Exception:
            self._con.rollback()
            raise

    def fetch_raw_logs(self) -> list[tuple]:
        if not self._con:
            raise DbConnectionError("There is no connection to SQLite3.")
        sql = f"SELECT timestamp, mtu, status FROM {self._dbname} ORDER BY timestamp ASC"
        cursor = self._con.execute(sql)
        return list(cursor)

    def fetch_max_mtu(self, flag: int) -> int | None:
        if not self._con:
            raise DbConnectionError("There is no connection to SQLite3.")
        sql = f"SELECT MAX(mtu) FROM {self._dbname} WHERE status = ?"
        cursor = self._con.execute(sql, (flag,))
        row = cursor.fetchone()
        return row[0] if row and row[0] is not None else None
