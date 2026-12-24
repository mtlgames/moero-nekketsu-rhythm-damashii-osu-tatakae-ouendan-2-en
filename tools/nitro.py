"""Read-only access to the game's files: unpack the NitroFS and render its Nitro 2D/3D graphics to PNG.

  python -X utf8 tools/nitro.py unpack [--out work/unpacked]
  python -X utf8 tools/nitro.py render [--src work/unpacked] [--out work/gfx/survey]
  python -X utf8 tools/nitro.py models [--src work/unpacked] [--out work/gfx/models]     textures inside .nsbmd files

Files whose extension ends in `_` are compressed whole (`1OZL` = LZO1X, needs `pip install python-lzo`; the rest LZ10);
they are unpacked decompressed under the same name. arm9.bin is BLZ-compressed ("backwards LZ"); unpack writes the
decompressed image as arm9_dec.bin and each ARM9 overlay as overlayN_dec.bin.

`render` writes one PNG per NSCR (screen), per NCER cell bank (all its cells in a grid) and per ntft/ntfi texture,
plus NCGR sheets no screen or bank uses. index.tsv lists: png, kind, source files, size, sha1 of the pixels, the
png it duplicates (empty for the first copy).
"""
import argparse
import collections
import concurrent.futures
import hashlib
import os
import re
import struct
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parent.parent

# Stand-in for a file whose palette lives in another folder: index * 17, repeating every 16 colours.
GREY = np.stack([np.arange(4096) % 16 * 17] * 3, 1).astype(np.uint8)

OBJ_SIZES = {
    (0, 0): (8, 8), (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
    (1, 0): (16, 8), (1, 1): (32, 8), (1, 2): (32, 16), (1, 3): (64, 32),
    (2, 0): (8, 16), (2, 1): (8, 32), (2, 2): (16, 32), (2, 3): (32, 64),
}


def rom_names(rom):
    names = {}

    def walk(folder, prefix):
        for i, name in enumerate(folder.files):
            names[folder.firstID + i] = prefix + name
        for name, sub in folder.folders:
            walk(sub, prefix + name + "/")

    walk(rom.filenames, "")
    return names


def expand(data):
    """Decompress one `*_` file: `1OZL`, u32 size, u32 packed size, LZO1X stream; or a bare LZ10 stream."""
    if data[:4] == b"1OZL":
        import lzo
        size, packed = struct.unpack_from("<II", data, 4)
        out = lzo.decompress(data[12:12 + packed], False, size)
        if len(out) != size or len(data) != 12 + packed:
            raise ValueError("1OZL header does not match its stream")
        return out
    import ndspy.lz10
    return ndspy.lz10.decompress(data)


def inside(out, name):
    """out / name; refuses a name from a game file that leads out of the folder (`..`, a drive, an absolute path)."""
    path = out / name
    if not path.resolve().is_relative_to(out.resolve()):
        raise ValueError(f"{name!r} leads out of {out}")
    return path


def unpack(out):
    import ndspy.codeCompression
    import ndspy.rom
    import check_rom
    rom = ndspy.rom.NintendoDSRom.fromFile(str(check_rom.check()[0]))
    for i, name in rom_names(rom).items():
        data = rom.files[i]
        if name.endswith("_"):
            data = expand(data)
        path = inside(out, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (out / "arm9.bin").write_bytes(rom.arm9)
    (out / "arm9_dec.bin").write_bytes(ndspy.codeCompression.decompress(rom.arm9))
    (out / "arm7.bin").write_bytes(rom.arm7)
    overlays = rom.loadArm9Overlays()
    for i, o in overlays.items():
        (out / f"overlay{i}_dec.bin").write_bytes(o.data)
        print(f"overlay {i}: file {o.fileID}, RAM {o.ramAddress:#x}, {len(o.data)} bytes, bss {o.bssSize}, "
              f"compressed {o.compressed}")
    print(f"{len(rom.files)} files -> {out}")
    for srl in sorted((out / "data/rom").glob("*.srl")):
        unpack_child(srl, out.parent / "nested" / srl.stem)


def unpack_child(srl, out):
    """A Download Play ROM (data/rom/*.srl) has no file system: its files are one NARC inside the ARM9.

    The NARC stores 2D files under names without the trailing `_`; they are written with it, as in the parent, so
    that `render --src` works on the folder. btlncchild.srl has no NARC: its data comes from the host."""
    import ndspy.codeCompression
    import ndspy.narc
    import ndspy.rom
    arm9 = bytes(ndspy.codeCompression.decompress(ndspy.rom.NintendoDSRom.fromFile(str(srl)).arm9))
    out.mkdir(parents=True, exist_ok=True)
    (out / "arm9_dec.bin").write_bytes(arm9)
    at = arm9.find(b"NARC\xfe\xff\x00\x01")
    if at < 0:
        print(f"{srl.name}: no NARC in its ARM9")
        return
    narc = ndspy.narc.NARC(arm9[at:at + struct.unpack_from("<I", arm9, at + 8)[0]])
    for i, name in rom_names(narc).items():
        data = expand(narc.files[i]) if name.endswith("_") else narc.files[i]
        if re.search(r"\.N[CS]\w\w$", name):
            name += "_"
        path = inside(out, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(f"{srl.name}: {len(narc.files)} files at ARM9 {at:#x} -> {out}")


def chunks(data):
    """{magic: chunk body} of a Nitro file (little-endian magics, as stored)."""
    head, count = struct.unpack_from("<HH", data, 0x0C)
    res, pos = {}, head
    for _ in range(count):
        magic, size = struct.unpack_from("<4sI", data, pos)
        end = pos + size
        if end < len(data) and not data[end:end + 4].isalpha():  # s02/06b/obj.NCER: size without its header
            end += 8
        res.setdefault(magic, data[pos + 8:end])
        pos = end
    return res


def bgr555(raw):
    c = np.frombuffer(raw[:len(raw) // 2 * 2], "<u2").astype(np.uint32)
    return np.stack([((c >> s) & 31) * 255 // 31 for s in (0, 5, 10)], axis=1).astype(np.uint8)


def load_nclr(path):
    ch = chunks(path.read_bytes())
    body = ch[b"TTLP"]
    size, off = struct.unpack_from("<II", body, 8)
    cols = bgr555(body[off:])
    fmt = struct.unpack_from("<I", body, 0)[0]
    pal = np.zeros((4096, 3), np.uint8)
    if b"PMCP" in ch:  # partial palette: the listed 16-colour (or 256-colour) slots only
        n, _, tab = struct.unpack_from("<HHI", ch[b"PMCP"], 0)
        slots = struct.unpack_from(f"<{n}H", ch[b"PMCP"], tab)
        step = 16 if fmt == 3 else 256
        for i, s in enumerate(slots):
            part = cols[i * step:(i + 1) * step]
            pal[s * step:s * step + len(part)] = part
    else:
        pal[:len(cols)] = cols[:4096]
    return pal


def load_ncgr(path):
    body = chunks(path.read_bytes())[b"RAHC"]
    h, w, fmt, mapping, linear, size, off = struct.unpack_from("<HHIIIII", body, 0)
    raw = np.frombuffer(body[off:off + size], np.uint8)
    if fmt == 3:
        raw = np.stack([raw & 15, raw >> 4], axis=1).reshape(-1)
    n = len(raw) // 64
    return raw[:n * 64].reshape(n, 8, 8), 4 if fmt == 3 else 8, mapping, w


def put(canvas, mask, tile, x, y, base):
    h, w = canvas.shape[:2]
    if x <= -8 or y <= -8 or x >= w or y >= h:
        return
    y0, x0, y1, x1 = max(y, 0), max(x, 0), min(y + 8, h), min(x + 8, w)
    t = tile[y0 - y:y1 - y, x0 - x:x1 - x]
    on = t != 0
    canvas[y0:y1, x0:x1][on] = t[on].astype(np.uint16) + base
    mask[y0:y1, x0:x1][on] = True


def render_nscr(path, tiles, bpp, pal):
    body = chunks(path.read_bytes())[b"NRCS"]
    w, h, kind, size = struct.unpack_from("<HHII", body, 0)
    affine8 = (kind >> 16) == 1
    ents = np.frombuffer(body[12:12 + size], np.uint8 if affine8 else "<u2").astype(np.int64)
    bw, bh, across = min(w, 256) // 8, min(h, 256) // 8, max(w // 256, 1)
    # Whole tile grid of the screen; entries come in blocks of up to 32x32 tiles.
    gh, gw = -(-h // 8), -(-w // 8)
    i = np.arange(len(ents))
    block, k = np.divmod(i, bw * bh)
    gx, gy = k % bw + block % across * 32, k // bw + block // across * 32
    t = ents if affine8 else ents & 0x3FF
    ok = (t < len(tiles)) & (gx < gw) & (gy < gh)
    ents, t, gx, gy = ents[ok], t[ok], gx[ok], gy[ok]
    px = tiles[t].astype(np.uint16)
    on = px != 0
    if not affine8:
        hf, vf = (ents & 0x400) != 0, (ents & 0x800) != 0
        px[hf] = px[hf][:, :, ::-1]
        px[vf] = px[vf][:, ::-1]
        on = px != 0
        base = (ents >> 12) * (16 if bpp == 4 else (256 if kind & 0xFFFF else 0))
        px = px + base[:, None, None].astype(np.uint16) * on
    cells, seen = np.zeros((gh, gw, 8, 8), np.uint16), np.zeros((gh, gw, 8, 8), bool)
    cells[gy, gx], seen[gy, gx] = px, on
    cv = cells.transpose(0, 2, 1, 3).reshape(gh * 8, gw * 8)[:h, :w]
    mask = seen.transpose(0, 2, 1, 3).reshape(gh * 8, gw * 8)[:h, :w]
    return to_image(cv, mask, pal)


def read_cells(path):
    body = chunks(path.read_bytes())[b"KBEC"]
    n, attr, off, mapping = struct.unpack_from("<HHII", body, 0)
    step = 16 if attr & 1 else 8
    oams = off + n * step
    cells = []
    for i in range(n):
        cnt, _, start = struct.unpack_from("<HHI", body, off + i * step)
        cells.append([struct.unpack_from("<HHH", body, oams + start + 6 * j) for j in range(cnt)])
    return cells, mapping


def cell_objs(cell):
    for a0, a1, a2 in cell:
        if (a0 >> 8) & 3 == 2:  # disabled
            continue
        w, h = OBJ_SIZES.get((a0 >> 14, a1 >> 14), (8, 8))
        y = (a0 & 0xFF) - (256 if a0 & 0x80 else 0)
        x = (a1 & 0x1FF) - (512 if a1 & 0x100 else 0)
        affine = bool(a0 & 0x100)
        if affine and a0 & 0x200:  # double-size box: the picture sits in its middle
            x, y = x + w // 2, y + h // 2
        yield x, y, w, h, a2 & 0x3FF, a2 >> 12, bool(a0 & 0x2000), \
            (not affine and bool(a1 & 0x1000)), (not affine and bool(a1 & 0x2000))


def render_cell(cell, tiles, mapping, pal):
    objs = list(cell_objs(cell))
    if not objs:
        return None
    x0, y0 = min(o[0] for o in objs), min(o[1] for o in objs)
    x1, y1 = max(o[0] + o[2] for o in objs), max(o[1] + o[3] for o in objs)
    cv, mask = np.zeros((y1 - y0, x1 - x0), np.uint16), np.zeros((y1 - y0, x1 - x0), bool)
    shift = {0: 0, 1: 1, 2: 2, 3: 3}.get(mapping & 0xFF, 0)
    for x, y, w, h, t, p, eight, hf, vf in reversed(objs):
        tw, th = w // 8, h // 8
        if mapping == 0xFF:  # 2D mapping: a 32-column (4bpp) or 16-column (8bpp) sheet
            first, stride = (t // 2 if eight else t), (16 if eight else 32)
        else:
            first, stride = (t << shift) // (2 if eight else 1), tw
        idx = first + np.arange(th)[:, None] * stride + np.arange(tw)
        px = tiles[np.minimum(idx, len(tiles) - 1)].astype(np.uint16)
        px[idx >= len(tiles)] = 0
        px = px.transpose(0, 2, 1, 3).reshape(h, w)[::-1 if vf else 1, ::-1 if hf else 1]
        on = px != 0
        view = np.s_[y - y0:y - y0 + h, x - x0:x - x0 + w]
        cv[view][on] = px[on] + (0 if eight else p * 16)
        mask[view][on] = True
    return to_image(cv, mask, pal)


def to_image(cv, mask, pal):
    rgba = np.zeros(cv.shape + (4,), np.uint8)
    rgba[..., :3] = pal[np.minimum(cv, len(pal) - 1)]
    rgba[..., 3] = mask * 255
    return Image.fromarray(rgba, "RGBA")


def grid_spots(sizes, width=512, gap=4):
    """Places for boxes of these (w, h) in rows, and the size of the whole grid: [(x, y)], w, h."""
    x = y = row = 0
    spots = []
    for w, h in sizes:
        if x and x + w > width:
            x, y, row = 0, y + row + gap, 0
        spots.append((x, y))
        x, row = x + w + gap, max(row, h)
    return spots, max(s[0] + w for s, (w, _) in zip(spots, sizes)), y + row


def grid(images):
    spots, w, h = grid_spots([im.size for im in images])
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for s, im in zip(spots, images):
        out.paste(im, s)
    return out


def best(cands, stem):
    """The candidate whose stem shares the longest prefix with `stem` (exact match first)."""
    def score(p):
        s = p.name.split(".")[0]
        n = 0
        while n < min(len(s), len(stem)) and s[n] == stem[n]:
            n += 1
        return (s == stem, n, -len(s))
    cands = sorted(cands)
    return max(cands, key=score) if cands else None


def pal_for(stem, pals):
    """Palette file of a tile/screen/cell file: `bg1_s` uses `bg_s`; else the same or the closest name."""
    m = re.match(r"([a-z]+?)\d*_([ms])$", stem)
    if m:
        for p in pals:
            if p.name.split(".")[0] == f"{m[1]}_{m[2]}":
                return p
    return best(pals, stem)


def render_4x4(raw, info, pal, w, h):
    """Format 5 (4x4 blocks, 2 bits a pixel); info = one u16 per block: palette offset / 2, mode in bits 14-15."""
    blocks = np.frombuffer(raw, "<u4")
    info = np.frombuffer(info, "<u2")
    out = np.zeros((h, w, 4), np.uint8)
    pal = np.vstack([pal, np.zeros((8, 3), np.uint8)]).astype(np.uint16)
    for i, (b, e) in enumerate(zip(blocks.tolist(), info.tolist())):
        at, mode = min((e & 0x3FFF) * 2, len(pal) - 4), e >> 14
        c = np.zeros((4, 4), np.uint16)
        c[:, 3] = 255
        c[:4, :3] = pal[at:at + 4]
        if mode in (1, 3):
            c0, c1 = pal[at], pal[at + 1]
            c[2, :3] = (c0 + c1) // 2 if mode == 1 else (c0 * 5 + c1 * 3) // 8
            c[3, :3] = 0 if mode == 1 else (c0 * 3 + c1 * 5) // 8
        if mode in (0, 1):
            c[3, 3] = 0
        idx = np.array([(b >> (2 * k)) & 3 for k in range(16)]).reshape(4, 4)
        x, y = i % (w // 4) * 4, i // (w // 4) * 4
        out[y:y + 4, x:x + 4] = c[idx]
    return Image.fromarray(out, "RGBA")


# Bits per pixel by DS texture format: 1 A3I5, 2 4 colours, 3 16 colours, 4 256 colours, 5 4x4 blocks, 6 A5I3.
TEX_BITS = {1: 8, 2: 2, 3: 4, 4: 8, 5: 2, 6: 8}


def unpack_bits(raw, bits):
    """Pixel values, lowest bits first, as the DS stores 2- and 4-bit pixels."""
    raw = np.frombuffer(raw, np.uint8)
    return np.stack([(raw >> s) & ((1 << bits) - 1) for s in range(0, 8, bits)], 1).reshape(-1)


def pack_bits(px, bits):
    px = np.asarray(px, np.uint8).reshape(-1, 8 // bits)
    return np.bitwise_or.reduce(px << np.arange(0, 8, bits, dtype=np.uint8), axis=1).astype(np.uint8).tobytes()


def texel_colours(fmt, pal):
    """RGBA of each of the 256 values a pixel of a format 1, 2, 3, 4 or 6 texture can have."""
    v = np.arange(256)
    if fmt == 1:
        index, alpha = v & 31, (v >> 5) * 36
    elif fmt == 6:
        index, alpha = v & 7, (v >> 3) * 8
    else:
        index, alpha = v, np.where(v == 0, 0, 255)
    return np.column_stack([pal[np.minimum(index, len(pal) - 1)], alpha]).astype(np.uint8)


def textures():
    """{name under data/3d: (DS texture format, width, palette file)}: script/textures.tsv. The files carry neither, so
    the table holds what the game passes to its loader (tools/debug/texlog.lua), or a guess; see its `source` column."""
    lines = (REPO / "script/textures.tsv").read_text(encoding="utf-8").splitlines()[1:]
    return {n: (int(f), int(w), pal) for n, f, w, pal, _ in (line.split("\t") for line in lines)}


def guess_texture(path, pal_path):
    """(format, width) of a texture file: the format from the colour count, the width from the look."""
    n = pal_path.stat().st_size // 2
    fmt = 2 if n <= 4 else 6 if n <= 8 else 3 if n <= 16 else 1 if n <= 32 else 4
    px = unpack_bits(path.read_bytes(), TEX_BITS[fmt])
    flat = texel_colours(fmt, bgr555(pal_path.read_bytes()))[px, :3].astype(np.int32)
    # The right width makes neighbouring rows most alike (ties: the squarest).
    widths = [w for w in (8, 16, 32, 64, 128, 256, 512) if len(px) % w == 0 and 1 / 8 <= w * w / len(px) <= 16]
    return fmt, min(widths, key=lambda w: (round(float(np.abs(np.diff(flat.reshape(-1, w, 3), axis=0)).mean()), 2),
                                           abs(np.log2(w * w / len(px)))))


def render_texture(path, pal_path):
    """The picture of a raw texture; files the table doesn't have (Download Play children) are guessed."""
    name = path.as_posix().rsplit("/3d/", 1)[-1].split(".")[0]
    fmt, width = textures().get(name, (0, 0))[:2]
    if not fmt:
        fmt, width = guess_texture(path, pal_path)
    px = unpack_bits(path.read_bytes(), TEX_BITS[fmt])
    return Image.fromarray(texel_colours(fmt, bgr555(pal_path.read_bytes()))[px].reshape(-1, width, 4), "RGBA")


NAME = re.compile(rb"mv/[A-Za-z0-9_/]+")


def omv_tracks(data):
    """Keyframe lists of file names in a movie script (.omv): [(start, end, [(time, name), ..]), ..].

    Two forms (names: 24 bytes, NUL-padded, junk after the NUL). The script's first u32 is its version:
      version 8, and the palette lists of version 9: u32 count, count * {u32 time, name}
      other lists of version 9: u32 count, count * {u32 time, u32 index}, u32 names, names * name
    """
    def u32(at):
        return struct.unpack_from("<I", data, at)[0]

    def name(at):
        return data[at:at + 24].split(b"\0")[0].decode("ascii", "replace")

    indexed = data[0] >= 9
    tracks, end = [], 0
    for m in NAME.finditer(data):
        a = m.start()
        if a < end or a < 8:
            continue
        if indexed and u32(a - 4):  # a time-keyed list starts at time 0, so this is a name count
            names = u32(a - 4)
            if names > 500 or a + names * 24 > len(data):
                continue
            for n in range(1, (a - 8) // 8 + 1):
                at = a - 8 - 8 * n
                # The index is a u16: in some scripts the word's upper half is 0xCCCC.
                keys = [struct.unpack_from("<IH", data, at + 4 + 8 * i) for i in range(n)]
                if keys[0][1] >= names:
                    break  # no longer inside a key list
                if u32(at) == n and keys[0] == (0, 0) and all(p[0] <= q[0] for p, q in zip(keys, keys[1:])):
                    end = a + names * 24
                    tracks.append((at, end, [(t, name(a + 24 * i)) for t, i in keys]))
                    break
            continue
        n = u32(a - 8)
        if not 1 <= n <= 500 or a - 4 + n * 28 > len(data):
            continue
        end = a - 4 + n * 28
        tracks.append((a - 8, end, [(u32(a - 4 + 28 * i), name(a + 28 * i)) for i in range(n)]))
    return tracks


def at_time(keys, t):
    return ([k[1] for k in keys if k[0] <= t] or [keys[0][1]])[-1]


def script_pairs(src):
    """What the movie scripts draw: {(screen, tiles, palette)}, {(cells, tiles, palette)}; names without extension."""
    mv = src / "data/2d"
    screens, cells = set(), set()
    for f in sorted((src / "data/mov").rglob("*.omv*")):
        data = f.read_bytes()
        # Sprites: three 24-byte names in a row (cells, tiles, palette), no key times. In four scripts junk has
        # overwritten the NUL behind the tiles' name (`obj_smv/`): then take the cells' name, which it repeats.
        for m in NAME.finditer(data):
            a, n = m.start(), m.group().decode()
            if (mv / (n + ".NCER_")).exists() and data[a + 24:a + 27] == data[a + 48:a + 51] == b"mv/":
                tiles, pal = (data[at:at + 24].split(b"\0")[0].decode("ascii", "replace") for at in (a + 24, a + 48))
                cells.add((n, tiles if (mv / (tiles + ".NCGR_")).exists() or not tiles.startswith(n) else n, pal))
        tracks = omv_tracks(data)
        pals = {}
        for i, (_, end, keys) in enumerate(tracks):
            name = keys[0][1]
            if (mv / (name + ".NSCR_")).exists() and i + 1 < len(tracks) and tracks[i + 1][0] == end + 1:
                tiles = tracks[i + 1][2]
                pal = pals.get(bool(re.search(r"_m[a-z]?$", name))) or pals.get(False) or pals.get(True)
                for t in sorted({k[0] for k in keys} | {k[0] for k in tiles}):
                    screens.add((at_time(keys, t), at_time(tiles, t), at_time(pal, t) if pal else ""))
            elif (mv / (name + ".NCLR_")).exists() and not pals:
                # The main screen's palette list, then the sub screen's right behind it. The main one can be a
                # placeholder from another scene, or empty (not in `tracks`): then the lone one tells by its name.
                sub = tracks[i + 1] if i + 1 < len(tracks) else (0, 0, [])
                if sub[0] == end + 1 and (mv / (sub[2][0][1] + ".NCLR_")).exists():
                    pals = {True: keys, False: sub[2]}
                else:
                    pals = {bool(re.search(r"_m[a-z]?$", name)): keys}
    return screens, cells


def save_png(out, im, rel, kind, files):
    if im is None or not np.asarray(im)[..., 3].any():
        return (rel, kind, files, "0x0", "", "(empty)")
    sha = hashlib.sha1(np.asarray(im).tobytes() + repr(im.size).encode()).hexdigest()[:16]
    p = out / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    im.save(p, compress_level=1)
    return (rel, kind, files, f"{im.width}x{im.height}", sha, "")


def render_scripted(job):
    """Render a chunk of script_pairs() entries: (src, out, [(kind, first, tiles, palette, png)])."""
    src, out, items = job
    rows, errors = [], []
    for kind, first, tiles_name, pal_name, rel in items:
        base = src / "data/2d"
        ext = ".NSCR_" if kind == "screen" else ".NCER_"
        try:
            tiles, bpp, cg_map, _ = load_ncgr(base / (tiles_name + ".NCGR_"))
            pal_path = base / (pal_name + ".NCLR_")
            pal = load_nclr(pal_path) if pal_name and pal_path.exists() else GREY
            if kind == "screen":
                im = render_nscr(base / (first + ext), tiles, bpp, pal)
            else:
                ims = [render_cell(c, tiles, 0xFF if cg_map == 0 else cg_map >> 20, pal)
                       for c in read_cells(base / (first + ext))[0]]
                ims = [i for i in ims if i]
                im = grid(ims) if ims else None
            rows.append(save_png(out, im, rel, kind, f"{first}{ext} {tiles_name}.NCGR_ {pal_name}.NCLR_"))
        except Exception as e:  # survey tool: list the file and go on
            errors.append(f"{first}{ext} + {tiles_name}: {type(e).__name__}: {e}")
    return rows, errors


def render_all(src, out):
    """Movie graphics as the scripts pair them, everything else by name; one process per core."""
    out.mkdir(parents=True, exist_ok=True)
    items = []
    for kind, pairs in zip(("screen", "cells"), script_pairs(src)):
        seen_first = collections.Counter()
        for first, tiles, pal in sorted(pairs):
            if not (src / "data/2d" / (tiles + ".NCGR_")).exists():
                continue
            seen_first[first] += 1
            n = "" if seen_first[first] == 1 else f"~{seen_first[first]}"
            items.append((kind, first, tiles, pal, f"2d/{first}{n}.{kind}.png"))
    folders = [p for p in sorted((src / "data").rglob("*")) if p.is_dir() and
               "2d/mv" not in p.relative_to(src).as_posix() and p.name != "seq"]
    drawn = {n.lower() for i in items for n in i[1:4]}  # scripts write In_02_a for the file IN_02_a
    left = sorted(p.relative_to(src / "data/2d").as_posix() for p in (src / "data/2d/mv").rglob("*.N[SC]*_")
                  if p.relative_to(src / "data/2d").as_posix().split(".")[0].lower() not in drawn)
    left_in = collections.defaultdict(set)
    for name in left:
        folder, base = name.rsplit("/", 1)
        left_in[src / "data/2d" / folder].add(base)
    rows, errors = [], []
    workers = min(max((os.cpu_count() or 2) // 2, 1), 4)  # 10 ran the 16 GB machine out of memory
    with concurrent.futures.ProcessPoolExecutor(workers) as pool:
        jobs = [pool.submit(render_scripted, (src, out, items[i::workers * 4])) for i in range(workers * 4)]
        jobs += [pool.submit(render_folder, (src, out, f, None)) for f in folders]
        jobs += [pool.submit(render_folder, (src, out, f, names)) for f, names in left_in.items()]
        for j in jobs:
            r, e = j.result()
            rows += r
            errors += e
    first_of, final = {}, []
    for r in sorted(rows):
        dup = r[5] or (first_of.get(r[4], "") if r[4] else "")
        if r[4] and not dup:
            first_of[r[4]] = r[0]
        elif r[4]:
            (out / r[0]).unlink()
        final.append(r[:5] + (dup,))
    with open(out / "index.tsv", "w", encoding="utf-8", newline="\n") as f:
        f.write("png\tkind\tfiles\tsize\tsha\tdup_of\n")
        f.writelines("\t".join(r) + "\n" for r in final)
    (out / "errors.txt").write_text("\n".join(errors) + "\n", encoding="utf-8")
    (out / "unreferenced.txt").write_text("\n".join(left) + "\n", encoding="utf-8")
    print(f"{len(left)} movie graphics files no script draws: unreferenced.txt")
    print(f"{len(final)} renders, {sum(not r[5] for r in final)} unique, {len(errors)} errors -> {out}")
    return 0


def render_folder(job):
    """Pair a non-movie folder's files by name (the ARM9 loads them by path, one stem per set).

    `only`: the file names to draw, for movie files no script draws (None: all of the folder)."""
    src, out, folder, only = job
    rows, errors = [], []

    def save(im, rel, kind, files):
        rows.append(save_png(out, im, rel, kind, files))

    folders = {folder: collections.defaultdict(list)}
    for p in sorted(folder.iterdir()):
        if p.is_file():
            folders[folder][p.suffix.rstrip("_")].append(p)
    for folder, kinds in folders.items():
        rel = folder.relative_to(src / "data").as_posix()
        used = set()
        for kind, ext in (("screen", ".NSCR"), ("cells", ".NCER")):
            for p in kinds[ext]:
                if only is not None and p.name not in only:
                    continue
                stem = p.name.split(".")[0]
                cg = best(kinds[".NCGR"], stem)
                cl = pal_for(stem, kinds[".NCLR"])
                if not cg:  # its tiles live in another folder; the .omv script names both
                    errors.append(f"{rel}/{p.name}: no tiles beside it")
                    continue
                used.add(cg)
                try:
                    tiles, bpp, _, _ = load_ncgr(cg)
                    pal = load_nclr(cl) if cl else GREY
                    if kind == "screen":
                        im = render_nscr(p, tiles, bpp, pal)
                    else:
                        cells, _ = read_cells(p)
                        # The NCER's own mapping field is often junk (0x12FDE4); the NCGR's is right:
                        # 0 = 2D, 0x10 / 0x100010 / 0x200010 = 1D with a 32 / 64 / 128 KiB range.
                        cg_map = load_ncgr(cg)[2]
                        ims = [render_cell(c, tiles, 0xFF if cg_map == 0 else cg_map >> 20, pal) for c in cells]
                        ims = [i for i in ims if i]
                        im = grid(ims) if ims else None
                    save(im, f"{rel}/{stem}.{kind}.png", kind, f"{p.name} {cg.name} {cl.name if cl else '-'}")
                except Exception as e:  # survey tool: list the file and go on
                    errors.append(f"{rel}/{p.name}: {type(e).__name__}: {e}")
        for p in kinds[".NCGR"]:
            if p in used or (only is not None and p.name not in only):
                continue
            stem = p.name.split(".")[0]
            cl = pal_for(stem, kinds[".NCLR"])
            try:
                tiles, bpp, _, w = load_ncgr(p)
                pal = load_nclr(cl) if cl else GREY
                cols = w if 0 < w <= 64 else 32
                ims = np.zeros((-(-len(tiles) // cols) * 8, cols * 8), np.uint16)
                mask = np.zeros(ims.shape, bool)
                for i, t in enumerate(tiles):
                    put(ims, mask, t, i % cols * 8, i // cols * 8, 0)
                save(to_image(ims, mask, pal), f"{rel}/{stem}.sheet.png", "sheet",
                     f"{p.name} {cl.name if cl else '-'}")
            except Exception as e:
                errors.append(f"{rel}/{p.name}: {type(e).__name__}: {e}")
        for p in kinds[".ntft"]:
            stem = p.name.split(".")[0]
            pl = best(kinds[".ntfp"], stem)
            try:
                save(render_texture(p, pl), f"{rel}/{stem}.tex.png", "tex", f"{p.name} {pl.name if pl else '-'}")
            except Exception as e:
                errors.append(f"{rel}/{p.name}: {type(e).__name__}: {e}")
    return rows, errors


def dict_entries(b, at):
    """[(name, entry bytes)] of a Nitro 3D resource dictionary."""
    num, ent = b[at + 1], at + struct.unpack_from("<H", b, at + 6)[0]
    unit, names = struct.unpack_from("<HH", b, ent)
    return [(b[ent + names + 16 * i:ent + names + 16 * i + 16].split(b"\0")[0].decode("ascii", "replace"),
             b[ent + 4 + unit * i:ent + 4 + unit * (i + 1)]) for i in range(num)]


class Slot(NamedTuple):
    """A texture inside a model: offsets into the file."""
    name: str
    fmt: int
    w: int
    h: int
    texels: int
    info: int  # format 5: its block words
    palette: int
    clear: int  # colour 0 is transparent

    @property
    def size(self):
        return self.w * self.h * {**TEX_BITS, 7: 16}[self.fmt] // 8


def model_slots(data):
    """The textures of the TEX0 block inside an .nsbmd model."""
    out = []
    for o in struct.unpack_from(f"<{struct.unpack_from('<H', data, 14)[0]}I", data, 16):
        if data[o:o + 4] != b"TEX0":
            continue
        u16 = lambda at: struct.unpack_from("<H", data, o + at)[0]  # noqa: E731
        u32 = lambda at: struct.unpack_from("<I", data, o + at)[0]  # noqa: E731
        texels, blocks, info, cols = o + u32(0x14), o + u32(0x24), o + u32(0x28), o + u32(0x38)
        pals = {n: cols + struct.unpack_from("<H", e)[0] * 8 for n, e in dict_entries(data, o + u16(0x34))}
        for name, e in dict_entries(data, o + u16(0x0E)):
            p = struct.unpack_from("<I", e)[0]
            at, w, h, fmt = (p & 0xFFFF) * 8, 8 << (p >> 20 & 7), 8 << (p >> 23 & 7), p >> 26 & 7
            # A model with only direct-colour textures (format 7) has no palette at all.
            pal_at = max(((n.startswith(name), len(os.path.commonprefix([n, name])), -len(n), at)
                          for n, at in pals.items()), default=(cols,))[-1]
            out.append(Slot(name, fmt, w, h, (blocks if fmt == 5 else texels) + at, info + at // 2, pal_at, p >> 29 & 1))
    return out


def slot_palette(data, slot):
    pal = np.zeros((16384, 3), np.uint8)
    part = bgr555(data[slot.palette:slot.palette + 32768])
    pal[:len(part)] = part
    return pal


def slot_colours(data, slot):
    """RGBA of the 256 values a pixel of a slot (not of format 5 or 7) can have."""
    rgba = texel_colours(slot.fmt, slot_palette(data, slot))
    if slot.fmt in (2, 3, 4) and not slot.clear:
        rgba[0, 3] = 255
    return rgba


def model_textures(data):
    """[(name, format, image)] of the TEX0 block inside an .nsbmd model."""
    out = []
    for s in model_slots(data):
        raw = data[s.texels:s.texels + s.size]
        if s.fmt == 7:
            im = Image.fromarray(np.dstack([bgr555(raw).reshape(s.h, s.w, 3), np.full((s.h, s.w), 255, np.uint8)]), "RGBA")
        elif s.fmt == 5:
            im = render_4x4(raw, data[s.info:s.info + s.size // 2], slot_palette(data, s), s.w, s.h)
        else:
            im = Image.fromarray(slot_colours(data, s)[unpack_bits(raw, TEX_BITS[s.fmt])].reshape(s.h, s.w, 4), "RGBA")
        out.append((s.name, s.fmt, im))
    return out


def render_models(src, out):
    """One PNG per different texture of the 3D models: <model>/<texture>.png; index.tsv names every model with it."""
    seen = {}
    for f in sorted((src / "data").rglob("*.nsbmd*")):
        model = f.relative_to(src / "data").as_posix().split(".")[0]
        for name, fmt, im in model_textures(f.read_bytes()):
            key = hashlib.sha1(im.tobytes() + repr(im.size).encode()).hexdigest()
            if key not in seen:
                seen[key] = [f"{model}/{name}.png", fmt, im.size, []]
                path = inside(out, f"{model}/{name}.png")
                path.parent.mkdir(parents=True, exist_ok=True)
                im.save(path, compress_level=1)
            seen[key][3].append(f"{model}:{name}")
    with open(out / "index.tsv", "w", encoding="utf-8", newline="\n") as f:
        f.write("png\tformat\tsize\ttextures\n")
        f.writelines(f"{p}\t{fmt}\t{s[0]}x{s[1]}\t{' '.join(m)}\n" for p, fmt, s, m in seen.values())
    print(f"{len(seen)} different textures -> {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("unpack")
    p.add_argument("--out", type=Path, default=REPO / "work/unpacked")
    p = sub.add_parser("render")
    p.add_argument("--src", type=Path, default=REPO / "work/unpacked")
    p.add_argument("--out", type=Path, default=REPO / "work/gfx/survey")
    p = sub.add_parser("models")
    p.add_argument("--src", type=Path, default=REPO / "work/unpacked")
    p.add_argument("--out", type=Path, default=REPO / "work/gfx/models")
    a = ap.parse_args()
    if a.cmd == "unpack":
        return unpack(a.out)
    if a.cmd == "models":
        return render_models(a.src, a.out)
    return render_all(a.src, a.out)


if __name__ == "__main__":
    sys.exit(main())
