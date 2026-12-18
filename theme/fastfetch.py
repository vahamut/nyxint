import re
from pathlib import Path
from theme import defines

def build(season, theme, ascii_name):
    '''
    '''
    theme_root = Path.home() / '.config/themes'
    theme_dir = defines.PATH_DIR_THEME_SOURCE / season / theme
    ascii_dir = theme_root / 'asciiarts'
    current_dir = theme_root / 'current-theme'
    
    conf_input = theme_dir / 'fastfetch.theme'
    conf_output = current_dir / 'fastfetch.jsonc'
    
    ascii_name += '.asciiart'
    target_ascii_path = ascii_dir / ascii_name

    current_dir.mkdir(parents=True, exist_ok=True)

    if not conf_input.exists():
        print(f'[ERROR] fastfetch.theme not found at {conf_input}')
        return

    content = conf_input.read_text()
    
    new_content = re.sub(
        r"('source':\s*').*?", 
        f'\\1{target_ascii_path}', 
        content
    )

    conf_output.write_text(new_content)
    print(f'Fastfetch: Configured with {target_ascii_path}')

if __name__ == '__main__':
    build('spring', 'blossom', 'butterfly')
