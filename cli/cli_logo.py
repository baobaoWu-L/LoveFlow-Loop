# -*- coding: utf-8 -*-
"""
LoveFlow ASCII Logo — runtime load from images/LoveFlow.txt
CLI: pink ANSI output. Desktop: PNG.
"""

import os
from pathlib import Path

PINK = "\033[38;5;205m"
RESET = "\033[0m"

_LOGO_PATH = Path(__file__).resolve().parent.parent / "images" / "LoveFlow.txt"


def _load():
    if _LOGO_PATH.exists():
        return _LOGO_PATH.read_text(encoding="utf-8").rstrip("\n")
    return "LoveFlow Loop 2.0"


def _pink(text):
    if not os.isatty(1):
        return text
    return PINK + text + RESET


LOGO_RAW = _load()
LOGO = _pink(LOGO_RAW)
LOGO_TINY = LOGO
LOGO_MINI = LOGO
