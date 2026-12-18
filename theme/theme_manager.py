import alacritty
import background
import defines
import fastfetch
import helix
import p10k
import tmux
import zsh
import inspect


class ThemeManager:
    def __init__(self) -> None:
        self.__modules = [
            alacritty, background, fastfetch,
            helix, p10k, tmux, zsh,
        ]

    def run(self, season, theme_name, image_name, ascii_name):
        available_args = {
            'season': season,
            'theme': theme_name,
            'image_name': image_name,
            'ascii_name': ascii_name
        }

        for module in self.__modules:
            func_build = getattr(module, 'build', None)
            if not callable(func_build):
                continue

            signature = inspect.signature(func_build)
            params = signature.parameters
            kwargs = {k: v for k, v in available_args.items() if k in params}

            func_build(**kwargs)

    def ch_background(self, season, bg_name):
        bg_name += '.jpg'
        background.build(season, bg_name)


if __name__ == '__main__':
    manager = ThemeManager()
    manager.ch_background('spring', 'blossom')
#    manager.run('spring', 'blossom', 'blossom.jpg', 'butterfly')
