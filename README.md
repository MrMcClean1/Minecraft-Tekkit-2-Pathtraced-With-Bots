# Tekkit 2 v1.2.6 (Path Traced + Distant Horizons + AI Bots)

Tekkit 2 v1.2.6 (MC 1.12.2) with Vulkan Hardware Path Tracing, Distant Horizons, AI Companion Bots, reversible Forge J8 / Cleanroom J25 toggle, and 1-click client & server installer.

![Tekkit 2 v1.2.6 rendered with Vulkan Hardware Path Tracing + Distant Horizons (0.76 ms GPU)](screenshots/tekkit2_pathtraced.png)

## Features

- **Real-Time Vulkan Hardware Path Tracing:** Native hardware ray tracing (with NVIDIA SER, ReSTIR-GI, 5-pass SVGF denoising, ACES filmic tonemapping, dynamic torches/lanterns, and full modded block/texture support).
- **Distant Horizons Pre-Tuned for Path Tracing:** Automatically installs Distant Horizons (`3.3.3 / 3.5.0 (LGPL-3.0)`) with PT-tuned configs (`lodChunkRenderDistanceRadius = 128`, double-cloud prevention, seamless fog/depth handoff, silenced memory/compat warning spam, and server-side LOD streaming).
- **AI Companion Bots:** Includes MrMcClean's multiplayer-compatible AI Companion Bots with optional local Ollama LLM support and `/bot spectate`.
- **Quality of Life & Controls:** Alpha 1.0.16 over-the-shoulder F5 camera (`F8`), responsive Path Tracer options UI (`Options -> Path Tracer...`), audio ON by default on first boot, and 100% multiplayer compatibility.
- **1-Click Client & Dedicated Server Installer:** Downloads official upstream modpack files directly from official CDNs and sets up either a MultiMC/Prism Launcher client instance or a ready-to-run dedicated server.

## Requirements

- **OS:** Windows 10/11 (64-bit) or Linux/macOS (via `python3 install.py`)
- **Launcher (Client):** [MultiMC](https://multimc.org/) or [Prism Launcher](https://prismlauncher.org/)
- **Java:** Java 8 (default) or Java 25 (optional Cleanroom toggle)
- **Python:** Python 3.10+ (for running `install.py`)
- **GPU:** Vulkan Ray Tracing capable GPU recommended (NVIDIA RTX 20/30/40/50 series or AMD RX 6000/7000/9000 series)
- **RAM:** `6144 MB` allocated to Minecraft by default

## 1-Click Installation

### Client (MultiMC / Prism Launcher)

1. Download or clone this repository:
   ```powershell
   git clone https://github.com/MrMcClean1/Minecraft-Tekkit-2-Pathtraced-With-Bots.git
   cd Minecraft-Tekkit-2-Pathtraced-With-Bots
   ```
2. Double-click **`install.bat`** (or run `powershell -ExecutionPolicy Bypass -File install.ps1`).
3. Follow the prompt (auto-detects MultiMC or Prism Launcher, or pass `-LauncherDir "C:\Path\To\MultiMC"`).
4. Open MultiMC / Prism Launcher and launch **`Tekkit 2 v1.2.6 (Path Traced + Distant Horizons + AI Bots)`**!

### Dedicated Multiplayer Server

Build a 100% multiplayer-compatible dedicated server folder (with client-only mods stripped and server-side Distant Horizons LOD streaming enabled):

```powershell
python install.py --server "C:\MinecraftServers\Tekkit2-PT"
```

Or on Windows:
```powershell
.\install.bat -Mode server -ServerDir "C:\MinecraftServers\Tekkit2-PT"
```

## Optional: Switch Between Forge (Java 8) and Cleanroom (Java 25)

This pack defaults to **Minecraft Forge 14.23.5.2860 (Java 8)** for maximum mod compatibility, and includes [toggle_runtime.py](toggle_runtime.py) so you can switch back and forth cleanly without touching your saves:

```powershell
# Check current runtime mode
python toggle_runtime.py --status --instance Tekkit2-PT

# Switch to Cleanroom Java 25 (requires Cleanroom 0.7.14-alpha patches in MultiMC)
python toggle_runtime.py --instance Tekkit2-PT --mode cleanroom25

# Switch back to default Forge Java 8
python toggle_runtime.py --instance Tekkit2-PT --mode forge8
```

## In-Game Controls

- **`F6`**: Toggle Vulkan Path Tracing ON / OFF live
- **`F8`**: Cycle F5 camera style (Shoulder Right / Shoulder Left / Behind-the-Back)
- **`Options -> Path Tracer...`** (or Pause Menu -> `Path Tracer...`): Adjust bounces, reflections, render scale, Distant Horizons blend, sky/weather effects, and dimension presets

## Source Code & Licensing

- Full Path Tracer & Bots source code is maintained in [Minecraft-Tekkit-SMP-Pathtraced-With-Bots](https://github.com/MrMcClean1/Minecraft-Tekkit-SMP-Pathtraced-With-Bots) and [mc-vk-pathtracer-core](https://github.com/MrMcClean1/mc-vk-pathtracer-core).
- All original code, configs, and installers in this repository are licensed under the **MIT License** (see [LICENSE](LICENSE)). Free to use, modify, and share with credit to **MrMcClean**.
- Upstream modpack and third-party mod attributions are documented in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
