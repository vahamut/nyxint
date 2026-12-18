import os
import shutil
from pathlib import Path
from theme import defines

def build(season, theme):
    path_base_config = defines.PATH_DIR_BASE_HELIX / 'config.toml'
    path_source_theme = defines.PATH_DIR_THEME_SOURCE / season / theme / 'helix.theme'

    path_output_config = defines.PATH_DIR_CURRENT / 'config.toml'
    dir_output_themes = defines.PATH_DIR_CURRENT / 'themes'
    path_output_theme_file = dir_output_themes / 'helix.toml'

    if path_base_config.exists():
        with open(path_base_config, 'r', encoding='utf-8') as f:
            base_content = f.read()
        
        theme_path_no_ext = str(dir_output_themes / 'helix')
        theme_line = f'theme = "{theme_path_no_ext}"\n'
        
        defines.PATH_DIR_CURRENT.mkdir(parents=True, exist_ok=True)
        with open(path_output_config, 'w', encoding='utf-8') as f:
            f.write(theme_line + base_content)

    if path_source_theme.exists():
        dir_output_themes.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path_source_theme, path_output_theme_file)
        print(f'Helix: {season}/{theme} applied successfully.')
    else:
        print(f'Error: Source theme not found at {path_source_theme}')

if __name__ == '__main__':
    current_season = 'spring'
    current_theme = 'blossom'
    
    build(current_season, current_theme)
