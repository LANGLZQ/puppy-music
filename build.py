#!/usr/bin/env python3
import subprocess, sys
cmd = [sys.executable, "-m", "PyInstaller", "--onefile", "--windowed",
       "--name", "puppy-music", "--collect-all", "musiccore", "puppy_music.py"]
print("Running:", " ".join(cmd))
raise SystemExit(subprocess.call(cmd))
