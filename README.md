<div align="center">

# CANDLE TO BURNING CITY

### A 10-second procedural ASCII fire sequence — rendered entirely in your terminal.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Rendering](https://img.shields.io/badge/Rendering-ANSI%20True%20Color-FF6B1A)](#how-it-works)
[![Dependencies](https://img.shields.io/badge/Dependencies-Standard%20Library-2E8B57)](#requirements)
[![Animation](https://img.shields.io/badge/Animation-10%20Seconds-8B0000)](#the-sequence)

**One candle. One falling flame. An entire city on fire.**

[▶ Watch the Instagram Reel](https://www.instagram.com/reel/DgNyK4GMbRu/)

Created by **Mayank Chawdhari AKA BOSS294**

</div>

---

## Overview

**Candle to Burning City** is a short-form generative-art experiment built in Python. It transforms a quiet night scene into a city-wide inferno through a sequence drawn entirely with terminal characters and ANSI true-colour escape codes.

A large candle flickers on a ledge above a night-time skyline. It begins to lean, falls, and sends its flame into the scene below. Fire travels across the city; building windows glow, smoke and embers rise, structures begin to collapse, and the animation culminates in a dense wall of fire.

There are **no pre-rendered frames, image assets, video clips, or third-party graphics libraries**. The picture is assembled and animated at runtime using characters, colour, procedural geometry, and particle-like effects.

> The screen contains no slogan or caption. The animation does the talking.

## Watch the Reel

The project was created to be recorded directly from a desktop terminal and shared as a short-form video.

**[Watch the 10-second Instagram Reel →](https://www.instagram.com/reel/DgNyK4GMbRu/)**

GitHub sanitizes README HTML and does not run Instagram's JavaScript embed script. The link above is therefore the reliable way to view the Reel from this page. To embed it on a separate website, use Instagram's Embed option or the minimal snippet below:

```html
<blockquote
  class="instagram-media"
  data-instgrm-permalink="https://www.instagram.com/reel/DgNyK4GMbRu/"
  data-instgrm-version="14">
</blockquote>
<script async src="https://www.instagram.com/embed.js"></script>
```

## The Sequence

The animation is designed around a fast, approximately 10-second visual progression.

| Time | Scene | What happens |
|---|---|---|
| 0–1.9 s | The candle | A candle burns in front of a quiet night skyline. Its flame flickers and the surrounding scene catches its warm light. |
| 1.9–3.0 s | The fall | The candle tips over. Its flame weakens and moves toward the ledge as wax and sparks scatter. |
| 3.0–5.5 s | Ignition | The flame hits the scene. A burst of embers appears and fire begins spreading across the ground and buildings. |
| 5.5–8.5 s | The city burns | Rooftops ignite, windows flare, smoke rises, and some structures begin to crumble. The sky and environment glow with reflected firelight. |
| 8.5–10 s | The inferno | The skyline is overtaken by the growing fire, building toward a full-screen wall of animated heat and flame. |

At the 10-second mark, the scene reaches its final burning state and continues animating until you quit or replay it. This makes it possible to capture the sequence from its beginning and keep recording the final frame for as long as needed.

## Features

- **Character-only visuals** — the candle, skyline, windows, fire, smoke, sparks, embers, wax, and debris are represented with terminal characters.
- **ANSI 24-bit colour** — precomputed colour ramps produce deep reds, orange, gold, white-hot highlights, night tones, and smoke shades.
- **Procedural candle and flame** — the candle is built from character geometry, with a flickering flame, melting details, and falling droplets.
- **Layered city skyline** — two building layers create depth through varied silhouettes, walls, rooftops, windows, antennas, and beacons.
- **Spreading fire field** — a character-based heat grid evolves frame by frame to give the fire its rising, changing texture.
- **Atmospheric particles** — embers, smoke, sparks, wax drops, and collapse debris move through the scene.
- **Ignition and collapse sequence** — individual buildings ignite at different times, glow, smoke, and progressively break down.
- **Dynamic lighting** — per-row background colour, candle glow, skyline illumination, and ignition flashes help the scene change from night to inferno.
- **Full-screen terminal mode** — attempts to enter a full-screen or maximized terminal view, with a windowed option available.
- **Live terminal resizing** — recreates the scene when the terminal dimensions change.
- **No third-party dependencies** — uses Python's standard library only.

## Requirements

- Python **3.10 or newer**
- A real terminal session, such as **Windows Terminal**, PowerShell, or a compatible POSIX terminal
- ANSI escape-sequence support
- A terminal that supports **24-bit / true-colour output** for the intended colour palette

No `pip install` step is required. The script uses only modules from Python's standard library.

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/<your-github-username>/candle-to-burning-city.git
cd candle-to-burning-city
```

Replace `<your-github-username>` with the GitHub account that hosts the repository.

### 2. Run the animation

**Windows:**

```powershell
py let_the_world_burn.py
```

**macOS / Linux:**

```bash
python3 let_the_world_burn.py
```

The script attempts to switch to a full-screen or maximized terminal view automatically. On Windows Terminal, it sends an F11 shortcut as a best-effort full-screen request.

### 3. Run in windowed mode

To prevent the script from changing the terminal window state:

```bash
py let_the_world_burn.py --windowed
```

On macOS / Linux:

```bash
python3 let_the_world_burn.py --windowed
```

## Controls

| Key | Action |
|---|---|
| `Q` | Quit the animation |
| `Esc` | Quit the animation |
| `R` | Replay the sequence from the beginning |
| `Ctrl+C` | Interrupt the program |

## Recording Setup

For the intended reel-style presentation:

1. Open **Windows Terminal** or another compatible terminal and use a dark terminal theme.
2. Maximize the terminal or run the script in full-screen mode.
3. Choose a monospaced font such as Cascadia Mono or Consolas. Adjust the font size so the candle and skyline fit comfortably on screen.
4. Keep the terminal focused and start your screen or phone recording before launching the script.
5. Run `py let_the_world_burn.py` and capture the first 10 seconds. The final inferno continues animating after the sequence reaches its endpoint.
6. Add any soundtrack during video editing; this project does not play or bundle audio.

**Composition tip:** Avoid cropping the sides of the terminal. The skyline is designed as a wide scene, so keep the full terminal visible whenever possible.

## How It Works

The renderer builds each frame as a two-dimensional character canvas. A parallel colour-index buffer stores the foreground colour for each visible character. The buffers are converted into ANSI output and written directly to the terminal.

### 1. Procedural scene construction

The scene dimensions are read from the terminal. Candle proportions, building heights, skyline layers, windows, rooftop details, and the ground are generated relative to those dimensions.

### 2. Time-driven animation

A single elapsed-time value controls the major events: candle flicker, the tipping motion, flame reduction, ignition, fire spread, building ignition, and collapse. This keeps the sequence tied to its intended timeline rather than to a fixed number of rendered frames.

### 3. Heat propagation

A two-dimensional heat field is updated continuously. Values rise from the ignition area, diffuse between neighbouring cells, and decay over time. The resulting intensity is mapped to a character ramp, so the shape and density of the fire change as it moves.

### 4. Colour mapping

Colour ramps are interpolated and registered before the animation begins. Each character references a prebuilt ANSI foreground-colour sequence. The renderer also applies background colours per row to create the changing glow of the sky, city, and ground.

### 5. Particles and atmosphere

Small state arrays represent moving embers, smoke, wax droplets, and debris. Their positions, velocities, and remaining lifetimes are updated every frame. Their characters and colours change with their age and intensity.

### 6. Terminal presentation

The program enables ANSI processing on supported Windows consoles, enters the alternate screen buffer, hides the cursor, disables line wrapping, and redraws the scene in place. It restores the terminal state when the animation exits.

## Project Structure

```text
candle-to-burning-city/
├── let_the_world_burn.py   # Main animation and terminal renderer
└── README.md               # Project documentation
```

The project is intentionally self-contained. The animation does not require image, video, font, or configuration assets.

## Terminal Compatibility Notes

The best visual result requires a terminal that supports ANSI escape sequences and 24-bit foreground and background colours. Modern Windows Terminal is recommended on Windows.

If the animation looks monochrome, displays escape codes as text, or leaves the terminal in an unusual state:

- Run it in a modern terminal rather than an IDE output panel.
- Confirm that the terminal supports ANSI and true-colour sequences.
- Try `--windowed` if the automatic full-screen request conflicts with your terminal setup.
- Resize the terminal to a comfortable landscape layout before starting the recording.

The animation is designed for a generous terminal canvas. A larger window and a suitable monospaced font generally provide a better composition. Actual frame rate depends on terminal rendering speed, terminal dimensions, and system performance.

## Customization

The main settings are defined near the top of `let_the_world_burn.py`:

- `DURATION` — length of the designed sequence before it reaches its final state.
- `TARGET_FPS` — target frame rate for the render loop.
- Colour-ramp definitions — the heat, wax, skyline, ground, and smoke palettes.
- `FIRE_G` and `WAXG` — character ramps used to represent fire intensity and candle shading.

The scene geometry and animation behaviour are contained in the `Scene` class. Adjust these values carefully; timing, particle density, and terminal dimensions all influence performance and visual balance.

## Why This Project?

This project explores how far a terminal can be pushed as a visual medium. Instead of treating the console as a place to print logs, it uses the terminal as a live character canvas — with colour, procedural structure, motion, atmosphere, and a carefully timed sequence.

It is also a small creative-coding experiment in doing more with less: no graphics engine, no asset pipeline, and no external rendering package. Just Python, characters, colour codes, and a terminal window.

## Support and Share

If you enjoy the experiment:

- ⭐ **Star the repository** to support the project.
- 🍴 **Fork it** and experiment with your own terminal-based scenes.
- 🐛 **Open an issue** to report a rendering problem or suggest an improvement.
- 🔁 **Share the Reel** with someone who enjoys Python, generative art, or creative coding.

When sharing, please link back to this repository so others can explore how the animation is made.

## Author

**Mayank Chawdhari AKA BOSS294**  
GitHub: [@BOSS294](https://github.com/BOSS294)  
Instagram Reel: [Candle to Burning City](https://www.instagram.com/reel/DgNyK4GMbRu/)

---

## License

No license has been added to this repository yet. Until a license is included, the source remains under its default copyright protection; public visibility on GitHub does not, by itself, grant permission to reuse, redistribute, or modify it. Add a `LICENSE` file before explicitly permitting community reuse.

---

<div align="center">

**Built character by character. Lit by code.**

*Python · Procedural ASCII Art · ANSI True Colour · Creative Coding*

</div>
