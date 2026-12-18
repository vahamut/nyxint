import sys
import subprocess
from pathlib import Path

def _run_cmd(cmd: list[str], ignore_error: bool = True) -> str:
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, check=not ignore_error)
        return res.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        if ignore_error:
            return ''
        raise

def _write_sysfs(pattern: str, value: str) -> None:
    root_path = Path('/')
    for p in root_path.glob(pattern.lstrip('/')):
        if p.exists():
            try:
                p.write_text(f'{value}\n', encoding='utf-8')
            except PermissionError:
                subprocess.run(['tee', str(p)], input=f'{value}\n', text=True, capture_output=True)

def configure_power_mode(mode: str, display_out: str = 'HDMI-0') -> None:
    _run_cmd(['nvidia-smi', '-pm', '1'])

    if mode == 'forge':
        print('╭──────────────── ⚡ [FORGE] High Performance Mode ────────────────╮')
        print('Turn off service nyx zen mode...')
        # _run_cmd(['systemctl', 'stop', 'zen-monitor'])
        
        # Display: 60Hz & Brightness 50
        _run_cmd(['xrandr', '--output', display_out, '--mode', '3840x2160', '--rate', '60.00'])
        _run_cmd(['ddcutil', 'setvcp', '10', '50'])

        # CPU: Turbo ON / Governor: Performance / EPP: Performance
        _write_sysfs('/sys/devices/system/cpu/intel_pstate/no_turbo', '0')
        _write_sysfs('/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor', 'performance')
        _write_sysfs('/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference', 'performance')

        # GPU: 120W Limit / Clock Lock
        _run_cmd(['nvidia-smi', '-pl', '120'])
        _run_cmd(['nvidia-smi', '-lgc', '1000'])
        _run_cmd(['nvidia-settings', '-a', '[gpu:0]/GPUPowerMizerMode=1'])
        draw_status_monitor(mode)

    elif mode == 'zen':
        print('\nRunning...')
        
        # Display: 30Hz & Brightness 0
        _run_cmd(['xrandr', '--output', display_out, '--mode', '1920x1080', '--rate', '29.97', '--dpi', '96'])
        _run_cmd(['ddcutil', 'setvcp', '10', '0'])

        # CPU: Turbo OFF / Governor: Powersave / Min Freq / EPP: Power
        _write_sysfs('/sys/devices/system/cpu/intel_pstate/no_turbo', '1')
        _write_sysfs('/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor', 'powersave')
        _write_sysfs('/sys/devices/system/cpu/cpu*/cpufreq/scaling_min_freq', '800000')
        _write_sysfs('/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference', 'power')

        # GPU: 100W Limit / Auto Management
        _run_cmd(['nvidia-smi', '-pl', '100'])
        _run_cmd(['nvidia-smi', '-rgc'])
        _run_cmd(['nvidia-settings', '-a', '[gpu:0]/GPUPowerMizerMode=0'])

        # I/O Scheduler
        _write_sysfs('/sys/block/nvme*/queue/scheduler', 'none')
        import dunst
        d = dunst.Dunst()
        d.notify(summary="[nyx] power", body="Zen mode Started.")
        draw_status_monitor(mode)


def draw_status_monitor(mode: str, display_out: str = 'HDMI-0') -> None:
    import time
    time.sleep(0.5)

    RED = '\033[1;38;5;204m'
    BLUE = '\033[1;34m'
    L_BLUE = '\033[94m'
    GREEN = '\033[1;38;5;46m'
    L_GREEN = '\033[92m'
    YELLOW = '\033[1;38;5;190m'
    GRAY = '\033[1;38;5;246m'
    RESET = '\033[0m'

    xrandr_out = _run_cmd(['xrandr'])
    cur_rate = '60.0'
    found_disp = False
    for line in xrandr_out.splitlines():
        if f'{display_out} connected' in line:
            found_disp = True
            continue
        if found_disp and '*' in line:
            parts = line.strip().split()
            for p in parts:
                if '*' in p:
                    cur_rate = p.replace('*', '').replace('+', '')
            break

    pstate = _run_cmd(['nvidia-smi', '--query-gpu=pstate', '--format=csv,noheader'])
    gpu_raw = _run_cmd(['nvidia-smi', '--query-gpu=clocks.gr,clocks.mem,power.draw', '--format=csv,noheader,nounits'])
    
    gpu_info = [x.strip() for x in gpu_raw.split(',')] if gpu_raw else ['0', '0', '0']
    while len(gpu_info) < 3:
        gpu_info.append('0')

    epp_path = Path('/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference')
    epp_val = epp_path.read_text().strip() if epp_path.exists() else 'power'

    COL = 60
    def draw_border():
        print(f'{GRAY}\033[{COL}G│')

    mode_status = f'{RED} ACTIVE' if mode == 'zen' else f'{YELLOW} FORGE'

    print(f'{GRAY}╭──────────────────────────────────────────────────────────╮')
    print(f'{GRAY}│ {L_GREEN}󱇱 System Efficiency Monitor \033[38G 🍃 [{mode.upper()}] {mode_status}{RESET}', end='')
    draw_border()
    print(f'{GRAY}├──────────────────────────────────────────────────────────┤')
    print(f'{GRAY}│ {L_GREEN}󱄄 DISP : {L_BLUE}{cur_rate}Hz \033[22G {L_GREEN} CPU : ${YELLOW}{epp_val} \033[41G {L_GREEN}󰈐 PLIM : {YELLOW}100W', end='')
    draw_border()
    print(f'{GRAY}├──────────────────────────┬───────────────────────────────┤')
    print(f'{GRAY}│ {L_GREEN}󰢮 GPU Clocks {GRAY}\033[28G│ {L_GREEN}󱐋 Power Metrics', end='')
    draw_border()
    print(f'{GRAY}│   {YELLOW}󰓅 Core : {gpu_info[0]} MHz {GRAY}\033[28G│   {YELLOW}󰚑 Mode     : {GREEN} {pstate}{RESET}', end='')
    draw_border()
    print(f'{GRAY}│   {YELLOW}󰓅 Mem  : {gpu_info[1]} MHz {GRAY}\033[28G│   {YELLOW}󱪚 Current : {GREEN} {gpu_info[2]} W{RESET}', end='')
    draw_border()
    print(f'{GRAY}╰──────────────────────────┴───────────────────────────────╯{RESET}')
