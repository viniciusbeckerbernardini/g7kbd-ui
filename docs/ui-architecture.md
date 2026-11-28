# Arquitetura do g7kbd-ui e Matriz de Funcionalidades

Este documento descreve a arquitetura modular do `g7kbd-ui` e a matriz completa de correspondência entre os recursos do `g7kbd` original e os componentes visuais da aplicação.

## 1. Visão Geral em Camadas

O `g7kbd-ui` atua como uma camada visual desacoplada sobre o executável `g7kbd`, sem duplicar o protocolo USB/HID nem exigir execução da interface gráfica como `root`:

```
g7kbd_ui/
├── models/                 # Estruturas de dados imutáveis/validadas e constantes canônicas
│   ├── constants.py        # Zonas, efeitos, limites de tempo, slots 0x5B..0x61, cores nomeadas
│   ├── effects.py          # EffectStep, ZoneConfig, KeyboardLightingConfig, conversão brilho <-> dim
│   └── device.py           # ConnectionState, DeviceInfo, ExecutionResult, DiagnosticReport
├── core/                   # Regras de negócio, geração centralizada de comandos e integração OS
│   ├── zones.py            # ZoneManager: seleção all, kb, numpad, individual e multi-zona
│   ├── effects_manager.py  # Metadados por efeito e amostrador em tempo real da prévia RGB
│   ├── command_builder.py  # ÚNICO ponto de montagem/validação de argv e parser de /etc/g7kbd.conf
│   ├── cli_runner.py       # Execução segura via subprocess (lista de args, sem shell=True, lock IO)
│   ├── device_manager.py   # Descoberta /sys/class/hidraw, parser de status e rastreamento de sessão
│   ├── presets_manager.py  # Armazenamento JSON XDG (~/.config/g7kbd-ui/presets.json) + histórico RGB
│   ├── persistence_manager.py # Volátil (0xFFFF), systemd (/etc/g7kbd.conf), Flash (--save / --slot)
│   ├── systemd_manager.py  # Consulta systemctl, udev/hwdb, ciclo Fn+F10 e elevação via pkexec
│   └── controller.py       # Facade central compartilhada pelas telas
├── helpers/
│   └── pkexec_helper.py    # Helper administrativo mínimo auditado (executado exclusivamente via PolicyKit)
└── ui/                     # Interface nativa Qt 6 (PyQt6) integrada ao KDE Plasma
    ├── theme.py            # Paleta escura de hardware (Breeze Dark), QSS e ícones vetoriais SVG
    ├── worker.py           # Pool assíncrono QThreadPool/QRunnable (operações HID não bloqueiam a UI)
    ├── main_window.py      # Navegação lateral, visualizador persistente de 4 zonas e barra de estado
    ├── widgets/            # KeyboardVisualizer, ColorPicker, TimingControls, FlashWarningDialog
    └── views/              # Dashboard, Lighting, Chaining, Brightness, Presets, Persistence, Services, Diagnostics
```

## 2. Matriz de Cobertura Completa (`g7kbd` CLI → `g7kbd-ui`)

| Capacidade do `g7kbd` | Sintaxe / Mecanismo Original | Representação no `g7kbd-ui` |
|---|---|---|
| Descoberta e Status | `g7kbd status` | `DashboardView` + `DiagnosticsView` (`DeviceManager`) |
| Dispositivo manual | `-d /dev/hidrawN` | Seletor + campo manual em `DiagnosticsView` |
| Depuração de pacotes | `-v` / `--verbose` | Toggle **Verbose (-v)** + Console de pacotes 33B em `DiagnosticsView` |
| Execução simulada | `--dry-run` | Toggle **Dry-Run** + **Modo Simulação Dev (`--dev-mock`)** |
| Zonas e grupos | `0/left`, `1/middle`, `2/right`, `3/numpad`, `kb`, `all` | `KeyboardVisualizerWidget` clicável + pílulas de grupo |
| Efeito `color` (`solid`) | `color:<hex>` | `LightingView` (exibe apenas Seletor de Cor) |
| Efeito `pulse` | `pulse:<hex>[:period[:tempo]]` | `LightingView` (1 Cor + Período + Velocidade) |
| Efeito `morph` | `morph:<c1>:<c2>[:period[:tempo]]` | `LightingView` (Cor Inicial + Cor Final + Período + Velocidade) |
| Efeito `breathe` | `breathe:<hex>[:period[:tempo]]` | `LightingView` (1 Cor + Período + Velocidade) |
| Efeito `spectrum` | `spectrum[:period[:tempo]]` | `LightingView` (apenas Período + Velocidade) |
| Efeito `rainbow` | `rainbow[:period[:tempo]]` | `LightingView` (apenas Período + Velocidade; onda defasada na prévia) |
| Efeito `off` | `off` | `LightingView` + atalhos rápidos no Dashboard e barra lateral |
| Padrões globais | `--period <ms>`, `--tempo <n>` | Campos de padrão da execução em `LightingView` |
| Chaining (`+`) | `spec1+spec2+...` (máx ~7 ações/zona) | `ChainingView` com medidor exato de 7 ações de hardware |
| Controle de brilho | `g7kbd dim <0..100> [-z zonas]` | `BrightnessView` (converte 0–100% brilho ↔ `dim 100..0`) |
| Ciclo Fn+F10 | `DIM_LEVELS` em `g7kbd-hotkeyd` | Editor de ciclo Fn+F10 em `BrightnessView` + PolicyKit |
| Persistência systemd | `/etc/g7kbd.conf` + `g7kbd.service` | `PersistenceView` (leitura/importação/gravação via PolicyKit) |
| Persistência em flash | `g7kbd set --save ...` | `PersistenceView` + modal obrigatório `FlashWarningDialog` |
| Slots individuais | `--slot 0x5B..0x61` (7 estados) | Seção de Slots de Energia em `PersistenceView` + `FlashWarningDialog` |
| Reset de hardware | `g7kbd reset` | Botão **Resetar Controlador** em `DiagnosticsView` |
| Protocolo bruto | `g7kbd raw <HEX...>` | Console **Raw** em `DiagnosticsView` com bloqueio de `0xFF` (Erase Flash) |
| Serviços Linux | `g7kbd`, `g7kbd-resume`, `g7kbd-hotkey` | `ServicesView` com consulta em tempo real e controle via PolicyKit |

## 3. Segurança e Elevação de Privilégios

- **Operações comuns RGB e consultas de status**: executadas com o usuário comum da sessão gráfica (graças à regra udev `uaccess` / `plugdev`).
- **Subprocessos sem shell**: todos os comandos utilizam `subprocess.run([...], shell=False)`.
- **PolicyKit (`pkexec`)**: a interface gráfica nunca roda como `root`. Alterações administrativas invocam `/usr/libexec/g7kbd-ui-pkexec-helper`, que valida estritamente cada argumento por allowlist e impede gravação de `--save`/`--slot`/`raw` no `/etc/g7kbd.conf`.
