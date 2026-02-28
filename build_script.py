"""
build_script.py - Automated PyInstaller build for CatanSim
Builds a standalone Windows .exe with no external assets needed.
"""
import subprocess
import sys
import os


def build():
    print("=" * 50)
    print("  CatanSim Build Script")
    print("=" * 50)

    # Check PyInstaller
    try:
        import PyInstaller
        print(f"[OK] PyInstaller {PyInstaller.__version__} found")
    except ImportError:
        print("[!] PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])

    # Check pygame
    try:
        import pygame
        print(f"[OK] Pygame {pygame.ver} found")
    except ImportError:
        print("[!] Pygame not found. Installing...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pygame'])

    # Build paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    main_path = os.path.join(script_dir, 'main.py')

    if not os.path.exists(main_path):
        print(f"[ERROR] main.py not found at {main_path}")
        sys.exit(1)

    print("\n[*] Starting PyInstaller build...")
    print("    - Mode: --onefile (single executable)")
    print("    - Console: --noconsole (hidden)")
    print("    - Name: CatanSim")

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--onefile',
        '--noconsole',
        '--name', 'CatanSim',
        '--clean',
        '--add-data', f'{os.path.join(script_dir, "board.py")}{os.pathsep}.',
        '--add-data', f'{os.path.join(script_dir, "player.py")}{os.pathsep}.',
        '--add-data', f'{os.path.join(script_dir, "ai_agent.py")}{os.pathsep}.',
        '--add-data', f'{os.path.join(script_dir, "ui_renderer.py")}{os.pathsep}.',
        '--hidden-import', 'pygame',
        '--distpath', os.path.join(script_dir, 'dist'),
        '--workpath', os.path.join(script_dir, 'build'),
        '--specpath', script_dir,
        main_path,
    ]

    try:
        result = subprocess.run(cmd, cwd=script_dir, check=True,
                                capture_output=False)
        print("\n" + "=" * 50)
        print("  BUILD SUCCESSFUL!")
        print(f"  Output: dist/CatanSim.exe")
        print("=" * 50)
    except subprocess.CalledProcessError as e:
        print(f"\n[ERROR] Build failed with code {e.returncode}")
        sys.exit(1)


if __name__ == '__main__':
    build()
