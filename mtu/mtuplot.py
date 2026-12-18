"""
sudo apt install gnuplot
"""

import subprocess
import os
from datetime import datetime, timedelta

class CallbackNotSetError(Exception):
    pass

class PulsePlot:
    def __init__(self) -> None:
        self.__what_status = None

    @property
    def what_status(self):
        return self.__what_status

    @what_status.setter
    def what_status(self, func_what_status):
        self.__what_status = func_what_status

    def _format_logs(self, raw_logs: list[tuple], start_date: datetime):
        plots = {
            'SUCCESS': [],
            'ERROR':   [],
            'LOSS':    [],
            'TIMEOUT': []
        }

        if not self.what_status:
            raise CallbackNotSetError("❌ 'what_status' is required but found None.") 
        
        for row in raw_logs:
            t_str = row[0]
            full_date_str = t_str if t_str.startswith("20") else f"{datetime.now().year}-{t_str}"
            
            try:
                t_obj = datetime.strptime(full_date_str, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                continue
                
            if t_obj < start_date:
                continue
                
            mtu = int(row[1])
            status_name = self.what_status(int(row[2]))
            
            if status_name in plots:
                plots[status_name].append((t_obj.strftime("%Y-%m-%d %H:%M:%S"), mtu))
                
        return plots

    def generate_timeline(self, raw_logs: list[tuple]) -> None:
        now = datetime.now()
        start_date = now - timedelta(days=7)
        
        g1_min = start_date.strftime("%Y-%m-%d %H:%M:%S")
        g1_max = now.strftime("%Y-%m-%d %H:%M:%S")

        data = self._format_logs(raw_logs, start_date)
        
        try:
            columns, lines = os.get_terminal_size()
            width = max(60, columns - 10)
            height = max(12, (lines // 2) - 4)
        except OSError:
            width, height = 80, 15

        g1_commands = [
            f"set terminal dumb size {width} {height} ansirgb",
            "set xdata time",
            'set timefmt "%Y-%m-%d %H:%M:%S"',
            'set format x "%m-%d"', 
            f'set xrange ["{g1_min}":"{g1_max}"]',
            'set title "【Graph 1】MTU Status Over Past 7 Days (Timeline)"',
            'set ylabel "MTU Size"',
            'set grid',
            "set key left top"
        ]
        
        g2_commands = [
            f"set terminal dumb size {width} {height} ansirgb",
            "set xdata time",
            'set timefmt "%H:%M:%S"',
            'set format x "%H:%M"',
            'set title "【Graph 2】MTU Trend by Time of Day (Hourly Analysis)"',
            'set ylabel "MTU Size"',
            'set grid',
            "set key left top"
        ]

        styles = {
            'SUCCESS': "with linespoints pt 'O' lc rgb '#2ecc71'",
            'ERROR':   "with linespoints pt 'E' lc rgb '#95a5a6'",
            'LOSS':    "with linespoints pt 'L' lc rgb '#f1c40f'",
            'TIMEOUT': "with linespoints pt 'T' lc rgb '#e74c3c'"
        }

        g1_plots, g2_plots = [], []
        for status in ['SUCCESS', 'ERROR', 'LOSS', 'TIMEOUT']:
            if data[status]:
                # BUG FIX: Changed using 1:3 to 1:2 since input payload consists of only 2 columns
                g1_plots.append(f"'-' using 1:2 title '{status}' {styles[status]}")
                g2_plots.append(f"'-' using 1:2 title '{status}' {styles[status]}")

        if not g1_plots:
            print("ℹ️ Not found data.")
            return

        g1_commands.append("plot " + ", ".join(g1_plots))
        g2_commands.append("plot " + ", ".join(g2_plots))

        g1_payload, g2_payload = [], []
        for status in ['SUCCESS', 'ERROR', 'LOSS', 'TIMEOUT']:
            if data[status]:
                for t_str, mtu in data[status]:
                    g1_payload.append(f"{t_str} {mtu}")
                    time_only = t_str.split(" ")[1]
                    g2_payload.append(f"{time_only} {mtu}")
                g1_payload.append("e")
                g2_payload.append("e")

        full_g1_script = "\n".join(g1_commands) + "\n" + "\n".join(g1_payload) + "\n"
        full_g2_script = "\n".join(g2_commands) + "\n" + "\n".join(g2_payload) + "\n"

        print("\n" + "="*width)
        self._run_gnuplot(full_g1_script)
        
        print("\n" + "="*width)
        self._run_gnuplot(full_g2_script)
        print("="*width + "\n")

    def _run_gnuplot(self, script: str) -> None:
        process = subprocess.Popen(
            ['gnuplot'],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        stdout, stderr = process.communicate(input=script)
        if stdout:
            print(stdout)
        if stderr and "Warning" not in stderr:
            print(f"⚠️ gnuplot error: {stderr}")

    def status_mapper(self, status_int: int) -> str:
        mapping = {
            0x0A01: 'SUCCESS',
            0x0E01: 'ERROR',
            0x0E02: 'LOSS',
            0x0E03: 'TIMEOUT'
        }
        return mapping.get(status_int, 'UNKNOWN')
