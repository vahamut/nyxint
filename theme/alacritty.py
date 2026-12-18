import os
from theme import defines

def build(season, theme):
    '''
    '''
    path_base = defines.PATH_DIR_BASE_ALACRITTY / 'alacritty.toml'
    
    dir_target_theme = defines.PATH_DIR_THEME_SOURCE / season / theme
    path_theme = dir_target_theme / 'alacritty.theme'
    path_padding = dir_target_theme / 'padding.style'
    
    path_output = defines.PATH_DIR_CURRENT / 'alacritty.toml'
    merged_content = []
    
#    main_config_path = defines.PATH_DIR_HOME / '.config/alacritty/alacritty.toml'
#    merged_content.append(f'[general]\nimport = ['{main_config_path}']\n')
    merged_content.append('[general]\nlive_config_reload = true')

    sources = [
        ('Base Config', path_base),
        ('Theme Colors', path_theme),
        ('Padding Style', path_padding)
    ]

    for label, p in sources:
        if p.exists():
            with open(p, 'r', encoding='utf-8') as f:
                merged_content.append(f'# --- {label}: {p.name} ---')
                merged_content.append(f.read())
                merged_content.append('')

    os.makedirs(defines.PATH_DIR_CURRENT, exist_ok=True)
    with open(path_output, 'w', encoding='utf-8') as f:
        f.write('\n'.join(merged_content))

    print(f'Alacritty theme deployed: {season}/{theme}')

if __name__ == '__main__':
    build('spring', 'blossom')
