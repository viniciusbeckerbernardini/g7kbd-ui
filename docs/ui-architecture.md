# `g7kbd-ui` Architecture & Feature Coverage Matrix

This document describes the modular architecture of `g7kbd-ui` (**G7 RGB Command Center**), its privilege separation model, its internationalization engine, and the full 1:1 mapping between [`g7kbd`](https://github.com/ricardodeazambuja/g7kbd) CLI capabilities and graphical UI components.

## 1. Layered Architecture Overview

`g7kbd-ui` acts as a clean, decoupled desktop presentation and orchestration layer over the upstream `g7kbd` executable, without reimplementing the Alienware AW-ELC USB/HID protocol or running the graphical interface as `root`:

```
g7kbd_ui/
├── i18n/                     # Lightweight zero-dependency internationalization engine
│   ├── __init__.py           # I18nManager, tr(), POSIX locale detection, settings.json persistence
│   ├── pt_br.py              # Complete Brazilian Portuguese (pt_BR) translation catalog
│   └── es.py                 # Complete Spanish (es) translation catalog
├── models/                   # Validated data structures & canonical hardware constants
│   ├── constants.py          # 4 RGB zones, 7 effects, timing bounds, 0x5B..0x61 power slots, named colors
│   ├── effects.py            # EffectStep, ZoneConfig, KeyboardLightingConfig, brightness <-> dim mapping
│   └── device.py             # ConnectionState, DeviceInfo, ExecutionResult, DiagnosticReport
├── core/                     # Business logic, centralized CLI argument construction & OS integration
│   ├── zones.py              # ZoneManager: all, kb, numpad, single-zone, and multi-zone selection
│   ├── effects_manager.py    # Effect metadata & real-time 25 FPS RGB preview sampler
│   ├── command_builder.py    # SINGLE source of truth for argv validation/generation & /etc/g7kbd.conf parsing
│   ├── cli_runner.py         # Safe subprocess runner (argv list, shell=False, serialized HID I/O lock)
│   ├── device_manager.py     # /sys/class/hidraw discovery, status output parser & session state tracker
│   ├── presets_manager.py    # XDG JSON storage (~/.config/g7kbd-ui/presets.json) & recent RGB history
│   ├── persistence_manager.py # Volatile (0xFFFF), systemd (/etc/g7kbd.conf), Flash (--save / --slot)
│   ├── systemd_manager.py    # systemctl inspector, udev/hwdb health checks, Fn+F10 cycle & pkexec bridge
│   └── controller.py         # Shared application facade coordinating views and core services
├── helpers/
│   └── pkexec_helper.py      # Minimal audited root helper invoked strictly via PolicyKit (pkexec)
└── ui/                       # Native Qt 6 (PyQt6) desktop UI designed for KDE Plasma / Breeze Dark
    ├── theme.py              # Hardware-grade dark palette, custom QSS & vector SVG icons
    ├── worker.py             # Asynchronous QThreadPool / QRunnable execution (non-blocking HID I/O)
    ├── main_window.py        # Sidebar navigation, live language switcher & persistent 4-zone visualizer
    ├── widgets/              # KeyboardVisualizer, ColorPicker, TimingControls, FlashWarningDialog
    └── views/                # Dashboard, Lighting, Chaining, Brightness, Presets, Persistence, Services, Diagnostics
```

## 2. Complete Feature Coverage Matrix (`g7kbd` CLI → `g7kbd-ui`)

| `g7kbd` Capability | Upstream CLI Syntax / Mechanism | `g7kbd-ui` Representation |
|---|---|---|
| Hardware discovery & status | `g7kbd status` | `DashboardView` + `DiagnosticsView` (`DeviceManager`) |
| Manual HID device override | `-d /dev/hidrawN` | Dropdown + manual path field in `DiagnosticsView` |
| Verbose packet inspection | `-v` / `--verbose` | **Verbose (-v)** toggle + 33-byte packet log in `DiagnosticsView` |
| Simulated packet generation | `--dry-run` | **Dry-Run** toggle + **Dev Simulation (`--dev-mock`)** mode |
| Zones & zone groups | `0/left`, `1/middle`, `2/right`, `3/numpad`, `kb`, `all` | Interactive `KeyboardVisualizerWidget` + group selection pills |
| `color` (`solid`) effect | `color:<hex>` | `LightingView` (shows single 2D HSV Color Picker only) |
| `pulse` effect | `pulse:<hex>[:period[:tempo]]` | `LightingView` (1 Color Picker + Period + Tempo sliders) |
| `morph` effect | `morph:<c1>:<c2>[:period[:tempo]]` | `LightingView` (Start Color + End Color + Period + Tempo sliders) |
| `breathe` effect | `breathe:<hex>[:period[:tempo]]` | `LightingView` (1 Color Picker + Period + Tempo sliders) |
| `spectrum` effect | `spectrum[:period[:tempo]]` | `LightingView` (Period + Tempo sliders; 0 color pickers) |
| `rainbow` effect | `rainbow[:period[:tempo]]` | `LightingView` (Period + Tempo sliders; phase-shifted wave preview) |
| `off` effect | `off` | `LightingView` + quick-off actions in Dashboard and sidebar |
| Global timing defaults | `--period <ms>`, `--tempo <n>` | Run-default timing controls in `LightingView` |
| Action chaining (`+`) | `spec1+spec2+...` (max ~7 actions/zone) | `ChainingView` with live 7-action hardware capacity meter |
| Brightness / dimming | `g7kbd dim <0..100> [-z zones]` | `BrightnessView` (maps intuitive `0–100%` brightness ↔ `dim 100..0`) |
| `Fn+F10` cycle levels | `DIM_LEVELS` in `g7kbd-hotkeyd` | `Fn+F10` cycle editor in `BrightnessView` persisted via PolicyKit |
| `systemd` persistence | `/etc/g7kbd.conf` + `g7kbd.service` | `PersistenceView` (read, import into visualizer & save via PolicyKit) |
| Controller flash default | `g7kbd set --save ...` | `PersistenceView` guarded by explicit `FlashWarningDialog` |
| Power-state flash slots | `--slot 0x5B..0x61` (7 power states) | Individual Power Slots card in `PersistenceView` + `FlashWarningDialog` |
| Controller recovery reset | `g7kbd reset` | **Reset Controller** action in `DiagnosticsView` |
| Raw HID protocol console | `g7kbd raw <HEX...>` | **Raw Packet Sender** in `DiagnosticsView` blocking destructive `0xFF` |
| Linux service management | `g7kbd`, `g7kbd-resume`, `g7kbd-hotkey` | `ServicesView` with live `systemctl` telemetry & PolicyKit controls |

## 3. Write-Only Hardware State Model

As documented in [`docs/protocol.md`](protocol.md), the Alienware AW-ELC (`187c:0550` / `187c:0551`) controller is **write-only** with respect to active zone colors, animations, and dimming levels:

- `0x20` read queries expose **firmware version**, **status byte**, **platform ID**, **zone count**, and **stored animation count**, which `g7kbd-ui` displays as live hardware telemetry.
- Active brightness and lighting effects cannot be queried back from the USB controller; `g7kbd-ui` transparently labels unsynchronized brightness as *Not available* on startup, tracks session-applied configurations, and reads `/etc/g7kbd.conf` to display the configured boot profile.

## 4. Security & Privilege Separation

- **Rootless daily RGB control**: all `set`, `dim`, `status`, `reset`, and safe `raw` commands run as the unprivileged desktop user via `uaccess` / `plugdev` udev rules (`60-dellg7-keyboard-lights.rules`).
- **Zero shell invocation**: every command is executed via `subprocess.run(argv, shell=False)` with strict input validation in `CommandBuilder` and a re-entrant threading lock preventing concurrent `/dev/hidraw` collisions.
- **PolicyKit (`pkexec`) isolation**: the Qt GUI never runs as `root`. Administrative operations (updating `/etc/g7kbd.conf`, tuning `Fn+F10` levels, reloading `udev`, or managing `systemd` units) invoke `g7kbd-ui-pkexec-helper`, which enforces strict allowlists and rejects `--save`, `--slot`, or `raw` tokens inside `/etc/g7kbd.conf`.

## 5. Internationalization (i18n)

- Canonical English (`en`) `msgid` keys throughout the codebase with complete `pt_BR` (Brazilian Portuguese) and `es` (Spanish) catalogs under `g7kbd_ui/i18n/`.
- Automatic POSIX locale detection (`LC_ALL` → `LC_MESSAGES` → `LANGUAGE` → `LANG`), CLI override (`--lang {auto,en,pt_BR,es}`), environment override (`G7KBD_UI_LANG`), and instant live language switching from the sidebar persisted in `~/.config/g7kbd-ui/settings.json`.
- Verified in CI by an AST completeness test (`tests/test_i18n.py`) asserting 100% key and `{placeholder}` parity across all catalogs.

## 6. Multi-Distro Packaging & Standalone Runtime

- **Standalone ELF & AppImage**: PyInstaller single-file executable (`scripts/build-binary.sh`) and portable AppImage (`scripts/build-appimage.sh`) embed `g7kbd.py` (`--internal-g7kbd-cli`) and the PolicyKit helper (`--internal-pkexec-helper`), enabling zero-dependency execution across any modern `x86_64` Linux distribution.
- **Native distro packages**: Debian/Ubuntu `.deb` (`scripts/build-deb.sh`), Fedora/RHEL/openSUSE `.rpm` (`scripts/build-rpm.sh`), Arch Linux `PKGBUILD` / `.pkg.tar.xz` (`scripts/build-arch.sh`), and universal portable `.tar.gz` (`scripts/build-tarball.sh`).
