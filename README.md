# nyxint — nyx system controller (in development)

A unified system control hub designed with a minimal footprint to streamline environment visuals, power scaling, diagnostics, task/calendar workflows, component upgrades, and interface MTU management on Debian.

---

## 🛠️ Unified CLI Commands

1. **Theme Manage (`theme`)** — Multi-component aesthetic synchronization
2. **Power Manage (`power`)** — Hardware profile toggling and sleep/resume monitoring
3. **Health Info (`health`)** — Low-layer system & kernel diagnostics
4. **MTU Manager (`mtu`)** — Scan, plot, and manage interface MTU
5. **Todo Manager (`do`)** — SQLite-backed task management with backup/restore
6. **Calendar Manager (`cal`)** — Google Calendar / calcurse sync, daemon alerts, and keyword classification
7. **App Upgrade (`upgrade`)** — One-stop upstream version management

---

### 1. Theme Manage (`theme`)
Synchronizes themes and visual components across your desktop environment in a single shot.

- **Targeted Tools & Elements:** Alacritty / Zsh / Oh My Posh / Helix / Wallpapers / Tmux / Fastfetch / ASCII Art

```nushell
nyx theme -l [background | theme | asciiart]
nyx theme -s <season> <theme> <asciiart>
nyx theme -B <season> <image_name_without_ext>
```

---

### 2. Power Manage (`power`)
Toggle operational profiles and manage auto-suspend or sleep/resume watching (Mutually Exclusive).

```nushell
nyx power --forge
nyx power --zen
nyx power [--napon | --napoff | --toggle | --current]
nyx power [--watch | --watch-daemonize]
nyx power --kill-daemon
```

---

### 3. Health Info (`health`)
Diagnose system pulse, process layers, and kernel structures, or drop caches. Omitting options runs all diagnostics.

```nushell
nyx health --verbose
nyx health [--memory | --memfrag]
nyx health --zombie
nyx health --drop
```

---

### 4. MTU Manager (`mtu`)
Run ICMP path MTU discovery scans, plot results, and update interface MTU values.

```nushell
nyx mtu --current
nyx mtu -s <MTU>
nyx mtu scan [-r TOP BOTTOM] [-i INT] [-c] [-u]
nyx mtu plot
nyx mtu max [-S | -E | -L | -T | -A]
```

---

### 5. Todo Manager (`do`)
Manage tasks, priorities, completion state, backups, and restore caches.

```nushell
nyx do add "test" -g DEV -p1
nyx do done 3
nyx do rows 10
nyx do search "mtu"
nyx do rm 2 4-6
nyx do [-D | -U | -P1 | -P2]
```

---

### 6. Calendar Manager (`cal`)
Sync schedules with calcurse/CalDAV, run notification daemons, and auto-classify events via title keywords.

- **Keyword Whitelist Classification:** Putting a matching keyword in a Google Calendar title (e.g. `来客: 友人`) automatically maps the entry to its configured genre/category (such as `LIFE` / `EVENT`) in the `nyx cal` database.

```nushell
nyx cal list -l
nyx cal add test 20--1000 --1500 -g job -c ops
nyx cal --sync
nyx cal [-D | -K]
```

---

### 7. App Upgrade (`upgrade`)
Check latest GitHub releases and upgrade supported tools in one step.

```nushell
nyx upgrade [--helix | --nushell | --rustc]
```

---

## 🔐 Privileges & Wrapper Example

`mtu` operations and cache dropping (`health -D` / `--drop`) require elevated privileges. Keep personal paths in a local wrapper such as `~/.local/bin/nyx` rather than committing them to the repository:

```zsh
#!/usr/bin/zsh
# ~/.local/bin/nyx

VENV_PY="/path/to/nyxint/.venv/bin/python"
ENTRY="/path/to/nyxint/main.py"

subcmd="${1:-}"
need_sudo=0

case "$subcmd" in
    mtu)
        need_sudo=1
        ;;
    health)
        for arg in "${@:2}"; do
            if [[ "$arg" == "-D" || "$arg" == "--drop" ]]; then
                need_sudo=1
                break
            fi
        done
        ;;
esac

if (( need_sudo )); then
    exec sudo -- "$VENV_PY" "$ENTRY" "$@"
else
    exec "$VENV_PY" "$ENTRY" "$@"
fi
```

---

## 📁 Local Configuration (Excluded from Git)

Personal databases and config files live outside the repository under `~/.config/nyx/`:

- `~/.config/nyx/cal/classification.conf` — Genre/category mapping and Google Calendar title keyword whitelist
- `~/.config/nyx/mail.conf` — Mail notification settings
- `*.db` / logs / PIDs — Local runtime data (keep ignored)
