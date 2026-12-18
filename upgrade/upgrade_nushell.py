import subprocess
import sys
import json
import urllib.request
import re

def get_current_version():
    try:
        res = subprocess.run(['nu', '--version'], capture_output=True, text=True, check=True)
        match = re.search(r'(\d+\.\d+\.\d+)', res.stdout)
        return match.group(1) if match else 'not detected'
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None

def execute_upgrade():
    url = 'https://api.github.com/repos/nushell/nushell/releases/latest'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Nyx-Updater'})
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
        latest_version = data['tag_name'].lstrip('v')

        current_version = get_current_version()

        if current_version == latest_version:
            print(f'🐧 Nushell is already latest: {current_version}')
            return

        print(f'\n🐣 New nushell version found: [{latest_version}]')
        
        choice = input('🪿 Upgrade nushell? [y/N]: ').strip().lower()
        if choice not in ['y', 'yes']:
            print('❎ Cancelled.')
            return

        print(f'🔥 Building nushell [{latest_version}]...')
        
        subprocess.run([
            'cargo', 'install', 
            'nu', 
            '--locked'
        ], check=True)

        print(f'✔️ Successfully upgraded nushell to [{latest_version}].')

    except Exception as e:
        print(f'❌ Failed to upgrade nushell: {e}', file=sys.stderr)
