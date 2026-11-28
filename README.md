# g7kbd-ui — Central Gráfica de Controle RGB para Teclados Dell G-Series no Linux

Aplicativo desktop nativo para Linux em **Qt 6 (PyQt6)** com integração visual para **KDE Plasma**, executável standalone/AppImage e empacotamento nativo para as principais distribuições (**Debian/Ubuntu**, **Fedora/RHEL/openSUSE**, **Arch/Manjaro**), construído sobre o projeto [`g7kbd`](https://github.com/ricardodeazambuja/g7kbd) para controlar visualmente todas as funcionalidades de iluminação RGB de 4 zonas dos notebooks Dell G-Series (Dell G7 7590, G5 5590 e modelos equipados com o controlador USB HID Alienware AW-ELC `187c:0550` / `187c:0551`).

Nenhum comando de terminal é necessário para o uso diário — mantendo 100% de compatibilidade com a ferramenta de linha de comando `g7kbd` original, serviços `systemd`, regras `udev` e o atalho `Fn+F10`.

---

## Principais Funcionalidades

- **Dashboard de Hardware**: estado da conexão USB/HID, versão do firmware, Platform ID, contagem de zonas, animações gravadas na flash, atalhos rápidos de efeitos/brilho e orientação de diagnóstico quando desconectado.
- **Visualizador Interativo de 4 Zonas**: representação em tempo real do teclado Dell (`Esquerda`, `Central`, `Direita` e `Numpad`), com seleção individual, multi-zona (`Ctrl+Clique`), `kb` (3 zonas principais) ou `all` (teclado completo) e prévia animada fiel aos efeitos e ao brilho.
- **Seletor Completo de Cores**: superfície visual HSV 2D, controle de intensidade, entrada hexadecimal `#RRGGBB`, campos numéricos `R/G/B`, paleta de cores nomeadas do `g7kbd` e histórico persistente de cores recentes.
- **Todos os Efeitos Documentados do `g7kbd`**:
  - `Solid / Color`, `Pulse`, `Morph`, `Breathe`, `Spectrum`, `Rainbow` e `Off` — exibindo dinamicamente apenas os parâmetros suportados por cada efeito.
- **Temporização e Velocidade**: sliders sincronizados a campos numéricos para **Período (`ms`)**, **Velocidade de Transição (`tempo`)** e valores padrão globais (`--period` / `--tempo`).
- **Construtor de Animações Encadeadas (`+`)**: criação visual de sequências em loop por zona (adicionar, editar, reordenar e remover etapas), respeitando o limite real de **7 ações internas de hardware por zona** do controlador AW-ELC.
- **Controle de Brilho e Atalho `Fn+F10`**: escala intuitiva de **0% a 100% de brilho** mapeada automaticamente para a semântica `g7kbd dim` (`dim 0` = brilho máximo, `dim 100` = desligado), escopo por zona e editor visual das etapas do ciclo `Fn+F10` (`g7kbd-hotkeyd`).
- **Sistema de Presets (JSON)**: presets de fábrica inclusos + criação, edição, renomeação, exclusão, importação e exportação de presets personalizados em `~/.config/g7kbd-ui/presets.json`.
- **Três Níveis de Persistência + 7 Slots de Energia**:
  1. **Temporária (Volátil — `0xFFFF`)**: aplicação instantânea sem root e sem desgaste de flash.
  2. **Systemd (`/etc/g7kbd.conf`)**: leitura, importação para o editor e gravação autenticada via **PolicyKit (`pkexec`)** para aplicar no boot e após suspensão.
  3. **Memória Flash do Controlador (`--save` e `--slot`)**: gravação explícita protegida por confirmação de desgaste de flash, incluindo configuração individual dos 7 slots (`AC Sleep 0x5B`, `AC Charged 0x5C`, `AC Charging 0x5D`, `DC Sleep 0x5E`, `DC On 0x5F`, `DC Low 0x60` e `Post Boot 0x61`).
- **Serviços Linux, Diagnóstico e Console Raw**: monitoramento e controle via PolicyKit de `g7kbd.service`, `g7kbd-resume.service` e `g7kbd-hotkey.service`, seleção manual de `/dev/hidrawN`, comando `reset`, modos `-v` / `--dry-run` / `--dev-mock`, envio seguro de pacotes hexadecimais `raw` (com bloqueio contra `0xFF` Erase Flash) e console completo de logs.

---

## Meu notebook é compatível?

Execute no terminal:

```bash
lsusb | grep 187c
```

Se aparecer `187c:0550` (ou `187c:0551`) `Alienware Corporation LED controller`, seu notebook possui o controlador RGB de 4 zonas suportado. Modelos com iluminação simples de cor única não utilizam esse controlador USB.

---

## Instalação e Executáveis Multi-Distro

O `g7kbd-ui` pode ser usado tanto como **executável portátil autocontido** (sem instalar Python ou PyQt6 no sistema) quanto como **pacote nativo** nas principais distribuições Linux:

### 1. Executável Standalone ou AppImage (Qualquer Distro Linux)

Roda diretamente em qualquer distribuição Linux moderna (`x86_64`) com Python, PyQt6 e `g7kbd` já embutidos no binário:

```bash
# Gerar o executável ELF único e o AppImage portátil:
./scripts/build-binary.sh
./scripts/build-appimage.sh

# Executar diretamente (sem precisar instalar PyQt6 no sistema):
./dist/g7kbd-ui-linux-x86_64
# ou via AppImage:
./dist/G7_RGB_Command_Center-1.0.0-x86_64.AppImage
```

> **Nota sobre permissões USB**: para controlar o teclado sem `root` em um sistema onde o `g7kbd` ainda não foi instalado, instale o pacote da sua distro ou o **Tarball Universal** abaixo para configurar a regra `udev` (`187c:0550`/`187c:0551`).

### 2. Tarball Universal Multi-Distro (`.tar.gz` — Gentoo, Void, Slackware, Solus, etc.)

Inclui o executável standalone compilado + `g7kbd` + regras `udev`/`hwdb` + serviços `systemd` + PolicyKit, sem depender de pacotes Python/Qt da distribuição:

```bash
./scripts/build-tarball.sh
tar -xzf dist/g7kbd-ui-1.0.0-linux-x86_64.tar.gz
sudo ./g7kbd-ui-1.0.0-linux-x86_64/install.sh
```

### 3. Debian 13 (Trixie), Ubuntu, Linux Mint, Pop!_OS (`.deb`)

```bash
./scripts/build-deb.sh
sudo apt install ./dist/g7kbd-ui_1.0.0-1_all.deb
```

### 4. Fedora, RHEL, Rocky, AlmaLinux e openSUSE (`.rpm`)

```bash
# Requer rpm-build (Fedora: sudo dnf install rpm-build | Debian: sudo apt install rpm)
./scripts/build-rpm.sh

# Fedora / RHEL / Rocky / AlmaLinux:
sudo dnf install ./dist/g7kbd-ui-1.0.0-1*.noarch.rpm

# openSUSE Tumbleweed / Leap:
sudo zypper install ./dist/g7kbd-ui-1.0.0-1*.noarch.rpm
```

### 5. Arch Linux, Manjaro, EndeavourOS, CachyOS (`PKGBUILD` / Pacman)

```bash
./scripts/build-arch.sh
sudo pacman -U ./dist/g7kbd-ui-1.0.0-1-any.pkg.tar.*
```

### 6. Gerar Todos os Pacotes e Executáveis de Uma Vez

```bash
./scripts/build-all.sh
```

*(O repositório também inclui pipeline GitHub Actions em [`.github/workflows/build-packages.yml`](.github/workflows/build-packages.yml) que compila automaticamente o binário standalone, AppImage, `.tar.gz`, `.deb`, `.rpm` em container Fedora e `.pkg.tar.zst` em container Arch Linux.)*

### 7. Instalação Direta a Partir do Código-Fonte (`install.sh`)

```bash
# Debian/Ubuntu: sudo apt install python3 python3-pyqt6 python3-pyqt6.qtsvg pkexec
# Fedora:        sudo dnf install python3 python3-pyqt6 polkit
# Arch Linux:    sudo pacman -S python python-pyqt6 qt6-svg polkit
sudo ./install.sh
```

- Para instalar apenas a CLI sem a interface gráfica: `sudo ./install.sh --cli-only`
- Para desinstalar tudo (preservando `/etc/g7kbd.conf`): `sudo ./uninstall.sh`

---

## Como Executar

Após instalar, abra **G7 RGB Command Center** pelo lançador de aplicativos do KDE Plasma ou execute:

```bash
g7kbd-ui
```

### Executar diretamente do repositório (sem instalar)

```bash
./g7kbd-ui
```

### Modo de Desenvolvimento / Simulação (sem hardware físico conectado)

Para testar e explorar toda a interface gráfica em qualquer computador sem o controlador físico conectado (valida e gera os pacotes HID reais usando `g7kbd --dry-run -v`, sinalizando claramente o estado simulado):

```bash
./g7kbd-ui --dev-mock
```

Outras flags suportadas pela interface:

```bash
./g7kbd-ui -v                    # inicia com modo verbose ativo
./g7kbd-ui --dry-run             # inicia em modo dry-run
./g7kbd-ui -d /dev/hidraw4       # seleciona manualmente o nó hidraw
```

---

## Uso Rápido via CLI (`g7kbd` preservado integralmente)

Todas as funcionalidades originais de linha de comando permanecem disponíveis:

```bash
g7kbd red                        # teclado inteiro vermelho
g7kbd ff6600                     # teclado inteiro laranja
g7kbd red green blue white       # uma cor por zona: left, middle, right, numpad
g7kbd numpad=pulse:red kb=white  # numpad pulsando vermelho e teclado branco
g7kbd rainbow                    # onda arco-íris
g7kbd dim 50                     # brilho em 50% (0 = máximo, 100 = desligado)
g7kbd off                        # apaga tudo
g7kbd status                     # firmware, platform id e contagem de zonas
```

---

## Testes Automatizados

O projeto inclui suíte de testes cobrindo geração de argumentos CLI, equivalência com `g7kbd.py`, seleção de zonas, encadeamento e limite de 7 ações, presets JSON, classificação de erros, segurança do helper PolicyKit e testes PyQt6 em modo offscreen:

```bash
QT_QPA_PLATFORM=offscreen pytest -v
```

---

## Limitações Conhecidas do Hardware (AW-ELC)

- **Estado somente-escrita no controlador**: o protocolo AW-ELC ("AlienFX API v5") não oferece comando para ler de volta a cor ou o nível de brilho atualmente em exibição. A interface rastreia o estado aplicado na sessão atual e lê a configuração persistente de `/etc/g7kbd.conf`.
- **Limite de ~7 ações por zona**: animações compostas (`Spectrum` e `Rainbow` já utilizam 7 ações `morph` internas; `Morph` e `Breathe` utilizam 2 ações; `Solid`, `Pulse` e `Off` utilizam 1 ação). O construtor de sequências calcula e bloqueia excessos automaticamente.
- **Ciclos limitados da memória flash (`--save` / `--slot`)**: a gravação direta na flash interna do controlador permite iluminação na BIOS e sem serviços no SO, mas possui vida útil limitada de escritas. Prefira a persistência via `systemd` (`/etc/g7kbd.conf`) para alterações frequentes.
- **Cadência de pacotes USB**: o controlador exige intervalos (~60 ms por pacote e ~1 s ao finalizar/salvar animações); por isso, gravações `--save` levam cerca de 6 segundos e são executadas de forma assíncrona em segundo plano.

---

## Documentação Adicional

- [docs/ui-architecture.md](docs/ui-architecture.md) — Arquitetura modular do `g7kbd-ui`, segurança PolicyKit e matriz completa de funcionalidades.
- [docs/advanced.md](docs/advanced.md) — Gramática completa da CLI `g7kbd`, chaining, slots flash, API Python e detalhes de udev/Fn+F10.
- [docs/protocol.md](docs/protocol.md) — Referência em nível de bytes do protocolo AW-ELC ("AlienFX API v5").
- [docs/findings.md](docs/findings.md) — Notas originais de engenharia reversa em hardware Dell G7 7590.

---

## Licença e Créditos

Distribuído sob a licença **[GNU Affero General Public License v3.0 or later (AGPL-3.0-or-later)](LICENSE)**.

- **Projeto original [`g7kbd`](https://github.com/ricardodeazambuja/g7kbd)**: Copyright (C) 2026 **Ricardo de Azambuja**.
- **Interface gráfica [`g7kbd-ui`](https://github.com/viniciusbeckerbernardini/g7kbd-ui)**: Copyright (C) 2026 **Vinícius Becker Bernardini**.

### Agradecimentos do projeto original

- **[OpenRGB](https://gitlab.com/CalcProgrammer1/OpenRGB)** (`AlienwareController`, GPL-2.0) — documentação aberta do conjunto de comandos e temporizações AW-ELC.
- **[Dell-G-Series-Controller](https://github.com/cemkaya-mpi/Dell-G-Series-Controller)** por cemkaya-mpi — mapeamento dos slots de estado de energia em flash.
- **[alienfx-tools](https://github.com/T-Troll/alienfx-tools)** por T-Troll — documentação da família de protocolo "APIv5" e layouts de zonas.
