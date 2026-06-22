# -*- coding: utf-8 -*-
"""LoveFlow Logo — LoveFlow-Code 文字 + 心形图案"""

import os

PINK = "\033[38;5;205m"
ITALIC = "\033[3m"
RESET = "\033[0m"

# LoveFlow-Code 文字 (4行，ascii_new_roman 字体)
_TEXT = [
    " __,  ____,__  _,____,____,__,  ____, _   _,       ____,____, ____,____,",
    "(-|  (-/  (-\\  /(-|_,(-|_,(-|  (-/  \\(-|  |  ____,(-/  (-/  \\(-|  (-|_, ",
    " _|__,_\\__/,_\\/  _|__,_|   _|__,_\\__/,_|/\\|,(      _\\__,_\\__/,_|__/_|__,",
    "(    (     (    (    (    (    (     (            (    (     (    (       ",
]

# 从 LoveFlow.txt 等比缩放心形 (10行×24列)
_HEART = [
    "    ░▒▒▒▒▒▓▒░  ▒▒▒▒▒▓▓▒",
    "  ░▒▒░     ░▒▒▒░     ░░▒▒",
    " ░▓░           ░       ░▒",
    " ▒▓      ▒▒   ▒▒░▒░     ▓",
    " ░▓▒   ▒▒░   ▒▒   ▒▒░  ▒▒",
    "  ░▓▒  ░▒▒░ ░▓░  ▒▒░  ▒▒░",
    "    ░▒▒░ ░░ ▒░  ░░  ░▒▒▒",
    "      ░▒▒░        ░▒▒░",
    "        ░▒▒░   ░▒▒▒▒",
    "           ░▒▒▒▒░",
]

# 组合：文字在左，心形在右，顶部对齐
_LOGO_LINES = []
for i in range(10):
    text = _TEXT[i] if i < len(_TEXT) else ""
    heart = _HEART[i]
    text = text.ljust(70)
    _LOGO_LINES.append(text + "  " + heart)

LOGO_TEXT = "\n".join(_LOGO_LINES)


def _pink_italic(s):
    if not os.isatty(1):
        return s
    return ITALIC + PINK + s + RESET


LOGO = _pink_italic(LOGO_TEXT)
