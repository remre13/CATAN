# Catan Simulator & AI Sandbox

![Gameplay Screenshot](screenshot.png)

This is a 2D Catan simulator I built entirely in Python. While it is a fully playable game, I primarily designed it as a sandbox to test out heuristic-based AI decision-making and graph theory concepts. 
When planning the board architecture, I quickly realized that a standard grid wouldn't work well for Catan. Instead, I modeled the board as a mathematical graph where intersections are nodes and paths are edges. This approach made it much easier to enforce strict building distance rules and allowed me to use a Depth-First Search (DFS) algorithm to dynamically calculate the Longest Road.
The game includes three AI opponents driven by a custom state machine. I didn't want them making random moves, so I wrote heuristics that allow them to evaluate initial placements based on probability dots and resource diversity. They also have specific logic for domestic trading, managing their build queues, and deciding who to target with the Robber when a 7 is rolled.
One of my main goals was to avoid the classic "missing asset" errors that happen when sharing Python games. To solve this, the game uses zero external image files. Every single visual element—from the pointy-top hexes to the resource icons and UI dashboard—is drawn programmatically using Pygame geometry. 
Because everything is generated through code, compiling the game is incredibly straightforward. I've included a build script that uses PyInstaller to package the entire engine into a single, standalone Windows `.exe` file without worrying about hidden asset paths.

### Repository Structure
* `main.py`: Handles the core game loop and the main state machine (turn phases, robber, etc.).
* `board.py`: Contains the graph logic, coordinate math, and resource generation.
* `ai_agent.py`: The evaluation engines and decision-making logic for the AI opponents.
* `player.py`: Manages individual player inventories, development cards, and victory points.
* `ui_renderer.py`: All Pygame procedural rendering and UI interaction.
* `build_script.py`: The automated PyInstaller pipeline to create the executable.

### How to Run

You'll need Python 3.10 or newer.

1. Clone the repo and install the dependencies:
   `pip install -r requirements.txt`
2. Start the game:
   `python main.py`

### Building the Executable

If you want to compile the game into a standalone `.exe` file to play without Python installed, just run:
`python build_script.py`

The compiled file will appear in a newly created `/dist` folder as `CatanSim.exe`. Feel free to open a PR if you want to tweak the AI trading logic or improve the Pygame rendering!
