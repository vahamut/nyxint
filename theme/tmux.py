import os
from pathlib import Path
from theme import defines

def build(season, theme):
    '''
    '''
    THEME_ROOT = Path.home() / '.config/themes'
    CURRENT_DIR = THEME_ROOT / 'current-theme'
    BASE_DIR = THEME_ROOT / 'base'
    
    dir_target_theme = defines.PATH_DIR_THEME_SOURCE / season / theme
    path_base = BASE_DIR / 'configure' / 'tmux' / 'tmux.conf'
    path_style_tpl = BASE_DIR / 'styles/tmux/statusbar/default.style'
    path_statusbar_theme = dir_target_theme / 'statusbar.theme'
    path_darkmode = dir_target_theme / 'darkmode.theme'
    
    path_output = CURRENT_DIR / 'tmux.conf'

    theme_map = {}
    if path_statusbar_theme.exists():
        with open(path_statusbar_theme, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    theme_map[key.strip()] = value.strip()

    processed_style = ''
    if path_style_tpl.exists():
        with open(path_style_tpl, 'r', encoding='utf-8') as f:
            content = f.read()
            for key, value in theme_map.items():
                placeholder = '{{' + key + '}}'
                content = content.replace(placeholder, value)
            processed_style = content

    merged_content = []
    
    if path_base.exists():
        with open(path_base, 'r', encoding='utf-8') as f:
            merged_content.append('# --- Layer 1: Base Config ---')
            merged_content.append(f.read())
            merged_content.append('')

    if path_darkmode.exists():
        with open(path_darkmode, 'r', encoding='utf-8') as f:
            merged_content.append('# --- Layer 2: Seasonal Darkmode ---')
            merged_content.append(f.read())
            merged_content.append('')

    if processed_style:
        merged_content.append('# --- Layer 3: Built Statusbar Style ---')
        merged_content.append(processed_style)

    CURRENT_DIR.mkdir(parents=True, exist_ok=True)
    with open(path_output, 'w', encoding='utf-8') as f:
        f.write('\n'.join(merged_content))

    print(f'Tmux: Deployed {season}/{theme} to {path_output}')

if __name__ == '__main__':
    build('spring', 'blossom')
