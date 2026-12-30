#!/usr/bin/env python3
"""Make colors.asm: python3 make_colors.py > colors.asm

A color is red, green and blue, from 0 to 3 each, for an RGB monitor."""

THEMES = [
    # paper, picked, soft and ink: these are all in HSCREEN 1, where ink is color 3
    # in HSCREEN 2, ink is color 15, and there are more: every other headline's paper, the
    # headlines, titles, small text, and the logo's lines and its diamonds from top to bottom
    ("Blue", "003 320 233 333", "002 333 330 133 233", "330 320 310 301 302 303"),
    ("Night", "000 320 023 222", "001 222 331 022 023", "330 320 310 301 302 303"),
    ("Paper", "333 300 003 000", "233 000 200 111 003", "320 310 300 301 202 103"),
    ("Green", "000 330 020 030", "010 131 330 020 020", "330 230 130 030 031 032"),
    ("Amber", "000 310 210 320", "100 320 331 210 210", "331 330 320 310 210 200"),
]


def color(rgb):
    """The GIME's bits are RGBRGB, the high ones first"""
    value = 0
    for shift, digit in zip((2, 1, 0), rgb):
        value |= (int(digit) >> 1) << (shift + 3) | (int(digit) & 1) << shift
    return "$%02X" % value


print("""* Made by make_colors.py. Each theme has HSCREEN 1's four colors, and then what is
* different in HSCREEN 2: its colors 3 to 15.

        EXPORT  _themes

        SECTION rodata
_themes EQU     *""")
for name, basic, more, logo in THEMES:
    paper, picked, soft, ink = basic.split()
    band, headline, title, small, lines = more.split()
    logo = logo.split()
    print("        FCB     " + ",".join(map(color, (paper, picked, soft, ink))) + "    " + name)
    rest = logo[:3] + [lines, band, headline, title, small, paper] + logo[3:] + [ink]
    print("        FCB     " + ",".join(map(color, rest)))
print("        ENDSECTION")
