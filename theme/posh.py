import os
from theme import defines

import shutil

def build(season, theme):
    '''
    '''
    posh_theme = theme + '.json'
    dir_target_theme = defines.PATH_DIR_THEME_SOURCE / season / theme / posh_theme
    
    if not dir_target_theme.is_file():
        print(f'posh theme not found: {dir_target_theme}')
        return

    current_posh_path = defines.PATH_DIR_CURRENT / 'config.json'

    if current_posh_path.exists() or current_posh_path.is_symlink():
        current_posh_path.unlink()

    shutil.copy2(dir_target_theme, current_posh_path)
    
    print(f'Posh Theme deployed: {dir_target_theme.name} -> config.json')    

if __name__ == '__main__':
    build('spring', 'blossom')
