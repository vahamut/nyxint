#!/usr/bin/env python3

import sqlite3
import subprocess
import sys
from sys import exit
from enum import IntEnum, StrEnum
from dataclasses import dataclass
import json
from datetime import datetime
from pathlib import Path

@dataclass(frozen=True)
class ScanResult:
    id: int
    datetime: datetime
    mtu: int
    payload: int
    status: int


class KeyCommand(StrEnum):
    CHECK = "check"
    IFUP = "ifup"
    IFDOWN = "ifdown"
    SET = "SET"


class IdxColumn(IntEnum):
    ID = 0
    TIMESTAMP = 1
    MTU = 2
    PAYLOAD_SIZE = 3
    STATUS = 4
    ALL = 5


class ScanStatus(IntEnum):
    SUCCESS = 0x0A01
    ERROR   = 0x0E01
    LOSS    = 0x0E02
    TIMEOUT = 0x0E03
    UNREACHABLE = 0x0E04
    FRAGMENTS = 0x0E05
    TOO_LONG = 0x0E06
    NO_ROUTE = 0x0E07
    

class DbConnectionError(Exception):
    pass


class UndefinedError(Exception):
    pass


class MtuPulse:
    def __init__(self) -> None:
        self.__sqlite_connection = None
        self.__sqlite_cur = None
        self.__suceeds: set[ScanResult] = set()
        self.__errors: set[ScanResult] = set()
        self.__loss: set[ScanResult] = set()
        self.__timeout: set[ScanResult] = set()
        self.__too_long: set[ScanResult] = set()
        self.__fragment: set[ScanResult] = set()
        self.__unreachable: set[ScanResult] = set()
        self.__no_route: set[ScanResult] = set()

        self.__is_success = False

    @property
    def is_success(self):
        return self.__is_success

    @is_success.setter
    def is_success(self, val: bool):
        self.__is_success = val

    @property
    def mtu_min(self):
        return 1200

    @property
    def mtu_max(self):
        return 1500

    @property
    def mtu_range(self):
        return range(self.mtu_min, self.mtu_max+1)

    @property
    def connection(self):
        return self.__sqlite_connection

    @property
    def cursor(self):
        return self.__sqlite_cur

    @property
    def name_db(self):
        return "mtu.db"

    @property
    def name_table(self):
        return "scan_logs"

    @property
    def path_to_db(self):
        return Path(f"~/.config/nyx/mtupulse/{self.name_db}").expanduser()

    @property
    def flags(self):
        return tuple(ScanStatus)

    @property
    def suceeds(self):
        return self.__suceeds

    @property
    def errors(self):
        return self.__errors

    @property
    def loss(self):
        return self.__loss

    @property
    def timeout(self):
        return self.__timeout

    @property
    def too_longs(self):
        return self.__too_long

    @property
    def fragments(self):
        return self.__fragment

    @property
    def unreachables(self):
        return self.__unreachable

    @property
    def no_routes(self):
        return self.__no_route

    @property
    def buffers_on_memory(self):
        return self.suceeds | self.errors | self.loss | self.timeout | self.too_longs | self.fragments | self.unreachables | self.no_routes

    def get_buffer(self, stat_flag: ScanStatus):
        target = None
        if ScanStatus.SUCCESS == stat_flag:
            target = self.suceeds
        elif ScanStatus.ERROR == stat_flag:
            target = self.errors
        elif ScanStatus.LOSS == stat_flag:
            target = self.loss
        elif ScanStatus.TIMEOUT == stat_flag:
            target = self.timeout
        elif ScanStatus.UNREACHABLE == stat_flag:
            target = self.__unreachable
        elif ScanStatus.FRAGMENTS == stat_flag:
            target = self.fragments
        elif ScanStatus.TOO_LONG == stat_flag:
            target =  self.too_longs
        elif ScanStatus.NO_ROUTE == stat_flag:
            target  = self.no_routes
        return target

    def max_mtu(self, stat_flag: ScanStatus):
        best_mtu = self.fetch_max_mtu(stat_flag)
        return best_mtu if best_mtu is not None else None

    def on_memory(self, stat_flag: ScanStatus):
        buffer = self.get_buffer(stat_flag)
        if not buffer:
            return None
        best_node = max(buffer, key=lambda x: x.mtu)
        return best_node.mtu
 
    @property
    def current_mtu(self) -> int | None:
        command = ['/usr/bin/ip', '-j', 'link', 'show', 'dev', 'wlo1']
        try:
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            if result.stdout and result.stdout.strip():
                data = json.loads(result.stdout)
                return int(data[0]['mtu'])
            return None
            
        except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError, IndexError) as e:
            print(f"🔒 Security/System Note: Failed to fetch current MTU safely: {e}", file=sys.stderr)
            return None

    def what_status(self, status_flag: int):
        if status_flag not in self.flags:
            return 'UNKNOWN'

        try:
            return ScanStatus(status_flag).name
        except ValueError:
            return 'UNKNOWN'

    def to_hex(self, val: int):
        return f"0x{val:04X}"

    def append(self, mtu_actual: int, status: ScanStatus):
        if mtu_actual < 0:
            raise ValueError("The value `Actual MTU` is completely wrong.")
        if status not in self.flags:
            raise ValueError("The value `Flag` is not correctly.")
        payload_size = mtu_actual - 28
        # BUG FIX: Added missing required fields (id, datetime) for dataclass initialization
        result_node = ScanResult(id=0, datetime=datetime.now(), mtu=mtu_actual, payload=payload_size, status=status)

        status_map = {
            ScanStatus.SUCCESS: self.suceeds,
            ScanStatus.ERROR: self.errors,
            ScanStatus.LOSS: self.loss,
            ScanStatus.TIMEOUT: self.timeout,
            ScanStatus.UNREACHABLE: self.unreachables,
            ScanStatus.FRAGMENTS: self.fragments,
            ScanStatus.TOO_LONG: self.too_longs,
            ScanStatus.NO_ROUTE: self.no_routes
        }

        reg_target = status_map.get(status)
        if reg_target is None:
            return

        reg_target.add(result_node)

    def scan(self, top: int = 1400, bottom: int = 1200, interval: int = 10):
        for mtu_actual in range(bottom, top+10, interval):
            mtu_calc = mtu_actual - 28
            try:
                command = self.command(KeyCommand.CHECK, mtu=mtu_actual)
                if not command:
                    raise ValueError("command is empty")
                
                result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=2)
                output = result.stdout

                if "1 received" in output:
                    print("[ + ] SUCCESS", mtu_actual)
                    self.append(mtu_actual, ScanStatus.SUCCESS)

                elif "message too long" in output:
                    print("[ - ] ERROR (Too Long)", mtu_actual)
                    self.append(mtu_actual, ScanStatus.TOO_LONG)

                elif "Frag needed" in output:
                    print("[ - ] ERROR (Fragments)", mtu_actual)
                    self.append(mtu_actual, ScanStatus.FRAGMENTS)

                elif "unreachable" in output:
                    print("[ ! ] UNREACHABLE (Network Lag)", mtu_actual)
                    self.append(mtu_actual, ScanStatus.UNREACHABLE)

                elif "No route" in output:
                    print("[ - ] ERROR (No Route)", mtu_actual)
                    self.append(mtu_actual, ScanStatus.NO_ROUTE)

                elif "100% packet loss" in output:
                    print("[ * ] LOSS", mtu_actual)
                    self.append(mtu_actual, ScanStatus.LOSS)
                
                else:
                    print("[ ? ] UNKNOWN STATE", mtu_actual)
                    print(f"-> Debug output: {output.strip()}")
                    self.append(mtu_actual, ScanStatus.ERROR)

            except subprocess.TimeoutExpired:
                self.append(mtu_actual, ScanStatus.TIMEOUT)
                print(f"[ T ] TIMEOUT\tMTU: {mtu_actual}({mtu_calc})")

    def iface_sync(self, key: KeyCommand, mtu: int = -1):
        if KeyCommand.CHECK == key:
            return False
        
        mtu_to_set = mtu - 28 if mtu > 0 else mtu
        command = self.command(key, mtu_to_set)
        if not command:
            raise ValueError("command is empty")
        try:
            subprocess.run(command, check=True, capture_output=True)
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Command failed: {e.stderr.decode().strip()}")
            return False

    def command(self, key: KeyCommand, mtu: int):
        if mtu in self.mtu_range:
            if KeyCommand.CHECK == key:
                return ['/usr/bin/ping', '-M', 'do', '-s', str(mtu), '-c', '1', '8.8.8.8']
            elif KeyCommand.SET == key:
                return ['ip', 'link', 'set', 'dev', 'wlo1', 'mtu', str(mtu)]
            else:
                return ''
        else:
            if KeyCommand.IFUP == key:
                return ['ifup', 'wlo1']
            elif KeyCommand.IFDOWN == key:
                return ['ifdown', 'wlo1']
            else:
                return ''

    def check_pppoe(self):
        try:
            with open("/proc/net/dev") as f:
                return "ppp" in f.read()
        except FileNotFoundError:
            return False

    def update_config_mtu(self, mtu: int):
        if self.check_pppoe():
            mtu = 1492
        
        # BUG FIX: Inverted the impossible range check logic to a proper bounding constraint
        if not (self.mtu_min <= mtu <= self.mtu_max):
            raise ValueError(f"MTU value {mtu} is out of allowable range ({self.mtu_min}-{self.mtu_max}).")
            
        if not self.iface_sync(KeyCommand.SET, mtu):
            print("Failed to set")
            return
        if not self.iface_sync(KeyCommand.IFDOWN):
            print("Failed to ifdown")
            return
        if not self.iface_sync(KeyCommand.IFUP):
            print("Failed to ifup")
            return

    def make_establish(self):
        import os
        db_dir = os.path.dirname(self.path_to_db)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        conn = sqlite3.connect(self.path_to_db)
        self.__sqlite_connection = conn
        self.__sqlite_cur = conn.cursor()

    def init_sqlite(self):
        self.make_establish()
        if self.cursor:
            self.cursor.execute(f'''
                CREATE TABLE IF NOT EXISTS {self.name_table} (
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

    def close_db(self):
        if self.connection:
            self.connection.close()

    def commit(self):
        if self.connection:
            self.connection.commit()

    def insert_log(self, mtu: int, payload: int, status: int):
        if self.cursor:
            self.cursor.execute(f"insert into {self.name_table} (mtu, payload, status) values(?, ?, ?)",
                (mtu, payload, status))

    def _get_selection(self, column_indexes: list) -> str | None:
        if not column_indexes:
            return None

        if len(column_indexes) == 1 and column_indexes[0] == IdxColumn.ALL:
            return '*'

        mapping = {
            IdxColumn.ID: 'id',
            IdxColumn.TIMESTAMP: 'timestamp',
            IdxColumn.MTU: 'mtu',
            IdxColumn.PAYLOAD_SIZE: 'payload',
            IdxColumn.STATUS: 'status'
        }

        selection_stack = []
        for idx in column_indexes:
            if idx == IdxColumn.ALL:
                raise ValueError("reject all index in multi-selection")

            col_name = mapping.get(idx)
            if col_name is None:
                return None

            selection_stack.append(col_name)

        return ', '.join(selection_stack)

    def save_all_logs(self):
        for data in self.buffers_on_memory:
            self.insert_log(data.mtu, data.payload, data.status)
        self.commit()

    def fetch_with_status(self, column_indexes: list, stat_flag: ScanStatus):
        if not self.connection or not isinstance(column_indexes, list):
            return None
        result = []
        selection = self._get_selection(column_indexes)
        sql = f'select {selection} from {self.name_table} where status = ?'
        cursor = self.connection.execute(sql, (stat_flag,))
        for row in cursor:
            tmp = {
                IdxColumn.ID: 0,
                IdxColumn.TIMESTAMP: None,
                IdxColumn.MTU: 0,
                IdxColumn.PAYLOAD_SIZE: 0,
                IdxColumn.STATUS: 0
            }

            if len(column_indexes) == 1 and column_indexes[0] == IdxColumn.ALL:
                for i in range(min(len(row), 5)):
                    tmp[IdxColumn(i)] = row[i]
            else:
                safe_limit = min(len(column_indexes), len(row))
                for i in range(safe_limit):
                    original_idx = column_indexes[i]
                    tmp[original_idx] = row[i]
            
            # BUG FIX: Append each mapped row dictionary into the result container
            result.append(tmp)
            
        return result

    def select_all_success(self):
        if not self.connection:
            return None
        sql_suceeds = f'select * from {self.name_table} where status = ?'
        cursor = self.connection.execute(sql_suceeds, (ScanStatus.SUCCESS,))
        for row in cursor:
            status_flag = int(row[IdxColumn.STATUS])
            status_name = self.what_status(status_flag)
            print(row[IdxColumn.ID], end=': ')
            print(f'MTU <{row[IdxColumn.MTU]}>', end='')
            print(f'STATUS <{status_name}>')

    def clear_table(self):
        if self.cursor:
            try:
                self.cursor.execute(f"DELETE FROM {self.name_table}")
                self.cursor.execute("DELETE FROM sqlite_sequence WHERE name=?", (self.name_table,))
                self.commit()
                print(f"🧹 Reset {self.name_table} and PK")
            except Exception as e:
                if self.connection:
                    self.connection.rollback()
                print(f"❌ Failed to reset: {e}")

    def fetch_raw_logs(self) -> list[tuple] | None:
        if not self.connection:
            print("❌ No connection to db.")
            return None
            
        sql_all = f'SELECT timestamp, mtu, status FROM {self.name_table} ORDER BY timestamp ASC'
        cursor = self.connection.execute(sql_all)
        return list(cursor)

    def fetch_max_success_mtu(self) -> int | None:
        if not self.connection:
            raise DbConnectionError("There is no connection to SQLite3.")
        sql = f"SELECT MAX(mtu) FROM {self.name_table} WHERE status = ?"
        cursor = self.connection.execute(sql, (ScanStatus.SUCCESS,))
        row = cursor.fetchone()
        
        return row[0] if row and row[0] is not None else None

    def fetch_max_mtu(self, flag: ScanStatus) -> int | None:
        if not self.connection:
            raise DbConnectionError("There is no connection to SQLite3.")
        if flag not in self.flags:
            raise UndefinedError(f"Flag {flag} is undefined.")
        sql = f"SELECT MAX(mtu) FROM {self.name_table} WHERE status = ?"
        cursor = self.connection.execute(sql, (flag,))
        row = cursor.fetchone()
        
        return row[0] if row and row[0] is not None else None
