"""The finished image against the original: only what the translation names has changed.

Allowed: the files of the pictures lettered in gfx/letters/ or drawn in gfx/en/, the maps that share their tiles (their
pictures must look the same), the strings of script/strings.tsv, the shots of gfx/places.tsv. The code, the file names and
every other file stay as they are, but for the x of the menus' animated dots (script/dots.tsv). The lists are read here from
the tables, not asked of the tools that insert."""
import collections
import struct
import sys
from pathlib import Path

import ndspy.rom
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build
import dots
import gfx
import insert
import ndsimage
import nitro
import romtext

pytestmark = pytest.mark.skipif(not build.ROM.is_file() or not (gfx.SRC / "2d").is_dir(), reason="needs the dump, unpacked")
MOVED = {0x20: 4, 0x2C: 4, 0x30: 4, 0x40: 4, 0x48: 4, 0x50: 4, 0x68: 4, 0x80: 4,  # where the parts lie, their sizes
         0xBE: 2}  # keeps the header's CRC


def lines(path):
    return [line.split("\t") for line in (ROOT / path).read_text(encoding="utf-8").splitlines()[1:]]


@pytest.fixture(scope="module")
def images():
    """(original, English), each {file: stored bytes}, and the images themselves."""
    orig = build.ROM.read_bytes()
    out = build.build(orig, insert.changed_files())  # exits with a list of the pictures that don't fit
    ids = ndsimage.file_ids(orig)
    split = [{name: image[slice(*where[i])] for name, i in ids.items()} for image in (orig, out) for where in [ndsimage.spans(image)]]
    return orig, out, *split


@pytest.fixture(scope="module")
def changed(images):
    """{file: (original content, new content)}"""
    _, _, old, new = images
    return {n: (ndsimage.unpack_file(n, old[n]), ndsimage.unpack_file(n, new[n])) for n in old if old[n] != new[n]}


def lettered():
    drawn = {p.relative_to(insert.EN).as_posix().removesuffix(".png").split("@")[0] for p in insert.EN.rglob("*.png")}
    return drawn | {r[0] for p in (ROOT / "gfx/letters").glob("*.tsv") for r in lines(p)}


def test_code_and_names_stay(images):
    orig, out, *_ = images
    head = bytearray(out[:0x4000])
    for at, size in MOVED.items():
        head[at:at + size] = orig[at:at + size]
    assert head == orig[:0x4000]
    a, b = ndspy.rom.NintendoDSRom(orig), ndspy.rom.NintendoDSRom(out)
    assert (a.arm9, a.arm9PostData, a.arm7, a.arm9OverlayTable) == (b.arm9, b.arm9PostData, b.arm7, b.arm9OverlayTable)
    assert a.files[:ndsimage.OVERLAYS] == b.files[:ndsimage.OVERLAYS]
    names = [image[at:at + size] for image in (orig, out) for at, size in [struct.unpack_from("<II", image, 0x40)]]
    assert names[0] == names[1]


def test_only_the_titles_of_the_banner_change(images):
    old, new = (bytearray(image[at:at + romtext.BANNER_CRC[1]]) for image in images[:2]
                for at in struct.unpack_from("<I", image, romtext.BANNER))
    for r in romtext.rows():
        if r["place"] == "banner" and r["en"]:
            at, size = int(r["offset"], 16), int(r["size"])
            new[at:at + size] = old[at:at + size]
    new[2:4] = old[2:4]  # its CRC
    assert old == new


def test_only_named_files_change(changed):
    ids = lettered()
    pics = [p for p in gfx.pictures() if p.id in ids]
    tiles = {p.file for p in pics}
    allowed = {p.map for p in pics if p.map != "-"} | tiles | {r[1] for r in lines("script/users.tsv") if r[0] in tiles}
    allowed |= {f"mov/{r[0]}.omv_" for r in lines("gfx/places.tsv")}
    allowed |= {r[0] for r in dots.rows()}
    strings = {r["place"] for r in romtext.rows() if r["en"]}
    assert not sorted(n for n in changed if n.removeprefix("data/") not in allowed and n not in strings)
    assert {p.file for p in pics} <= {n.removeprefix("data/") for n in changed}  # and every lettered picture went in


def test_the_dots_follow_the_words(changed):
    """In every layout only the x of the dots changes, and they stand right behind their message."""
    for name in {r[0] for r in dots.rows()}:
        old, new = (bytearray(b) for b in changed["data/" + name])
        for _, at, texture, row in (r for r in dots.rows() if r[0] == name):
            px = nitro.unpack_bits(changed[f"data/{texture}.ntft_"][1], 2).reshape(-1, 256)  # 4 colours, 256 wide
            ink = np.flatnonzero(px[row:row + 14].any(0))
            x, = struct.unpack_from("<i", new, at + 16)
            assert 9 <= x / 4096 - ink.max() <= 12 and x >> 12 < 248, (name, hex(at))
            new[at + 16:at + 20] = old[at + 16:at + 20]
        assert old == new, name


def test_messages_stay_in_their_strips():
    """The menus cut messages out of one texture: no letter may lie on the edge of two strips, or its foot shows up elsewhere."""
    cuts = collections.defaultdict(set)
    for p in (gfx.SRC / "menu").glob("*.gui"):
        for texture, row, _ in dots.strips(p.read_bytes()):
            cuts[texture + ".tex"].add(row)
    assert len(cuts) >= 11
    ops = [r for r in lines("gfx/letters/menu.tsv") if r[0] in cuts and r[1] == "text"]
    assert len(ops) > 60
    for r in ops:
        top = int(r[2].split(",")[1]) + 2  # the rim's first row; with its rim a line is 14 rows high
        assert not [c for c in cuts[r[0]] if top < c < top + 14], r


def test_pictures_that_share_tiles_look_the_same(changed, monkeypatch):
    ids, new = lettered(), {n.removeprefix("data/"): b for n, (_, b) in changed.items()}
    done = {(p.tiles, p.map) for p in gfx.pictures() if p.id in ids}
    others = [gfx.Picture("", "", u.kind, u.map, u.tiles, "-", "-") for u in insert.users()
              if u.tiles in new and (u.tiles, u.map) not in done]
    assert others
    was, read = [gfx.decode(p)[0] for p in others], gfx.read
    monkeypatch.setattr(gfx, "read", lambda name: new.get(name) or read(name))
    for p, a in zip(others, was):
        b = gfx.decode(p)[0]
        if read_bpp(read(p.tiles)) == 4:
            a, b = (np.where(x & 15 == 0, 0, x) for x in (a, b))
        assert np.array_equal(a, b), p.map


def read_bpp(data):
    return gfx.read_tiles(data).bpp


def test_every_small_point_is_settled():
    points = [line for line in (ROOT / "docs/polish.md").read_text(encoding="utf-8").splitlines() if line.startswith("- [")]
    assert points and not [p for p in points if not p.startswith("- [x] ")]
