"""Phase 4: every picture and string of the script comes out of the ROM and goes back to the same bytes; none is missed."""
import re
import struct
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build
import gfx
import nitro
import romtext

pytestmark = pytest.mark.skipif(not build.ROM.is_file(), reason="no dump in rom/")


@pytest.fixture(scope="module")
def pics():
    if not (gfx.SRC / "2d").is_dir():
        nitro.unpack(gfx.SRC.parent)
    return gfx.pictures()


@pytest.fixture(scope="module")
def places():
    return romtext.places(build.ROM.read_bytes())


# Pictures

def test_every_row_has_its_pictures(pics):
    """One picture at least per row of the inventory, and together they name exactly the tile files it lists. Left out:
    the pictures only the Download Play children have (D9)."""
    files = {}
    for p in pics:
        files.setdefault(p.id, set()).add(p.tiles)
    rows = {r[0]: set(r[2].split(" ")) for r in gfx.table(gfx.ROWS)}
    children = {i for i, tiles in rows.items() if all(t.startswith("rom/") for t in tiles)}
    assert len(children) == 15 and all(i.startswith("nested/") for i in children)
    assert files == {i: tiles for i, tiles in rows.items() if i not in children}
    assert len({p.png.lower() for p in pics}) == len(pics)
    assert len({(p.map, p.tiles) for p in pics}) == len(pics)


def test_every_picture_comes_back_byte_for_byte(pics):
    """Through a real PNG, with the tiles it shows, its map and its cells wiped first."""
    errors = gfx.for_all(gfx.round_trip, pics)
    assert [(p.png, e) for p, e in zip(pics, errors) if e] == []


def test_copies_are_the_same_picture(pics):
    """Colour number for colour number, so one redraw serves all copies of a row."""
    first = {p.id: p for p in pics if p.copy == "1"}
    copies = [p for p in pics if p.copy != "1"]
    assert len(copies) > 20
    for p in copies:
        assert np.array_equal(gfx.decode(p)[0], gfx.decode(first[p.id])[0]), p.png


def test_no_ink_is_left_out(pics):
    """Tiles of the listed files that no picture shows are the ones in unshown.tsv, all looked at."""
    assert {r[0]: [int(n) for n in r[1].split(" ")] for r in gfx.table(gfx.UNSHOWN)} == gfx.unshown(pics)


def test_pictures_match_the_survey_renderer(pics):
    """tools/nitro.py draws the same picture with separate code (cell banks: those without overlapping sprites)."""
    done = set()
    for p in [p for p in pics if p.kind in ("screen", "cells")][::12]:
        if p.palette == "-":
            continue
        px, rgba = gfx.decode(p)
        tiles, bpp, mapping, _ = nitro.load_ncgr(gfx.SRC / p.tiles)
        pal = nitro.load_nclr(gfx.SRC / p.palette)
        if p.kind == "screen":
            want = nitro.render_nscr(gfx.SRC / p.map, tiles, bpp, pal)
        else:
            if any(len(gfx.layers(c)) > 1 for c in gfx.read_cells(gfx.read(p.map))):
                continue
            cells = [nitro.render_cell(c, tiles, 0xFF if mapping == 0 else mapping >> 20, pal)
                     for c in nitro.read_cells(gfx.SRC / p.map)[0]]
            want = nitro.grid([c for c in cells if c])
        want, got = np.asarray(want), rgba[px]
        ink = want[..., 3] > 0
        assert np.array_equal(ink, got[..., 3] > 0) and np.array_equal(want[ink], got[ink]), p.png
        done.add(p.kind)
    assert done == {"screen", "cells"}


def test_movie_screens_have_a_palette_of_their_movie(pics):
    palettes = gfx.movie_palettes()
    assert len(palettes) > 1000
    assert [p.id for p in pics if gfx.with_movie_palette(p, palettes) != p] == []


def test_an_edit_lands_in_the_file(pics):
    for kind in ("screen", "cells", "sheet", "tex", "model"):
        for p in (p for p in pics if p.kind == kind):
            px, _ = gfx.decode(p)
            data = gfx.read(p.file)
            y, x = np.argwhere(px % 16)[0]
            px[y, x] ^= 1
            try:
                new = gfx.encode(p, px, data)
            except gfx.DoesNotFit:
                continue  # that tile is used twice
            assert len(new) == len(data) and sum(a != b for a, b in zip(new, data)) == 1, p.png
            break
        else:
            pytest.fail(f"no {kind} picture could be edited")


def test_what_the_tiles_cannot_show_is_refused():
    tiles = gfx.Tiles(np.zeros((2, 8, 8), np.uint8), 4, 0, (0, 0))
    a = np.array
    lay = gfx.Layout(24, 8, a([1, 1]), a([0, 8]), a([0, 0]), a([2, 2]), a([0, 1]), a([0, 0]))
    good = np.zeros((8, 24), np.uint8)
    good[:, :16] = 32
    good[3, 1] = good[3, 14] = 37  # the second place shows the tile mirrored
    assert np.argwhere(gfx.cut(lay, good, tiles)).tolist() == [[1, 3, 1]]
    for (y, x), value, why in (((3, 1), 38, "share a tile"), ((0, 0), 48, "palette row"), ((0, 20), 1, "on no sprite")):
        bad = good.copy()
        bad[y, x] = value
        with pytest.raises(gfx.DoesNotFit, match=why):
            gfx.cut(lay, bad, tiles)
    with pytest.raises(gfx.DoesNotFit, match="must be 24x8"):
        gfx.cut(lay, good[:, :16], tiles)


def test_what_a_texture_cannot_hold_is_refused():
    px = np.zeros((8, 16), np.uint8)
    with pytest.raises(gfx.DoesNotFit, match="must be 8x16"):
        gfx.pack_texture(px, 3, (16, 8))
    px[0, 0] = 16
    with pytest.raises(gfx.DoesNotFit, match="colour 16"):
        gfx.pack_texture(px, 3, (8, 16))


def test_rgb_png_is_refused(tmp_path):
    Image.new("RGB", (8, 8)).save(tmp_path / "a.png")
    with pytest.raises(gfx.DoesNotFit, match="indexed"):
        gfx.load_png(tmp_path / "a.png")


def test_every_texture_has_a_format(pics):
    have = {p.relative_to(gfx.SRC / "3d").as_posix().removesuffix(".ntft_") for p in (gfx.SRC / "3d").rglob("*.ntft_")}
    assert set(nitro.textures()) == have
    for name, (fmt, width, pal) in nitro.textures().items():
        pixels = (gfx.SRC / "3d" / (name + ".ntft_")).stat().st_size * 8 // nitro.TEX_BITS[fmt]
        assert pixels % width == 0 and (gfx.SRC / "3d" / name).with_name(pal).is_file(), name


# Strings

def test_strings_come_back_byte_for_byte(places):
    rows = romtext.rows()
    assert len(rows) == 12
    for place, data in places.items():
        texts = {r["id"]: r["jp"] for r in rows if r["place"] == place}
        wiped = bytearray(data)
        for r in rows:
            if r["place"] == place:
                at, size = int(r["offset"], 16), int(r["size"])
                assert romtext.decode(data[at:at + size]) == r["jp"]
                wiped[at:at + size] = b"\xAA" * len(wiped[at:at + size])
        assert romtext.write(place, bytes(wiped), texts) == data


def test_string_too_long_is_refused():
    romtext.encode("x" * 48, 98, "data/rom/mb_tut_ttl.txt")
    with pytest.raises(ValueError, match="room for 98"):
        romtext.encode("x" * 49, 98, "data/rom/mb_tut_ttl.txt")
    with pytest.raises(ValueError, match="room for 256"):
        romtext.encode("x" * 128, 256)


def test_text_file_limits_are_the_codes(pics):
    """The two loaders at 0x02034B5C and 0x02034B7C pass the size of their buffer in r1 (`mov r1, #size`)."""
    arm9 = (gfx.SRC.parent / "arm9_dec.bin").read_bytes()
    for at, kind in ((0x34B6C, "title"), (0x34B8C, "text")):
        size = struct.unpack_from("<I", arm9, at)[0] - 0xE3A01000
        assert {int(r["size"]) for r in romtext.rows() if r["id"].endswith("_" + kind)} == {size}


def has_kana(raw):
    """A run of five kana, UTF-16LE or Shift-JIS, at any offset."""
    b = np.frombuffer(raw, np.uint8)
    a, c = b[:-1], b[1:]
    utf16 = (a >= 0x41) & (a <= 0xFC) & (c == 0x30)
    sjis = (a == 0x82) & (c >= 0x9F) & (c <= 0xF1) | (a == 0x83) & (c >= 0x40) & (c <= 0x96) | (a == 0x81) & (c == 0x5B)
    return any(len(m) > 8 and (m[:-8] & m[2:-6] & m[4:-4] & m[6:-2] & m[8:]).any() for m in (utf16, sjis))


def test_no_other_kana(pics):
    """No Japanese string outside strings.tsv: code (ARM9, ARM7, overlays) and every file but pictures, models, sound and the
    Download Play children."""
    assert has_kana("xあいうえお".encode("utf-16-le")) and has_kana("xアイウエオ".encode("cp932"))
    known = {r["place"] for r in romtext.rows()}
    root, seen, hits = gfx.SRC.parent, 0, []
    for p in [*root.glob("*.bin"), *(p for d in gfx.SRC.iterdir() if d.name not in ("2d", "3d") for p in [d, *d.rglob("*")])]:
        if not p.is_file() or re.search(r"\.(sdat|srl)$", p.name):
            continue
        seen += 1
        name = p.relative_to(root).as_posix()
        if name not in known and has_kana(p.read_bytes()):
            hits.append(name)
    assert hits == [] and seen > 2700
