#!/usr/bin/env python3
"""
mono_svg.py — keeps the 3D graph in a single colour family (teal).

The graph's language pie chart always uses GitHub's language colours and has
no setting to change them. This script maps each of those colours onto a
distinct shade of teal, in order of appearance, alternating dark and light
so neighbouring slices stay easy to tell apart.
Colours that already belong to the palette in profile-3d-settings.json are
left untouched.

Usage: python3 scripts/mono_svg.py profile-3d-contrib/profile-mono.svg
"""
import json
import os
import re
import sys

# Teal shades for the language slices, alternating dark / light
SHADES = ["#0f5c54", "#2dd4bf", "#0f766e", "#99f6e4", "#134e4a", "#5eead4", "#14b8a6", "#ccfbf1"]
SETTINGS = os.path.join(os.path.dirname(__file__), "..", "profile-3d-settings.json")


def palette_colours():
    keep = {"#ffffff", "#000000"}
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            text = f.read()
        keep |= {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}", text)}
    except OSError:
        pass
    return keep


def convert(text, keep):
    assigned = {}

    def repl(m):
        colour = m.group(0).lower()
        if len(colour) == 4:
            colour = "#" + "".join(c * 2 for c in colour[1:])
        if colour in keep:
            return m.group(0)
        if colour not in assigned:
            assigned[colour] = SHADES[len(assigned) % len(SHADES)]
        return assigned[colour]

    # hex colours only; skip url(#id) references
    return re.sub(r"(?<!url\()#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-zA-Z_])", repl, text)


if __name__ == "__main__":
    keep = palette_colours()
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as f:
            data = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(convert(data, keep))
        print(f"teal palette applied: {path}")
