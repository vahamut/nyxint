from pathlib import Path

# Roots
PATH_DIR_HOME = Path.home()
PATH_DIR_THEME_ROOT = PATH_DIR_HOME / '.config/themes'
PATH_DIR_THEME_SOURCE = PATH_DIR_THEME_ROOT / 'source'
PATH_DIR_BASE = PATH_DIR_THEME_ROOT / 'base'
PATH_DIR_CONF = PATH_DIR_BASE / 'configure'
PATH_DIR_STYLES = PATH_DIR_BASE / 'styles'

# Application Specific Bases
PATH_DIR_BASE_ALACRITTY = PATH_DIR_CONF / 'alacritty'
PATH_DIR_BASE_TMUX      = PATH_DIR_CONF / 'tmux'
PATH_DIR_BASE_HELIX     = PATH_DIR_CONF / 'helix'
PATH_DIR_BASE_TAGVIEW   = PATH_DIR_CONF / 'tagview-engine'

# Styles (Switchable Components)
PATH_DIR_STYLE_TMUX     = PATH_DIR_STYLES / 'tmux'
PATH_DIR_STYLE_TAGVIEW  = PATH_DIR_STYLES / 'tagview-engine'

# Assets
PATH_DIR_BACKGROUND     = PATH_DIR_THEME_ROOT / 'backgrounds'
PATH_DIR_ASCIIART       = PATH_DIR_THEME_ROOT / 'asciiarts'

# Output (The 'Active' environment)
PATH_DIR_CURRENT = PATH_DIR_THEME_ROOT / 'current-theme'

# Utils
PATH_DIR_SCRIPTS = PATH_DIR_HOME / '.config/scripts'
