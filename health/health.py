from pathlib import Path
import subprocess

def drop_caches():
    try:
        print("[1/3] Syncing filesystems...")
        subprocess.run(["sync"], check=True)

        print("[2/3] Dropping page, dentries, and inodes caches...")
        subprocess.run(
            ["sh", "-c", "echo 3 > /proc/sys/vm/drop_caches"], 
            check=True
        )

        print("[3/3] Triggering memory compaction...")
        subprocess.run(
            ["sudo", "sh", "-c", "echo 1 > /proc/sys/vm/compact_memory"], 
            check=True
        )
    except subprocess.CalledProcessError as e:
        print(f"Error executing memory management command: {e}")

def analyze_buddyinfo():
    lines = Path('/proc/buddyinfo').read_text().splitlines()
    for line in lines:
        if 'Normal' in line:
            blocks = line.split()[4:]
            large_blocks = int(blocks[-1])
            print(f'  [RAM Profile] Contiguous 4MB Blocks Available: {large_blocks}')

def scan_zombie_processes():
    print('[*] Scanning for zombie processes...')
    zombies = []

    for pid_dir in Path('/proc').glob('*'):
        if not pid_dir.is_dir() or not pid_dir.name.isdigit():
            continue

        status_file = pid_dir / 'status'
        if status_file.exists():
            try:
                content = status_file.read_text(encoding='utf-8')
                name = ''
                is_zombie = False
                
                for line in content.splitlines():
                    if line.startswith('Name:'):
                        name = line.split('\t')[-1]
                    if line.startswith('State:') and 'Z (zombie)' in line:
                        is_zombie = True
                        break
                
                if is_zombie:
                    zombies.append((pid_dir.name, name))
            except PermissionError:
                continue

    if zombies:
        print(f'⚠️  [WARNING] Found {len(zombies)} Zombie Processes:')
        for pid, name in zombies:
            print(f'   - PID: {pid:5} | Name: {name}')
    else:
        print('  🟢 No zombie processes detected. System is clean.')
