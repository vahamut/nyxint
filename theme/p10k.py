import shutil
from pathlib import Path

def build(season, theme):
    theme_p10k_path = Path.home() / f'.config/themes/{season}/{theme}/p10k.theme'
    output_path = Path.home() / '.config/themes/current-theme/p10k'
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if theme_p10k_path.exists():
        shutil.copy(theme_p10k_path, output_path)
        print(f'p10k: Deployed {theme_p10k_path} to {output_path}')
    else:
        print(f'[ERROR] p10k.theme not found at {theme_p10k_path}')

if __name__ == '__main__':
    build('spring', 'blossom')
