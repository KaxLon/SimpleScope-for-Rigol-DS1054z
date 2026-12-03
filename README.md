# Rigol DS1054Z Live Scope (Fast & Lightweight)

A lightweight, zero-bloat real-time oscilloscope viewer and remote controller for the **Rigol DS1054Z** over LAN (TCP/IP port `5555`). 

Built in pure Python + PyGame with direct SCPI socket communication—no heavy NI-VISA drivers, no clunky GUI frameworks, just instant raw waveform rendering and keyboard control.

## Features
* **Real-time 60 FPS waveform rendering** directly from the scope's screen buffer (`1200` points).
* **Zero-driver LAN connection:** Talks raw SCPI over TCP/IP (`port 5555`).
* **Built-in IP Selector & Auto-Save:** Automatically saves your scope's IP address to `rigol_ip.txt` next to the script/executable. Press `I` anytime to change it.
* **Non-blocking Anti-Hang Protection:** Gracefully handles disconnects/timeouts without freezing the window and automatically reconnects when the scope comes back online.
* **Smart 50% Auto-Trigger (`T`):** Calculates the waveform's true midpoint from raw data and centers the trigger level automatically—regardless of `AC` or `DC` coupling.
* **Live 0V Ground & Trigger Indicators:** Visualizes channel offset (`0V` reference) and trigger level right on the grid.

---

## Quick Start (Windows `.exe`)
1. Connect your **Rigol DS1054Z** to your local network via Ethernet.
2. Find the scope's IP address on the unit: `Utility` -> `IO Setting` -> `LAN Conf.`
3. Download the latest `.exe` from the **[Releases](../../releases)** page and run it.
4. Enter your scope's IP address when prompted and press `ENTER`.

---

## Keyboard Controls

| Key | Action | SCPI Command |
| :--- | :--- | :--- |
| **`Up` / `Down`** | Step CH1 Vertical Scale (`V/div` in 1-2-5 sequence) | `:CHAN1:SCAL` |
| **`Left` / `Right`** | Step Horizontal Timebase (`s/div` in 1-2-5 sequence) | `:TIM:MAIN:SCAL` |
| **`D`** | Cycle CH1 Coupling (`DC` -> `AC` -> `GND`) | `:CHAN1:COUP` |
| **`Page Up` / `Page Down`** | Adjust Trigger Level (`±0.2 div`) | `:TRIG:EDG:LEV` |
| **`+` / `-` (Numpad)** | Adjust Trigger Level (`±0.2 div`) | `:TRIG:EDG:LEV` |
| **`T`** | Auto-center Trigger at **50%** of current waveform | `:TRIG:EDG:LEV` |
| **`Space`** | Toggle `RUN` / `STOP` | `:RUN` / `:STOP` |
| **`A`** | Auto-scale | `:AUT` |
| **`S`** | Single Trigger mode | `:SING` |
| **`F`** | Force Trigger | `:TFOR` |
| **`C`** | Clear display traces | `:CLE` |
| **`I`** | Open IP Address selector | *(Saves to `rigol_ip.txt`)* |
| **`ESC`** | Quit (or close IP popup) | — |

---

## Run from Source / Build `.exe`

### Prerequisites
* Python 3.10+
* `pygame`

```bash
pip install pygame
python live_skop_8.py
```

### Package as a standalone Windows `.exe`
```bash
pip install pyinstaller
pyinstaller --onefile --noconsole live_skop_8.py
```
The standalone executable will be generated in the `dist/` folder.

---

## License
Free to use, modify, and share for your electronics workbench!
