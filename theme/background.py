import subprocess
from pathlib import Path

def build(season, image_name):
    img = image_name + '.jpg'
    bg_path = Path.home() / '.config/themes/backgrounds' / season / img

    if bg_path.exists():
        subprocess.run(['feh', '--bg-fill', str(bg_path)])
        print(f'Background: Applied {bg_path}')
    else:
        print(f'[ERROR] Background image not found: {bg_path}')

if __name__ == '__main__':
    build('spring', 'blossom')
