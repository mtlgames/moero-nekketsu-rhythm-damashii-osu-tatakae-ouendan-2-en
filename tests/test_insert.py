"""Redrawn pictures go into the game's files: they come out as drawn, and nothing beside them changes."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/debug")]
import gfx
import insert
import kept
import letter
import marker
import omv

pytestmark = pytest.mark.skipif(not (gfx.SRC / "2d").is_dir(), reason="run tools/nitro.py unpack")
read_original = gfx.read


def drawn(files, pic):
    """The colour numbers of a picture, from `files` where they changed; transparent pixels of 16-colour tiles are 0."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(gfx, "read", lambda name: files.get(name) or read_original(name))
        return visible(pic, gfx.decode(pic)[0])


def visible(pic, px):
    small = pic.kind not in ("tex", "model") and gfx.read_tiles(read_original(pic.tiles)).bpp == 4
    return np.where(px & 15 == 0, 0, px) if small else px


@pytest.fixture(scope="module")
def marked():
    todo = marker.marked()
    return todo, *insert.insert(todo)


def test_every_picture_can_change_completely(marked):
    todo, files, bad = marked
    assert len(todo) > 2800
    # numbered blocks make nearly every tile unique, more than any redraw needs: only full sprite files may refuse
    assert len(bad) < 5 and all(k[0] == "cells" for k, _ in bad)


def test_pictures_come_out_as_drawn_and_their_neighbours_stay(marked):
    todo, files, bad = marked
    refused = {k[2] for k, _ in bad}
    pics = {(p.kind, p.map, p.tiles): p for p in marker.numbered()[0].values()}
    for u in insert.users():  # and the pictures without Japanese that use the same tiles
        pics.setdefault((u.kind, u.map, u.tiles), gfx.Picture("", "", u.kind, u.map, u.tiles, "-", "-"))
    wrong = []
    for key, pic in pics.items():
        if pic.tiles not in refused:
            want = visible(pic, todo[key]) if key in todo else drawn({}, pic)
            got = drawn(files, pic)
            if got.shape != want.shape or (got != want).any():
                wrong.append(key)
    assert not wrong


def test_files_stay_within_their_room(marked):
    _, files, _ = marked
    for u in insert.users():
        if u.tiles in files:
            tiles = gfx.read_tiles(files[u.tiles])
            before = len(gfx.read_tiles(gfx.read(u.tiles)).px)
            assert before <= len(tiles.px) <= max(u.room, before), u.tiles
            if u.kind == "cells":  # the next file follows at once and must start where sprites can point to
                assert len(tiles.px) * tiles.bpp * 8 % (32 << (tiles.mapping >> 20)) == 0, u.tiles


def test_same_pictures_change_nothing():
    pics = [p for p in gfx.pictures() if p.kind != "tex" and (p.tiles, p.map) not in insert.FALSE_PAIRS][::25]
    files, bad = insert.insert({(p.kind, p.map, p.tiles): gfx.decode(p)[0] for p in pics})
    assert not bad
    assert [n for n, d in files.items() if d != gfx.read(n)] == []


def test_cells_can_be_rebuilt_from_boxes():
    pic = next(p for p in gfx.pictures() if p.id == "2d/mv/s01/OP_01_02/obj_s.cells")
    old = gfx.read_cells(gfx.read(pic.map))
    row = old[2][0].row * 16
    px = np.zeros((40, 136), np.uint8)
    px[:, ::3] = row + 1
    px[5:9, 20:90] = row + 2
    files, bad = insert.insert({(pic.kind, pic.map, pic.tiles): insert.Boxes(px, [(2, -100, -60, 136, 40, 0, 0)])})
    assert not bad
    tiles, cells = gfx.read_tiles(files[pic.tiles]), gfx.read_cells(files[pic.map])
    assert [len(c) for i, c in enumerate(cells) if i != 2] == [len(c) for i, c in enumerate(old) if i != 2]
    out = np.zeros_like(px)
    for o in cells[2]:
        x, y, w, h = o.box
        t = tiles.px[insert._tiles_of(o, tiles)].reshape(h // 8, w // 8, 8, 8).swapaxes(1, 2).reshape(h, w)
        out[y + 60:y + 60 + h, x + 100:x + 100 + w] |= t + o.row * 16
    assert (np.where(out & 15, out, 0) == np.where(px & 15, px, 0)).all()


def test_sprites_cover_all_ink():
    rng = np.random.default_rng(1)
    for _ in range(50):
        ink = np.kron(rng.random((rng.integers(1, 9), rng.integers(1, 17))) < 0.6, np.ones((8, 8), bool))
        left = ink.copy()
        for x, y, w, h, shape, size in insert.cover(ink):
            assert x + w <= ink.shape[1] and y + h <= ink.shape[0]
            left[y:y + h, x:x + w] = False
        assert not left.any()


def test_marker_blocks_read_back():
    art = np.full((64, 80, 3), 9, np.uint8)
    art[13:21, 6:22] = np.where(marker.block(2818, 0)[..., None], 200, 30)
    art[13:21, 22:38] = np.where(marker.block(77, 1)[..., None], 200, 30)
    assert sorted(marker.read_blocks(art)) == [(6, 13, 0, 2818), (22, 13, 1, 77)]


def test_every_movie_script_is_read_to_its_last_byte():
    assert len(omv.shots()) == 2078  # parse() raises on bytes left over


def test_a_moved_sprite_changes_nothing_else(tmp_path, monkeypatch):
    name, number, was = next((s.name, i, tuple(v >> 12 for v in p.tracks[2][0][1:])) for s in omv.shots().values()
                             for i, p in enumerate(s.sprites) if len(p.tracks[2]) == 1)
    rows = tmp_path / "places.tsv"
    rows.write_text(f"shot\tsprite\twas\tnow\n{name}\t{number}\t{was[0]},{was[1]}\t-5,60\n", encoding="utf-8")
    monkeypatch.setattr(omv, "PLACES", rows)
    (data,) = omv.moved().values()
    old = (omv.MOV / f"{name}.omv_").read_bytes()
    a, b = omv.parse(old, name), omv.parse(data, name)
    assert len(old) == len(data) and a._replace(sprites=[]) == b._replace(sprites=[])
    for i, (p, q) in enumerate(zip(a.sprites, b.sprites, strict=True)):
        place = [(p.tracks[2][0][0], -5 << 12, 60 << 12)] if i == number else p.tracks[2]
        assert q == p._replace(tracks=p.tracks[:2] + [place] + p.tracks[3:])


def test_fonts_have_every_letter():
    from fontTools.ttLib import TTFont
    for style in letter.STYLES.values():
        have = TTFont(ROOT / "fonts" / style.font).getBestCmap()
        assert not [chr(c) for c in range(0x20, 0x7F) if c not in have], style.font


def test_an_outline_keeps_its_colour():
    from PIL import Image
    im = Image.new("RGBA", (80, 30), (0, 0, 0, 0))
    letter._text(im, letter.Op("", "text", (0, 0, 80, 30), "bubble:14:#ffffff:#ffffff::2", "Cheer", ""))
    px = np.array(im)
    assert len(np.unique(px[..., 3])) > 2 and (px[px[..., 3] > 0][:, :3] == 255).all()  # soft edges, but no grey


def test_kept_pictures_are_the_drawn_ones(tmp_path, monkeypatch):
    ids = {"2d/menu/option_bg_t1.screen", "3d/menu/dlg_msg01.tex", "2d/mv/m02/KNB_02/obj_s.cells"}  # the last has boxes
    monkeypatch.setattr(kept, "CACHE", tmp_path)
    fresh, again = (letter.edits(ids)[0] for _ in range(2))
    assert fresh.keys() == again.keys() and len(fresh) >= 3
    assert any(isinstance(p, insert.Boxes) for p in fresh.values())
    for a, b in zip(fresh.values(), again.values()):
        assert type(a) is type(b) and all(np.array_equal(x, y) for x, y in (zip(a, b) if isinstance(a, insert.Boxes) else [(a, b)]))
    one, two = (insert.insert(fresh) for _ in range(2))
    assert one == two and one[0] and not one[1]


def test_what_the_build_inserts_fits():
    assert insert.changed_files()  # exits with a list of the pictures that don't fit
