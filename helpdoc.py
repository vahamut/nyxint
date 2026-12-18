from rich.console import Console
from rich.panel import Panel
from rich.text import Text


C_THEME = 'bold rgb(153,255,102)'

HELP_DATA = {
    'theme': {
        'title': 'nyx theme engine',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx theme [white]<options>[/white]

[{C_THEME}]OPTIONS:[/{C_THEME}]
  [white]-l, --list[/white] [dim]{{background,theme,asciiart}}[/dim]
                List available resources dynamically
  [white]-s, --set[/white]  [dim]SEASON THEME ASCII[/dim]
                Apply complete theme
                [dim](default: spring blossom butterfly)[/dim]
  [white]-B, --background[/white]  [dim]SEASON IMAGE[/dim]
                Apply background image

[{C_THEME}]EXAMPLES:[/{C_THEME}]
  nyx theme --list theme
  nyx theme -s spring blossom butterfly
'''
    },
    'power': {
        'title': 'nyx power manager',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx power [white]<mode>[/white] [dim](required one)[/dim]

[{C_THEME}]MODES (MUTUALLY EXCLUSIVE):[/{C_THEME}]
  [white]-f, --forge[/white]          Switch system to [bold red]`FORGE`[/bold red] mode (High-Performance Compiled)
  [white]-z, --zen[/white]            Switch system to [bold green]`ZEN`[/bold green] mode (Zero-Footprint Quiet)
  [white]-N, --napoff[/white]         Set [bold red]`OFF`[/bold red] auto suspend
  [white]-n, --napon[/white]          Set [bold green]`ON`[/bold green] auto suspend
  [white]-w, --watch[/white]          Start to watch suspend status
  [white]--watch-daemonize[/white]    Start daemon to watch suspend status
  [white]--kill-daemon[/white]        Kill daemon to watch suspend status
  [white]-t, --toggle[/white]         Toggle auto suspend
  [white]-C, --current[/white]        Show current setting

[{C_THEME}]EXAMPLES:[/{C_THEME}]
  nyx power --forge
  nyx power -z
  nyx power --watch-daemonize
  nyx power --kill-daemon
'''
    },
    'health': {
        'title': 'nyx health helper',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx health [white][options][/white] [dim](omitted for all checks)[/dim]

[{C_THEME}]OPTIONS:[/{C_THEME}]
  [white]-v, --verbose[/white]  Show detailed metrics and full traces
  [white]-m, --memory[/white]   Check memory rollup and usage
  [white]-z, --zombie[/white]   Scan and report zombie processes
  [white]-M, --memfrag[/white]  Analyze buddyinfo kernel fragmentation page matrix
  [white]-D, --drop[/white]     Drop page/slab caches

[{C_THEME}]EXAMPLES:[/{C_THEME}]
  nyx health --memfrag
  nyx health -m -v
  nyx health --drop
'''
    },
    'mtu': {
        'title': 'mtu manager',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx mtu [white]<options>[/white]
  nyx mtu [white]<command>[/white] [dim][options][/dim]

[{C_THEME}]GLOBAL OPTIONS:[/{C_THEME}]
  [white]-C, --current[/white]     Show current MTU value
  [white]-s, --set[/white] [dim]MTU[/dim]     Update specific MTU value

[{C_THEME}]COMMANDS:[/{C_THEME}]
  [white]scan[/white]             Run ICMP path MTU discovery pulse scan
  [white]plot[/white]             Show graph
  [white]max[/white]              Show max MTU value

[{C_THEME}]SCAN OPTIONS:[/{C_THEME}]
  [white]-r, --range[/white] [dim]TOP BOTTOM[/dim]  MTU scan range (default: 1400 1200)
  [white]-i, --interval[/white] [dim]INT[/dim]      Scan step interval size
  [white]-c, --commit[/white]         Save logs to SQLite3
  [white]-u, --update[/white]         Update current MTU to scanned max value

[{C_THEME}]MAX OPTIONS:[/{C_THEME}]
  [white]-S, --succeed[/white]       Show successed max MTU
  [white]-E, --error[/white]         Show error max MTU
  [white]-L, --loss[/white]           Show loss max MTU
  [white]-T, --timeout[/white]       Show timeout max MTU
  [white]-A, --all[/white]             Show all max MTU values

[{C_THEME}]EXAMPLES:[/{C_THEME}]
  nyx mtu --current
  nyx mtu scan -r 1500 1300 -c -u
  nyx mtu max --all
'''
    },
    'do': {
        'title': 'nyx todo manager',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx do [white][options][/white] [white]<command>[/white] [dim][args][/dim]

[{C_THEME}]COMMANDS:[/{C_THEME}]
  [white]add[/white]                    Add new todo item
  [white]done <id>[/white]              Mark todo item as done
  [white]undone <id>[/white]            Mark todo item as undone
  [white]rows[/white]                   Show latest N rows
  [white]search[/white]                 Search todos by keyword
  [white]update[/white]                 Update todo content by id
  [white]rm <id|range|cache>...[/white] Remove todo item(s) or cache
  [white]amount[/white]                 Show count with genre and category
  [white]backup / restore[/white]       Backup or restore database
  [white]cache / restore_cache[/white]  Inspect or restore deleted cache
  [white]cleanup[/white]                Remove db and cache file

[{C_THEME}]OPTIONS:[/{C_THEME}]
  [white]-g, --genre[/white]            Show genres
  [white]-c, --category[/white]         Show categories
  [white]-G, --GENRE[/white]            Filter by genre
  [white]-C, --CATEGORY[/white]         Filter by category
  [white]-P1, --PRIORITY1[/white]       Show priority level 1 items
  [white]-P2, --PRIORITY2[/white]       Show priority level 2 items
  [white]-d, --days[/white]             Filter by days (e.g. '2' or '3-6')
  [white]-D, --DONE[/white]             Show completed tasks
  [white]-U, --UNDONE[/white]           Show uncompleted tasks (default)
  [white]-R, --REMOVE_ALL[/white]       Remove all rows

[{C_THEME}]EXAMPLES:[/{C_THEME}]
  nyx do done 3
  nyx do -D
  nyx do rm 2 4-6
  nyx do rows 10
  nyx do add "test" -g DEV -p1
  nyx do search "mtu"
'''
    },
    'cal': {
        'title': 'nyx calendar manager',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx cal [white]<options>[/white]
  nyx cal [white]<command>[/white] [dim][options][/dim]

[{C_THEME}]GLOBAL OPTIONS:[/{C_THEME}]
  [white]-D, --run-daemon[/white]   Run calendar daemon (with mail notification)
  [white]-K, --kill-daemon[/white]  Kill calendar daemon
  [white]-S, --sync[/white]         Sync with calcurse apts and CalDAV

[{C_THEME}]COMMANDS:[/{C_THEME}]
  [white]list[/white]               List schedules
  [white]add[/white]                Add new schedule

[{C_THEME}]LIST OPTIONS:[/{C_THEME}]
  [white]-l, --latest[/white]       List schedules for three days

[{C_THEME}]ADD ARGUMENTS & OPTIONS:[/{C_THEME}]
  [white]title[/white]              Title of schedule
  [white]start_at[/white]           Start at (e.g. 2026-12-6--1000, 12-6--1000, 6--1000)
  [white][end_at][/white]           End at (e.g. --1500, 7--1500, 2026-12-6--1500)
  [white]-d, --detail[/white]       Detail of schedule
  [white]-g, --genre[/white]        Genre name
  [white]-c, --category[/white]     Category name

[{C_THEME}]FEATURES:[/{C_THEME}]
  Includes email notification support for schedule alerts

[{C_THEME}]EXAMPLES:[/{C_THEME}]
  nyx cal list -l
  nyx cal add test 20--1000 --1500 -g job -c dev_management
  nyx cal --sync
  nyx cal -D
'''
    },
    'upgrade': {
        'title': 'nyx upgrade manager',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx upgrade [white]<target>[/white]

[{C_THEME}]TARGETS:[/{C_THEME}]
  [white]--helix[/white]      Check latest GitHub release and upgrade Helix
  [white]--nushell[/white]    Check latest GitHub release and upgrade Nushell
  [white]--rustc[/white]      Check latest GitHub release and upgrade Rustc

[{C_THEME}]EXAMPLES:[/{C_THEME}]
  nyx upgrade --helix
  nyx upgrade --rustc
'''
    },
    'default': {
        'title': 'nyx system controller',
        'body': f'''
[{C_THEME}]USAGE:[/{C_THEME}]
  nyx [white]<command>[/white] [dim][options][/dim]

[{C_THEME}]COMMANDS:[/{C_THEME}]
  [white]theme[/white]        Set Entire Theme
  [white]power[/white]        Manage Power Resource
  [white]health[/white]       Diagnose system pulse
  [white]mtu[/white]          Scan and plot interface MTU
  [white]do[/white]           Manage todo items
  [white]cal[/white]          Manage Google Calendar
  [white]upgrade[/white]      One-stop upgrade for tools

[{C_THEME}]HELP TIPS:[/{C_THEME}]
  nyx [white]<command>[/white] -h   Show fully detailed options for specific subcommand
'''
    }
}


def render_help_panel(title: str, body: str) -> None:
    '''
    Renders help text inside a styled terminal box using rich panels.
    '''
    border_color = C_THEME.replace('bold', '').strip()
    console = Console()
    console.print(
        Panel(
            Text.from_markup(body.strip()),
            border_style=border_color,
            title=title,
            expand=False
        )
    )


def show_nyx_help(subcommand: str = None) -> None:
    '''
    Displays the help document matching the subcommand string.
    '''
    data = HELP_DATA.get(subcommand, HELP_DATA['default'])
    render_help_panel(title=data['title'], body=data['body'])
