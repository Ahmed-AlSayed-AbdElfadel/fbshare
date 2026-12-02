# Runs first for every entry point, before any module can import pyautogui (see dpi.py).
from . import dpi
dpi.set_per_monitor()
