#!/usr/bin/env python3
"""Make a static single-weight font from a variable font, with its own family name.
Edits imports a variable font as one style (no weight axis), so every weight a style uses
needs a static instance.

Usage: uvx --from fonttools python scripts/font_static.py VARIABLE.ttf WEIGHT "Family Name" PostScriptName OUT.ttf
e.g.   ... CabinetGrotesk-Variable.ttf 800 "Cabinet Grotesk ExtraBold" CabinetGrotesk-ExtraBold CabinetGrotesk-ExtraBold.ttf
"""
import sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
src, wght, family, ps, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
f = instantiateVariableFont(TTFont(src), {"wght": wght})
n = f["name"]
for rec in list(n.names):
    if rec.nameID in (1, 2, 3, 4, 6, 16, 17, 21, 22, 25):
        n.removeNames(nameID=rec.nameID)
for pid, eid, lid in ((3, 1, 0x409), (1, 0, 0)):
    n.setName(family, 1, pid, eid, lid); n.setName("Regular", 2, pid, eid, lid)
    n.setName(f"{ps};static", 3, pid, eid, lid); n.setName(family, 4, pid, eid, lid)
    n.setName(ps, 6, pid, eid, lid)
f["OS/2"].usWeightClass = wght
f["OS/2"].fsSelection = (f["OS/2"].fsSelection & ~0b1100001) | 0b1000000  # REGULAR
f["head"].macStyle = 0
f.save(out)
print(out, family, wght)
