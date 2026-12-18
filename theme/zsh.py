import os
from pathlib import Path

def build(season, theme):
    base_style_path = Path.home() / '.config/themes/base/styles/text-cursor.style'
    theme_color_path = Path.home() / f'.config/themes/{season}/{theme}/text-cursor.color'
    output_path = Path.home() / '.config/themes/current-theme/zsh/cursor.zsh'

    output_path.parent.mkdir(parents=True, exist_ok=True)

    cursor_script = []
    cursor_script.append(f'# Generated Cursor Settings: {season}/{theme}')

    if base_style_path.exists():
        with open(base_style_path, 'r') as f:
            cursor_script.append(f.read())
    
    if theme_color_path.exists():
        with open(theme_color_path, 'r') as f:
            cursor_script.append(f.read())

    header = 'function _zte_cursor_highlight() {'
    content = '''
    }
        '''

    with open(output_path, 'w') as f:
        f.write(header)
        f.write('\n\t'.join(cursor_script))
        f.write(content)
    
    print(f'Cursor: Generated at {output_path}')


if __name__ == '__main__':
    build('spring', 'blossom')
