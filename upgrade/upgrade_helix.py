import os
import sys
import subprocess
import json
import urllib.request
import re


def get_current_version():
    try:
        res = subprocess.run(['hx', '--version'], capture_output=True, text=True, check=True)
        match = re.search(r'helix (\d+\.\d+(?:\.\d+)?)', res.stdout)
        return match.group(1) if match else 'not detected'
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None

def execute_upgrade():
    url = 'https://api.github.com/repos/helix-editor/helix/releases/latest'
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Helix-Updater'})
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
        latest_version = data['tag_name'].lstrip('v') # 'v25.05' -> '25.05'
    
        # Get local version
        try:
            current_version = get_current_version()
        except FileNotFoundError:
            current_version = 'Not Installed'
    
        if current_version == latest_version:
            print(f'🐧 Now latest version: {current_version}')
            return

        print(f'\n🐣 New version released: [{latest_version}]')
        sys.stdout.flush()

        try:
            choice = input('🪿 Do you upgrade? [y/N]: ').strip().lower()
        except (KeyboardInterrupt, EOFError):
            print('\n❎ Cancelled to upgrade.')
            return

        if choice not in ['y', 'yes']:
            print('❎ Cancelled to upgrade.')
            return

        print(f'🔥 Start building [{latest_version}]...')

        print(' 🚀 Cargo building started...')
        env = os.environ.copy()
        env['HELIX_DISABLE_AUTO_GRAMMAR_BUILD'] = '1'
        env['CARGO_NET_GIT_FETCH_WITH_CLI'] = 'true'
        env['GIT_CONFIG_COUNT'] = '1'
        env['GIT_CONFIG_KEY_0'] = 'url.git@github.com:.insteadof'
        env['GIT_CONFIG_VALUE_0'] = ''
    
        subprocess.run([
            'cargo', 'install', 
            '--git', 'https://github.com/helix-editor/helix', 
            'helix-term', 
            '--locked'
        ], env=env, check=True)
    
        print(f'✔️ Done upgarade helix to [{latest_version}].')
        print('🚀 Last step update grammaer...')
        
        try:
            result = subprocess.run(['hx', '--grammar', 'fetch'], env=env, capture_output=True, text=True)
            if result.returncode != 0:
                print('⚠️ Failed fetch a grammar.')
                print('   It possibly broken git file.')
                print(f'   Stderr: {result.stderr}')
            else:
                print('✔️ Success syncing grammar.')
        except Exception as e:
            print(f'❌ Fatal in fetching grammar: {e}')
    except subprocess.CalledProcessError as e:
        print(f'❌ Error: command running {e}', file=sys.stderr)
    except Exception as e:
        print(f'❌ Unknown error in upgrade: {e}', file=sys.stderr)


if __name__ == '__main__':
    execute_upgrade()
