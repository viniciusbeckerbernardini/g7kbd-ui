# G7 RGB Command Center (`g7kbd-ui`)

**Complete native Linux desktop GUI and CLI for Dell G-Series 4-zone RGB keyboards (`187c:0550` / `187c:0551`).**

[![License: AGPL v3+](https://img.shields.io/badge/License-AGPL%20v3%2B-blue.svg)](LICENSE)
[![Platform: Linux](https://img.shields.io/badge/Platform-Linux%20%28Qt%206%29-1793d1.svg)](#installation)
[![Languages: EN | PT-BR | ES](https://img.shields.io/badge/i18n-English%20%7C%20Portugu%C3%AAs%20%7C%20Espa%C3%B1ol-2ecc71.svg)](#internationalization-i18n)

`g7kbd-ui` (**G7 RGB Command Center**) is a modern, hardware-focused Qt 6 (`PyQt6`) desktop application built on top of [`g7kbd`](https://github.com/ricardodeazambuja/g7kbd) by Ricardo de Azambuja. It brings full visual control over the Alienware AW-ELC 4-zone RGB keyboard controller found in Dell G7 and G5 laptops—without touching the terminal, running the GUI as `root`, or installing proprietary bloatware.

![G7 RGB Command Center — Dashboard & Live 4-Zone Preview](docs/screenshots/dashboard.png)

---

## Highlights

- **Interactive 4-Zone Keyboard Visualizer** — Real-time 25 FPS animated preview of **Left**, **Middle**, **Right**, and **Numpad** zones with instant group targeting (`Full (all)`, `Main (kb)`, `Numpad`, individual zones, or `Ctrl+Click` multi-zone selection).
- **All 7 Hardware RGB Effects** — Visual studio for **Solid Color**, **Pulse**, **Morph** (dual-color transition), **Breathe**, **Spectrum**, **Rainbow Wave**, and **Off**, dynamically showing only the color pickers and timing controls relevant to each effect.
- **Full Color Studio** — 2D HSV spectrum canvas, intensity slider, `#RRGGBB` hex input, numeric R/G/B spinboxes, `g7kbd` built-in palette swatches, and persistent recent color history.
- **Chained Animation Builder (`+` Syntax)** — Build looping multi-step lighting sequences per zone with reordering, step editing, and an exact **7-action hardware capacity meter** matching the AW-ELC firmware limit.
- **Intuitive Brightness & `Fn+F10` Cycle Editor** — Smooth `0–100%` brightness slider (automatically mapped to inverted `g7kbd dim 100..0` values), per-zone dimming, and visual customization of the `Fn+F10` hardware hotkey cycle.
- **Presets Library** — 6 curated built-in profiles (*Dell G-Series Ice Blue*, *Rainbow Wave*, *Tactical Focus*, *Cyberpunk Neon*, *Solar Flare*, *Stealth Red*) plus custom user presets with 4-zone RGB mini-previews and JSON import/export.
- **4 Persistence Tiers & Power-State Flash Slots** — Choose between **Volatile (`0xFFFF`)** zero-wear testing, **systemd (`/etc/g7kbd.conf`)** boot/resume persistence (recommended), **Controller Flash (`--save`)**, or autonomous per-state programming across all **7 hardware power slots (`0x5B`–`0x61`)** guarded by explicit flash-wear confirmation dialogs.
- **Rootless Architecture + PolicyKit Integration** — Daily RGB and brightness operations run as your normal desktop user via `udev` (`uaccess` / `plugdev`); administrative actions (`systemd` units, `/etc/g7kbd.conf`, `Fn+F10` daemon config) authenticate cleanly via `pkexec`.
- **Diagnostics & Safe Raw HID Console** — Live hardware telemetry, manual `/dev/hidrawN` selector, `--verbose` / `--dry-run` / `--dev-mock` modes, controller `reset`, application log exporter, and a `g7kbd raw` hexadecimal console that blocks destructive `0xFF` (*Erase Flash*) packets.
- **Built-in Internationalization (i18n)** — Native **English**, **Brazilian Portuguese (`pt_BR`)**, and **Spanish (`es`)** support with automatic OS locale detection and instant live switching in the sidebar.

---

## Screenshots

### Per-Zone Effects & Dual-Color Morph Studio
Configure individual or grouped zones with dual 2D HSV pickers, period (`ms`), speed (`tempo`), and live CLI command preview:

![Zones & Effects Studio](docs/screenshots/lighting-effects.png)

### Chained Multi-Step Animation Builder
Combine multiple effects into a seamless hardware loop per zone while tracking the 7-action AW-ELC controller budget in real time:

![Chained Animation Builder](docs/screenshots/chained-animations.png)

### Presets Library with 4-Zone Mini-Previews
Apply built-in profiles in one click, save your current setup, or share presets as portable `.json` files:

![Presets Library](docs/screenshots/presets-library.png)

### Persistence Tiers & Autonomous Power-State Slots
Persist lighting safely via `systemd` (`/etc/g7kbd.conf`) with zero flash wear, or program autonomous hardware slots (`AC Charged`, `AC Sleep`, `DC Low`, `Post Boot`, etc.):

![Persistence & Power-State Flash Slots](docs/screenshots/persistence-and-slots.png)

---

## Compatible Hardware

Designed for Dell G-Series laptops equipped with the 4-zone RGB **Alienware AW-ELC** USB HID controller (AlienFX API v5, 33-byte HID reports):

- `187c:0550` — Dell G7 7590 / 7790 and Dell G5 5590 / 5500 series (4-zone RGB models)
- `187c:0551` — Related Dell G-Series AW-ELC 4-zone RGB variant

Verify your controller in a terminal:

```bash
lsusb | grep -i 187c
```

> **No hardware handy?** Launch `./g7kbd-ui --dev-mock` on any Linux machine to explore the entire UI, live 4-zone visualizer, and real `g7kbd --dry-run` 33-byte packet generation without physical hardware connected.

---

## Installation

All native packages and installers include **both** the `g7kbd-ui` desktop application and the full `g7kbd` CLI + `Fn+F10` hotkey daemon (`g7kbd-hotkeyd`), `udev` rules for rootless access, `systemd` boot/resume units, and PolicyKit policy files.

> **Upgrading from CLI-only `g7kbd`?** If you previously installed upstream `g7kbd` via `sudo ./install.sh` into `/usr/local/bin`, you can keep your `/etc/g7kbd.conf` settings and either remove the old `/usr/local` binaries (`sudo ./uninstall.sh` without `--purge`) before installing a distro package, or install directly over `/usr/local` using the universal installer.

### Option 1: Portable AppImage (Any Linux Distro — Zero Dependencies)

Runs out of the box on Ubuntu, Fedora, Debian, Arch, Linux Mint, openSUSE, Pop!_OS, etc., with Python and Qt 6 bundled inside:

```bash
chmod +x G7_RGB_Command_Center-1.0.0-x86_64.AppImage
./G7_RGB_Command_Center-1.0.0-x86_64.AppImage
```

*(Note: for rootless `/dev/hidraw` access on a fresh machine, install the udev rule `60-dellg7-keyboard-lights.rules` into `/etc/udev/rules.d/` and reload `udevadm` once.)*

### Option 2: Universal Multi-Distro Bundle (`.tar.gz` — Prebuilt Binary + System Rules)

Installs the self-contained binary alongside `udev`, `systemd`, `Fn+F10`, and PolicyKit integration on **any** Linux distribution without requiring system `python3-pyqt6`:

```bash
tar -xzf g7kbd-ui-1.0.0-linux-x86_64.tar.gz
cd g7kbd-ui-1.0.0-linux-x86_64
sudo ./install.sh
```

### Option 3: Debian 13 (Trixie), Ubuntu, Linux Mint, Pop!_OS (`.deb`)

```bash
./scripts/build-deb.sh
sudo apt install ./dist/g7kbd-ui_1.0.0-1_all.deb
```

### Option 4: Fedora, RHEL, Rocky, AlmaLinux, openSUSE (`.rpm`)

```bash
./scripts/build-rpm.sh
# Fedora / RHEL:
sudo dnf install ./dist/g7kbd-ui-1.0.0-1*.noarch.rpm
# openSUSE:
sudo zypper install ./dist/g7kbd-ui-1.0.0-1*.noarch.rpm
```

### Option 5: Arch Linux, Manjaro, EndeavourOS (`Pacman`)

```bash
./scripts/build-arch.sh
sudo pacman -U ./dist/g7kbd-ui-1.0.0-1-any.pkg.tar.*
```

### Option 6: Run or Install Directly from Source

Install `PyQt6` from your distribution repositories (or a Python virtual environment):

```bash
# Debian / Ubuntu:
sudo apt install python3-pyqt6 python3-pyqt6.qtsvg pkexec

# Run directly from the repository:
./g7kbd-ui

# Or install system-wide into /usr/local (CLI + udev + systemd):
sudo ./install.sh
```

---

## Internationalization (i18n)

`g7kbd-ui` supports **English (`en`)**, **Brazilian Portuguese (`pt_BR`)**, and **Spanish (`es`)**:

1. **Automatic Detection** — Detects your desktop locale (`LC_ALL`, `LC_MESSAGES`, `LANGUAGE`, `LANG`) automatically on first launch, falling back to English.
2. **In-App Live Switcher** — Change the **Language** selector at the bottom of the left sidebar to switch the entire interface immediately; your choice is saved in `~/.config/g7kbd-ui/settings.json`.
3. **CLI & Environment Overrides** — Override the language for a single session without altering saved preferences:

```bash
g7kbd-ui --lang en
g7kbd-ui --lang pt_BR
g7kbd-ui --lang es

# Or via environment variable:
G7KBD_UI_LANG=es g7kbd-ui
```

---

## Command-Line Usage

### Desktop GUI (`g7kbd-ui`)

```bash
g7kbd-ui                        # Launch GUI (auto-detects AW-ELC controller & OS locale)
g7kbd-ui --lang en              # Launch GUI in English (choices: auto, en, pt_BR, es)
g7kbd-ui -d /dev/hidraw4        # Target a specific hidraw node
g7kbd-ui -v                     # Enable verbose 33-byte HID packet logging
g7kbd-ui --dry-run              # Build and inspect packets without writing to USB
g7kbd-ui --dev-mock             # Full hardware simulation mode for UI testing & demos
```

### Underlying CLI (`g7kbd`)

Every CLI capability from upstream `g7kbd` remains available directly in your terminal:

```bash
g7kbd status
g7kbd set rainbow
g7kbd set kb=white numpad=pulse:red:1200:200
g7kbd set left=color:ff6600+morph:ff6600:ff0055:1400:220
g7kbd dim 0                     # 100% brightness (0 = full, 100 = off)
g7kbd dim 50 -z kb              # 50% brightness on main keyboard zones only
g7kbd set --save solid:00bfff   # Write default profile to controller flash
g7kbd set --slot 0x60 pulse:red # Program low-battery (DC Low) flash slot
g7kbd reset                     # Reset AW-ELC controller volatile state
```

---

## Building All Release Artifacts & Running Tests

Build all 6 distribution targets (`standalone ELF`, `.AppImage`, `.tar.gz`, `.deb`, `.pkg.tar.xz`, `.rpm`) plus `dist/SHA256SUMS` in one command:

```bash
./scripts/build-all.sh
```

Run the automated test suite (CLI compatibility, zone chaining limits, PolicyKit helper security, `.deb`/`.pkg.tar.xz` verification, i18n AST catalog parity, and offscreen `PyQt6` UI smoke tests):

```bash
QT_QPA_PLATFORM=offscreen pytest -v
```

Regenerate documentation screenshots headlessly:

```bash
python3 scripts/generate-screenshots.py
```

---

## Hardware Notes & Protocol Documentation

- **Write-only active state**: The AW-ELC controller does not expose a read command for currently active zone colors or dimming percentage; `g7kbd-ui` displays live `0x20` hardware telemetry (firmware, platform ID, zone count, flash animation count), tracks session state, and reads `/etc/g7kbd.conf`.
- **Per-zone action budget**: Each zone supports up to **~7 internal hardware actions** (`color`/`pulse`/`off` = 1 action, `morph`/`breathe` = 2 actions, `spectrum`/`rainbow` = 7 actions). Both `CommandBuilder` and the UI enforce this limit before execution.
- **Flash write endurance**: Controller flash (`--save` / `--slot`) has finite write cycles. Prefer **`systemd` persistence (`/etc/g7kbd.conf`)** for daily setups.

Further technical documentation in [`docs/`](docs/):

- [`docs/ui-architecture.md`](docs/ui-architecture.md) — `g7kbd-ui` layered architecture, 1:1 CLI feature matrix, PolicyKit security model, and i18n design
- [`docs/advanced.md`](docs/advanced.md) — Advanced CLI usage, effect timing, action chaining, and power-state slots
- [`docs/protocol.md`](docs/protocol.md) — Reverse-engineered Alienware AW-ELC (AlienFX API v5) 33-byte USB HID protocol specification
- [`docs/findings.md`](docs/findings.md) — Hardware reverse-engineering notes and controller quirks

---

## Credits & License

- **Graphical Application, Multi-Distro Packaging & i18n (`g7kbd-ui`)**: [Vinícius Becker Bernardini](https://github.com/viniciusbeckerbernardini/g7kbd-ui)
- **Original `g7kbd` CLI, `Fn+F10` Hotkey Daemon & AW-ELC Protocol Reverse Engineering**: [Ricardo de Azambuja (`ricardodeazambuja/g7kbd`)](https://github.com/ricardodeazambuja/g7kbd)

Licensed under the **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)**. See [`LICENSE`](LICENSE) for the full text.
