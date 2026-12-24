"""The three dots the game animates after "Waiting for the host" and the like: the build puts them behind the English words.

A menu layout (data/menu/*.gui) is a list of GUI_CTRL records: x and y of the middle at +16 and +20 (whole pixels << 12, y on
the 384 lines of both screens), the picture names, and 33 bytes before the end the part of the texture shown: x, y, width,
height, each << 20. Message textures (menu/dlg_msg*, abort_msg) hold one message per strip of 14 rows, 256 wide and shown at
x = 128, so a column of the texture is a column of the screen. The dots are a record of their own.
script/dots.tsv: layout, place of the dots' record, texture of the message, first row of its strip."""
import re
import struct

import numpy as np

import gfx

TABLE = gfx.REPO / "script/dots.tsv"
STRIP, GAP = 14, 10  # rows; from the last column of the words to the middle of the dots, as in the original


def rows():
    return [(f"menu/{r[0]}.gui", int(r[1], 16), f"3d/menu/{r[2]}", int(r[3])) for r in gfx.table(TABLE)]


def strips(raw):
    """[(texture, first row, rows)] of the message strips a layout shows."""
    at = [m.start() for m in re.finditer(rb"GUI_CTRL", raw)] + [len(raw)]
    out = []
    for a, b in zip(at, at[1:]):
        if m := re.search(rb"menu/((?:dlg_msg|abort_msg|msg_|dlg_delete)\w*)", raw[a:b]):
            _, y, _, h = struct.unpack_from("<4i", raw, b - 33)
            out.append((f"3d/menu/{m.group(1).decode()}", y >> 20, h >> 20))
    return out


def moved(edits):
    """{file under data/: bytes} of the layouts whose dots move; edits = {(kind, map, tiles): colour numbers} of the pictures."""
    out = {}
    pictures = {tiles.removesuffix(".ntft_"): px for (kind, _, tiles), px in edits.items() if kind == "tex"}
    for name, at, texture, row in rows():
        raw = out.setdefault(name, bytearray(gfx.read(name)))
        end = raw.find(b"GUI_CTRL", at + 8)
        assert raw[at:at + 8] == b"GUI_CTRL" and b"dlg_dots" in raw[at:end if end > 0 else None], (name, hex(at))
        if texture in pictures:
            ink = np.flatnonzero((np.asarray(pictures[texture])[row:row + STRIP] != 0).any(0))
            struct.pack_into("<i", raw, at + 16, int(ink[-1]) + GAP << 12)
    return {name: bytes(raw) for name, raw in out.items() if raw != gfx.read(name)}
