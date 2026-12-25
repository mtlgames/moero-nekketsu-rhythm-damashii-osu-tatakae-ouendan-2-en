"""The script of this game is pictures: turn each one into an indexed PNG and back into the game's bytes.

  python -X utf8 tools/gfx.py extract [ID..]   PNGs of the rows of script/graphics.tsv (all by default) -> work/gfx/jp/
  python -X utf8 tools/gfx.py check            every picture of every row through PNG and back: the same bytes?
  python -X utf8 tools/gfx.py list             write script/pictures.tsv and script/unshown.tsv again (after a survey
                                               change; needs a fresh `nitro.py render`, `nitro.py models` and
                                               `survey_groups.py`, all in tools/)

script/unshown.tsv: tiles with ink in those files that no picture shows (docs/re/graphics.md says what they are).
script/pictures.tsv: one line per copy of a row's picture (a redraw goes into all of them): id, copy number, kind, map
(.NSCR_ / .NCER_), tiles, palette, other palettes the game draws the same map and tiles with (space between them). Paths
under data/, `-` = none. The PNG is <id>.png, further copies <id>@2.png.. The pictures inside the Download Play children
(ids `nested/..`) are not listed: they stay as they are (docs/decisions.md D9).

PNG pixels are the game's own colour numbers, so nothing is lost:
  screen, cells  palette row * 16 + colour (16-colour tiles) or the colour (256-colour tiles). Colour 0 of a row is
                 transparent. A cell bank is a grid of its cells; sprites that overlap inside a cell sit side by side as
                 layers, front one first, so no pixel hides another. Palette `-` with others behind it: every known
                 palette hides the picture (black, a fade), so the PNG has a grey ramp.
  sheet          tiles that no map shows, in file order
  tex            the texel value; in formats with translucency it holds colour and alpha (nitro.texel_colours).
  model          a texture inside a 3D model, tiles = file:texture; as tex. In format 5 the pixel is the 2-bit value inside
                 its 4x4 block, in grey: which colours those are differs by block (real colours: work/gfx/models).
"""
import argparse
import collections
import concurrent.futures
import functools
import io
import os
import struct
import sys
import time
from pathlib import Path
from typing import NamedTuple

import numpy as np
from PIL import Image

import nitro
import omv

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "work/unpacked/data"
SURVEY, GROUPS, MODELS = (REPO / "work/gfx" / n for n in ("survey/index.tsv", "groups.tsv", "models/index.tsv"))
ROWS, PICTURES, UNSHOWN = (REPO / "script" / n for n in ("graphics.tsv", "pictures.tsv", "unshown.tsv"))
OUT = REPO / "work/gfx/jp"


class Picture(NamedTuple):
    id: str
    copy: str
    kind: str
    map: str
    tiles: str
    palette: str
    more: str

    @property
    def png(self):
        return self.id + ("" if self.copy == "1" else "@" + self.copy) + ".png"

    @property
    def file(self):
        return self.tiles.split(":")[0]


class DoesNotFit(Exception):
    """The picture can't be stored with the map and tile count it came from."""


def table(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()[1:]]


def pictures():
    return [Picture(*r) for r in table(PICTURES)]


@functools.lru_cache(maxsize=1024)
def read(name):
    """An original file: they don't change while a tool runs."""
    return (SRC / name).read_bytes()


def body_of(data, magic):
    """(start, end) of a chunk's body in a Nitro file."""
    body = nitro.chunks(data)[magic]
    start = data.index(magic) + 8
    assert data[start:start + len(body)] == body
    return start, start + len(body)


# Tiles --------------------------------------------------------------------------------------------------------------

class Tiles(NamedTuple):
    px: np.ndarray  # (count, 8, 8) colour numbers
    bpp: int
    mapping: int  # OBJ mapping: 0 = 2D, else 1D with the boundary in bits 20-21
    span: tuple  # where the pixels are in the file
    across: int = 32  # tiles in a row when no map places them


def read_tiles(data):
    start, end = body_of(data, b"RAHC")
    _, across, fmt, mapping, linear, size, off = struct.unpack_from("<HHIIIII", data, start)
    assert linear & 0xFF == 0 and start + off + size <= end
    bpp = 4 if fmt == 3 else 8
    size -= size % (bpp * 8)
    px = nitro.unpack_bits(data[start + off:start + off + size], bpp)
    return Tiles(px.reshape(-1, 8, 8), bpp, mapping, (start + off, start + off + size), across if 0 < across <= 64 else 32)


def write_tiles(data, px):
    """The tile file `data` with other pixels, the same number of tiles."""
    old = read_tiles(data)
    assert px.shape == old.px.shape
    return data[:old.span[0]] + nitro.pack_bits(px, old.bpp) + data[old.span[1]:]


# Maps ---------------------------------------------------------------------------------------------------------------

class Obj(NamedTuple):
    """One sprite of a cell, all bits of its three attribute words."""
    x: int
    y: int
    shape: int
    size: int
    tile: int
    row: int
    eight: int  # 256 colours
    affine: int
    flag: int  # affine: double-size box; else: disabled
    turn: int  # affine: matrix number; else bit 3 = mirrored, bit 4 = upside down
    mode: int
    mosaic: int
    priority: int

    @classmethod
    def unpack(cls, a0, a1, a2):
        return cls(((a1 & 0x1FF) ^ 0x100) - 0x100, ((a0 & 0xFF) ^ 0x80) - 0x80, a0 >> 14, a1 >> 14, a2 & 0x3FF, a2 >> 12,
                   a0 >> 13 & 1, a0 >> 8 & 1, a0 >> 9 & 1, a1 >> 9 & 31, a0 >> 10 & 3, a0 >> 12 & 1, a2 >> 10 & 3)

    def pack(self):
        return (self.y & 0xFF | self.affine << 8 | self.flag << 9 | self.mode << 10 | self.mosaic << 12 | self.eight << 13
                | self.shape << 14, self.x & 0x1FF | self.turn << 9 | self.size << 14,
                self.tile | self.priority << 10 | self.row << 12)

    @property
    def box(self):
        """Position and size as drawn; the picture sits in the middle of a double-size box."""
        w, h = nitro.OBJ_SIZES[self.shape, self.size]
        dx, dy = (w // 2, h // 2) if self.affine and self.flag else (0, 0)
        return self.x + dx, self.y + dy, w, h


def cell_table(data):
    """[(offset of the cell's sprites in the file, sprite count)]"""
    start, _ = body_of(data, b"KBEC")
    n, attr, off = struct.unpack_from("<HHI", data, start)
    step = 16 if attr & 1 else 8
    heads = [struct.unpack_from("<HHI", data, start + off + i * step) for i in range(n)]
    return [(start + off + n * step + at, count) for count, _, at in heads]


def read_cells(data):
    return [[Obj.unpack(*struct.unpack_from("<HHH", data, at + 6 * i)) for i in range(n)] for at, n in cell_table(data)]


def write_cells(data, cells):
    """The cell file `data` with other sprite attributes, the same number of sprites in every cell."""
    out = bytearray(data)
    for (at, n), cell in zip(cell_table(data), cells, strict=True):
        assert len(cell) == n
        for i, obj in enumerate(cell):
            struct.pack_into("<HHH", out, at + 6 * i, *obj.pack())
    return bytes(out)


class Screen(NamedTuple):
    w: int
    h: int
    tile: np.ndarray  # per entry, in file order
    mirror: np.ndarray
    flip: np.ndarray
    row: np.ndarray
    span: tuple
    affine: bool  # a turning, zooming map: one byte per entry, the tile alone (tiles 0-255)


def read_screen(data):
    start, _ = body_of(data, b"NRCS")
    w, h, kind, size = struct.unpack_from("<HHII", data, start)
    affine = kind >> 16 == 1
    assert kind >> 16 == 0 or affine and w <= 256
    e = np.frombuffer(data[start + 12:start + 12 + size], "u1" if affine else "<u2").astype("<u2")
    return Screen(w, h, e & 0x3FF, e >> 10 & 1, e >> 11 & 1, e >> 12, (start + 12, start + 12 + size), affine)


def write_screen(data, s):
    e = s.tile | s.mirror << 10 | s.flip << 11 | s.row << 12
    if s.affine and e.max() > 255:
        raise DoesNotFit("an affine map has only tiles 0 to 255, unturned")
    return data[:s.span[0]] + e.astype("u1" if s.affine else "<u2").tobytes() + data[s.span[1]:]


# Pictures of tiles --------------------------------------------------------------------------------------------------

class Layout(NamedTuple):
    """Where each tile goes in the picture. All arrays have one item per placed tile."""
    w: int
    h: int
    tile: np.ndarray
    x: np.ndarray
    y: np.ndarray
    row: np.ndarray  # palette row, 0 for 256-colour tiles
    mirror: np.ndarray
    flip: np.ndarray


def screen_layout(s, tiles):
    i = np.arange(len(s.tile))
    bw, bh = min(s.w, 256) // 8, min(s.h, 256) // 8  # maps are made of blocks of up to 256x256
    block, k = np.divmod(i, bw * bh)
    across = max(s.w // 256, 1)
    x, y = k % bw * 8 + block % across * 256, k // bw * 8 + block // across * 256
    row = s.row if tiles.bpp == 4 else np.zeros_like(s.row)
    ok = s.tile < len(tiles.px)
    return Layout(s.w, s.h, *(a[ok] for a in (s.tile, x, y, row, s.mirror, s.flip)))


def layers(cell):
    """The sprites of a cell in as few layers as keep them from overlapping, front first."""
    out = []
    for obj in cell:
        if obj.flag and not obj.affine:
            continue
        x, y, w, h = obj.box
        for layer in out:
            if not any(x < a + c and a < x + w and y < b + d and b < y + h for a, b, c, d in (o.box for o in layer)):
                layer.append(obj)
                break
        else:
            out.append([obj])
    return out


def cells_layout(cells, tiles):
    groups, sizes = [], []
    for cell in cells:
        parts = layers(cell)
        if not parts:
            continue
        boxes = [o.box for part in parts for o in part]
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        for part in parts:
            groups.append((part, x0, y0))
            sizes.append((max(b[0] + b[2] for b in boxes) - x0, max(b[1] + b[3] for b in boxes) - y0))
    spots, w, h = nitro.grid_spots(sizes)
    items = []
    for (part, x0, y0), (gx, gy) in zip(groups, spots):
        for o in part:
            x, y, ow, oh = o.box
            c, r = (a.reshape(-1) for a in np.meshgrid(np.arange(ow // 8), np.arange(oh // 8)))
            mirror, flip = (0, 0) if o.affine else (o.turn >> 3 & 1, o.turn >> 4 & 1)
            if tiles.mapping == 0:
                n = (o.tile // 2 if o.eight else o.tile) + r * (16 if o.eight else 32) + c
            else:
                n = (o.tile << (tiles.mapping >> 20)) // (2 if o.eight else 1) + r * (ow // 8) + c
            assert o.eight == (tiles.bpp == 8)
            px = gx + x - x0 + (ow // 8 - 1 - c if mirror else c) * 8
            py = gy + y - y0 + (oh // 8 - 1 - r if flip else r) * 8
            one = np.ones_like(n)
            items.append(np.stack([n, px, py, one * (0 if o.eight else o.row), one * mirror, one * flip]))
    n, x, y, row, mirror, flip = np.concatenate(items, axis=1)
    ok = n < len(tiles.px)
    return Layout(w, h, *(a[ok] for a in (n, x, y, row, mirror, flip)))


def sheet_layout(tiles):
    n = np.arange(len(tiles.px))
    zero = np.zeros_like(n)
    return Layout(tiles.across * 8, -(-len(n) // tiles.across) * 8, n, n % tiles.across * 8, n // tiles.across * 8,
                  zero, zero, zero)


def layout_of(pic, tiles):
    if pic.kind == "sheet":
        return sheet_layout(tiles)
    if pic.kind == "screen":
        return screen_layout(read_screen(read(pic.map)), tiles)
    return cells_layout(read_cells(read(pic.map)), tiles)


def _turned(t, lay):
    t = np.where(lay.mirror[:, None, None] == 1, t[:, :, ::-1], t)
    return np.where(lay.flip[:, None, None] == 1, t[:, ::-1], t)


def _at(lay):
    step = np.arange(8)
    return lay.y[:, None, None] + step[None, :, None], lay.x[:, None, None] + step[None, None, :]


def draw(lay, tiles):
    """Colour numbers of the whole picture."""
    out = np.zeros((lay.h, lay.w), np.uint8)
    out[_at(lay)] = _turned(tiles.px[lay.tile], lay) + lay.row[:, None, None] * 16
    return out


def cut(lay, picture, tiles):
    """Tile pixels that make `picture`; tiles it doesn't show stay as they are. Raises DoesNotFit if no tiles can."""
    if picture.shape != (lay.h, lay.w):
        raise DoesNotFit(f"{picture.shape[1]}x{picture.shape[0]}, must be {lay.w}x{lay.h}")
    left = picture.copy()
    left[_at(lay)] = 0
    if left.any():
        y, x = np.argwhere(left)[0]
        raise DoesNotFit(f"pixel at {x},{y} is on no sprite")
    t = picture[_at(lay)]
    if tiles.bpp == 4:
        bad = np.flatnonzero((t >> 4 != lay.row[:, None, None]).any((1, 2)))
        if len(bad):
            i = bad[0]
            raise DoesNotFit(f"{len(bad)} tiles use another palette row, first at {lay.x[i]},{lay.y[i]} "
                             f"(row {lay.row[i]} there)")
        t = t & 15
    t = _turned(t, lay)
    out = tiles.px.copy()
    out[lay.tile] = t
    bad = np.flatnonzero((out[lay.tile] != t).any((1, 2)))
    if len(bad):
        i = bad[0]
        raise DoesNotFit(f"{len(bad)} places share a tile with a place that looks different now, first at "
                         f"{lay.x[i]},{lay.y[i]} (tile {lay.tile[i]})")
    return out


# Palettes -----------------------------------------------------------------------------------------------------------

def pack_colours(rgb, old):
    """BGR555 words for 8-bit colours made by nitro.bgr555; bit 15 (unused by the DS) comes from `old`."""
    c = (np.asarray(rgb, np.uint32) * 31 + 254) // 255
    top = np.frombuffer(old, "<u2") & 0x8000
    return (c[:, 0] | c[:, 1] << 5 | c[:, 2] << 10 | top).astype("<u2").tobytes()


def palette_span(name, data):
    if name.endswith(".ntfp_"):
        return 0, len(data) // 2 * 2
    start, end = body_of(data, b"TTLP")
    return start + struct.unpack_from("<I", data, start + 12)[0], end


# One picture --------------------------------------------------------------------------------------------------------

def blocks_to_rows(px, w):
    """Pixels stored as 4x4 blocks -> picture rows; rows_to_blocks undoes it."""
    return px.reshape(-1, w // 4, 4, 4).swapaxes(1, 2).reshape(-1, w)


def rows_to_blocks(px):
    h, w = px.shape
    return px.reshape(h // 4, 4, w // 4, 4).swapaxes(1, 2).reshape(-1)


def texture_format(pic):
    """(format, width) of a loose texture"""
    return nitro.textures()[pic.tiles.removeprefix("3d/").removesuffix(".ntft_")][:2]


def slot_of(pic, data):
    slot, = (s for s in nitro.model_slots(data) if s.name == pic.tiles.split(":")[1])
    return slot


def decode(pic):
    """(colour numbers, RGBA of the 256 colour numbers) of a picture."""
    data = read(pic.file)
    if pic.kind == "tex":
        fmt, w = texture_format(pic)
        return (nitro.unpack_bits(data, nitro.TEX_BITS[fmt]).reshape(-1, w),
                nitro.texel_colours(fmt, nitro.bgr555(read(pic.palette))))
    if pic.kind == "model":
        s = slot_of(pic, data)
        px = nitro.unpack_bits(data[s.texels:s.texels + s.size], nitro.TEX_BITS[s.fmt])
        if s.fmt == 5:
            grey = np.minimum(np.arange(256) * 85, 255)
            return blocks_to_rows(px, s.w), np.stack([grey, grey, grey, np.full(256, 255)], 1).astype(np.uint8)
        return px.reshape(-1, s.w), nitro.slot_colours(data, s)
    tiles = read_tiles(data)
    step = 16 if tiles.bpp == 4 else 256
    if pic.palette == "-":
        rgb = np.repeat(np.arange(256) % step * 255 // (step - 1), 3).reshape(-1, 3)
    else:
        rgb = nitro.load_nclr(SRC / pic.palette)[:256]
    alpha = np.where(np.arange(256) % step == 0, 0, 255)
    return draw(layout_of(pic, tiles), tiles), np.column_stack([rgb, alpha]).astype(np.uint8)


def encode(pic, px, data):
    """The tile, texture or model file that shows the colour numbers `px`; `data` = the file to change."""
    if pic.kind == "tex":
        fmt, w = texture_format(pic)
        return pack_texture(px, fmt, (len(data) * 8 // nitro.TEX_BITS[fmt] // w, w))
    if pic.kind == "model":
        s = slot_of(pic, data)
        return data[:s.texels] + pack_texture(px, s.fmt, (s.h, s.w)) + data[s.texels + s.size:]
    tiles = read_tiles(data)
    return write_tiles(data, cut(layout_of(pic, tiles), px, tiles))


def pack_texture(px, fmt, shape):
    if px.shape != shape:
        raise DoesNotFit(f"{px.shape[1]}x{px.shape[0]}, must be {shape[1]}x{shape[0]}")
    if px.max() >> nitro.TEX_BITS[fmt]:
        raise DoesNotFit(f"colour {px.max()}, the texture has {1 << nitro.TEX_BITS[fmt]}")
    return nitro.pack_bits(rows_to_blocks(px) if fmt == 5 else px, nitro.TEX_BITS[fmt])


def save_png(target, px, rgba):
    im = Image.fromarray(px, "P")
    im.putpalette(rgba[:, :3].tobytes())
    im.save(target, "PNG", transparency=rgba[:, 3].tobytes())


def load_png(source):
    with Image.open(source) as im:
        if im.mode != "P":
            raise DoesNotFit("not an indexed PNG")
        return np.array(im)


# Whole script -------------------------------------------------------------------------------------------------------

def shown_tiles(pic):
    return np.unique(layout_of(pic, read_tiles(read(pic.tiles))).tile)


def round_trip(pic):
    """What went wrong when a picture's files are taken apart and rebuilt, else None."""
    try:
        data = read(pic.file)
        px, rgba = decode(pic)
        png = io.BytesIO()
        save_png(png, px, rgba)
        # Wipe all the picture shows: it must come back from the PNG alone.
        if pic.kind == "tex":
            blank = bytes(len(data))
        elif pic.kind == "model":
            s = slot_of(pic, data)
            blank = data[:s.texels] + bytes(s.size) + data[s.texels + s.size:]
        else:
            tiles = read_tiles(data)
            wiped = tiles.px.copy()
            wiped[shown_tiles(pic)] ^= 5
            blank = write_tiles(data, wiped)
        if encode(pic, load_png(png), blank) != data:
            return "tiles differ"
        if pic.kind == "screen":
            m = read(pic.map)
            s = read_screen(m)
            zero = m[:s.span[0]] + bytes(s.span[1] - s.span[0]) + m[s.span[1]:]
            if write_screen(zero, s) != m:
                return "screen map differs"
        elif pic.kind == "cells":
            m = read(pic.map)
            zero = bytearray(m)
            for at, n in cell_table(m):
                zero[at:at + 6 * n] = bytes(6 * n)
            if write_cells(bytes(zero), read_cells(m)) != m:
                return "cells differ"
        for name in {pic.palette, *pic.more.split(" ")} - {"-"}:
            p = read(name)
            a, b = palette_span(name, p)
            if p[:a] + pack_colours(nitro.bgr555(p[a:b]), p[a:b]) + p[b:] != p:
                return "palette differs"
    except DoesNotFit as e:
        return str(e)
    return None


def _patient(work, pic, tries=24):
    """work(pic); while other programs hold the machine's memory, wait and try again, two minutes at most."""
    for left in reversed(range(tries)):
        try:
            return work(pic)
        except MemoryError:
            if not left:
                raise
            time.sleep(5)


def for_all(work, pics):
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # else each process holds 600 MB of buffers for numpy's threads
    with concurrent.futures.ProcessPoolExecutor(min(max((os.cpu_count() or 2) // 2, 1), 6)) as pool:
        return list(pool.map(functools.partial(_patient, work), pics, chunksize=16))


def check():
    pics = pictures()
    bad = [(p.png, e) for p, e in zip(pics, for_all(round_trip, pics)) if e]
    for name, e in bad:
        print(f"{name}: {e}")
    print(f"{len(pics) - len(bad)} of {len(pics)} pictures of {len({p.id for p in pics})} rows come back byte for byte")
    return 1 if bad else 0


def extract_one(pic):
    path = OUT / pic.png
    path.parent.mkdir(parents=True, exist_ok=True)
    save_png(path, *decode(pic))


def extract(ids):
    pics = [p for p in pictures() if not ids or p.id in ids]
    missing = set(ids) - {p.id for p in pics}
    if missing:
        sys.exit("not in script/pictures.tsv: " + " ".join(sorted(missing)))
    for_all(extract_one, pics)
    print(f"{len(pics)} pictures -> {OUT.relative_to(REPO).as_posix()}")
    return 0


def index_pictures():
    """{render name: (sha of its pixels, Picture without id)} of everything `nitro.py render` and `models` drew."""
    # The cartridge's file lookup ignores case, and scripts use that.
    real = {p.relative_to(SRC).as_posix().lower(): p.relative_to(SRC).as_posix() for p in SRC.rglob("*") if p.is_file()}
    out = {}
    for name, kind, files, _, sha, _ in table(SURVEY):
        if not sha:
            continue
        here = name.rsplit("/", 1)[0]
        paths = [real.get(f"2d/{f}".lower() if f.startswith("mv/") else f"{here}/{f}".lower(), "-") for f in files.split(" ")]
        if kind in ("tex", "sheet"):
            paths.insert(0, "-")
        out[name.removesuffix(".png")] = sha, Picture("", "", kind, *paths, "-")
    for png, _, _, users in table(MODELS):
        for i, user in enumerate(users.split(" ")):
            pic = Picture("", "", "model", "-", user.replace(":", ".nsbmd_:"), "-", "-")
            out[png.removesuffix(".png") + f"#{i}" * (i > 0)] = png, pic
    return out


def copies(row, index, by_sha, group):
    """The Pictures of one inventory row: its own first, then every other map and tile file that shows the same."""
    shown, members = group.get(row, (row, [row]))
    own = index[row][1]
    palettes = collections.defaultdict(list)  # (map, tiles): palettes, the row's own render first
    for name in members:
        for p in sorted({index[name][1], *by_sha[index[name][0]]}, key=lambda p: (p != own, p)):
            if p.palette not in palettes[p.map, p.tiles]:
                palettes[p.map, p.tiles].append(p.palette)
    out = []
    for i, (key, pals) in enumerate(sorted(palettes.items(), key=lambda kv: (kv[0] != (own.map, own.tiles), kv[0])), 1):
        pals = [p for p in pals if p != "-"]
        if shown.startswith("grey/"):
            pals.insert(0, "-")
        first, *more = pals or ["-"]
        out.append(Picture(row, str(i), own.kind, *key, first, " ".join(more) or "-"))
    return out


# menu screens whose palette file has another name: the stamp on the record screen has the red of the stage's results (the
# same in every OSxx), the photos behind the album and the records have the colours of those behind the options, the tab of the
# difficulties those of its backdrop
MENU_PALETTES = {"hscr_stamp": "hk/OS01", "lvsel_bg_obi": "menu/lvsel_bg_t"} | {
    f"{name}_t{n}": "menu/option_bg0_t" for name in ("glry_bg", "glry_bg2", "hiscr_bg", "hiscr_bg2") for n in range(4)}
# sprites, from the files the game opens on that screen (logs of tools/tour.py): the badges of the results, the labels of the map,
# the buttons under the difficulties, the tab of the co-op songs
CELL_PALETTES = {"hk/num": "hk/result", "menu/stgsel_clrnum": "menu/stgsel_stginfo", "menu/ok_back": "menu/lvsel_btn",
                 "menu/co-op_ttl": "menu/mlhud"}


def movie_palettes():
    """{(map, tiles) in lower case: palettes the movies show that picture with, longest first}, and MENU_PALETTES"""
    real = {p.relative_to(SRC).as_posix().lower(): p.relative_to(SRC).as_posix() for p in (SRC / "2d").rglob("*.NCLR_")}
    frames = collections.defaultdict(collections.Counter)
    for s in omv.shots().values():
        for y in s.layers:
            tracks = (y.maps, y.tiles, y.numbers[0], s.palettes[y.screen])
            times = sorted({k[0] for tr in tracks for k in tr if k[0] < s.length} | {0})
            for a, b in zip(times, times[1:] + [s.length]):
                m, t, on, pal = (omv.at(k, a)[1] if k else "" for k in tracks)
                if m and t and pal and on & 1:
                    frames[f"2d/{m}.nscr_".lower(), f"2d/{t}.ncgr_".lower()][f"2d/{pal}.nclr_".lower()] += b - a
    known = {key: [real[n] for n, _ in c.most_common() if n in real] for key, c in frames.items()}
    return (known | {(f"2d/menu/{m}.nscr_", f"2d/menu/{m}.ncgr_"): [f"2d/{pal}.NCLR_"] for m, pal in MENU_PALETTES.items()}
            | {(f"2d/{c}.ncer_", f"2d/{c}.ncgr_"): [f"2d/{pal}.NCLR_"] for c, pal in CELL_PALETTES.items()})


def with_movie_palette(pic, palettes):
    """The Picture with the palette of its movie, if the one found by its name is never up together with it."""
    known = palettes.get((pic.map.lower(), pic.tiles.lower()))
    if pic.kind == "cells" and not any(pic.map == f"2d/{c}.NCER_" for c in CELL_PALETTES):
        return pic
    if pic.kind not in ("screen", "cells") or pic.palette == "-" and pic.kind == "screen" or not known or pic.palette in known:
        return pic
    return pic._replace(palette=known[0], more=" ".join(known[1:]) or "-")


def in_shown_colours(pics, palettes):
    """The Pictures of the movies, with the first copy of a row, the one that is lettered, in the palette of a copy the movies show,
    if they never show the first one itself."""
    def up(p):
        return (p.map.lower(), p.tiles.lower()) in palettes

    shown = {}
    for p in pics:
        if up(p):
            shown.setdefault(p.id, p)
    return [p._replace(palette=shown[p.id].palette, more=shown[p.id].more)
            if p.copy == "1" and p.kind == "screen" and p.map.startswith("2d/mv/") and not up(p) and p.id in shown else p
            for p in pics]


def unshown(pics):
    """{tile file: numbers of the tiles with ink that none of these pictures shows}"""
    seen = collections.defaultdict(set)
    for p in pics:
        if p.kind not in ("tex", "model"):
            seen[p.tiles].update(shown_tiles(p).tolist())
    out = {}
    for name, shown in sorted(seen.items()):
        ink = np.flatnonzero(read_tiles(read(name)).px.any((1, 2))).tolist()
        left = [n for n in ink if n not in shown]
        if left:
            out[name] = left
    return out


def write_lists():
    index = index_pictures()
    by_sha = collections.defaultdict(list)
    for name, (sha, pic) in index.items():
        by_sha[sha].append(pic)
    group = {}  # render: (what the survey showed for its group, all renders in the group)
    for shown, render, _, _, others in table(GROUPS):
        members = [render] + (others.split("|") if others != "-" else [])
        members = [m.removesuffix(".png") for m in members]
        group.update((m, (shown, members)) for m in members)
    pics = []
    for r in table(ROWS):
        if not r[0].startswith("nested/"):
            pics += copies(r[0], index, by_sha, group)
    palettes = movie_palettes()
    pics = in_shown_colours([with_movie_palette(p, palettes) for p in pics], palettes)
    with open(PICTURES, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(Picture._fields) + "\n")
        f.writelines("\t".join(p) + "\n" for p in pics)
    with open(UNSHOWN, "w", encoding="utf-8", newline="\n") as f:
        f.write("tiles\tnumbers\n")
        f.writelines(f"{tiles}\t{' '.join(map(str, numbers))}\n" for tiles, numbers in unshown(pics).items())
    print(f"{len(pics)} pictures of {len({p.id for p in pics})} rows")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("extract", "check", "list"))
    ap.add_argument("ids", nargs="*")
    a = ap.parse_args()
    if not (SRC / "2d").is_dir():
        nitro.unpack(SRC.parent)
    if a.cmd == "extract":
        return extract(a.ids)
    return check() if a.cmd == "check" else write_lists()


if __name__ == "__main__":
    sys.exit(main())
