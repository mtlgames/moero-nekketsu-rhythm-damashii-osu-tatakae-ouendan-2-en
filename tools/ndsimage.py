"""Rebuild the game image from its parts, with the original's own compressors, so no edits give the same bytes back.

  python -X utf8 tools/ndsimage.py          unpack everything, compress it again, rebuild; exit 0 if identical
  python -X utf8 tools/ndsimage.py --align 4 --out work/packed.nds    recompressed files closer together (boot test)

In the build: rebuild(orig, {"data/2d/x.NCGR_": new decompressed bytes}, arm9=new decompressed ARM9,
overlays={1: new decompressed overlay}). Needs `pip install ndspy python-lzo`. Formats: docs/re/files.md.
"""
import argparse
import collections
import concurrent.futures
import os
import struct
import sys
from pathlib import Path

import lzo
import ndspy.codeCompression
import ndspy.rom
from ndspy import _common

import nitro

ARM9_RAM = 0x02000000
ARM9_PLAIN = 0x4000        # the start of the ARM9 (secure area) is stored as is
ARM9_END_WORD = 0xB78      # module params: RAM address of the end of the compressed ARM9
FOOTER = 12                # word 0xDEC00621 and two offsets after the ARM9, not counted in its size
OVERLAYS = 7               # ARM9 overlay n is file n


class TooBig(SystemExit):
    """The image doesn't fit the cartridge."""


def _matches(data, start_dist, max_dist, overlap, farthest):
    """Greedy LZ tokens as (position, length, distance): the longest match, of those the nearest or the farthest.
    Distance 0 is a literal byte. Without `overlap`, a match may not run into the bytes it writes."""
    i, n = 0, len(data)
    search = data.find if farthest else data.rfind
    while i < n:
        lo, limit, size, dist = max(0, i - max_dist), min(18, n - i), 1, 0
        length = 3
        if i >= start_dist:
            while length <= limit:
                at = search(data[i:i + length], lo, i - start_dist + length if overlap else i)
                if at < 0:
                    break
                while length < limit and data[at + length] == data[i + length] and (overlap or at + length < i):
                    length += 1
                size, dist = length, i - at
                length += 1
        yield i, size, dist
        i += size


def _encode(data, base_dist, start_dist, max_dist, overlap, farthest):
    """(token stream, (its length, the bytes it unpacks to) at the last point where it has saved the most)."""
    out, best, flag_at, bit = bytearray(), (0, 0), 0, 0
    for pos, size, dist in _matches(data, start_dist, max_dist, overlap, farthest):
        if not bit:
            flag_at, bit = len(out), 0x80
            out.append(0)
        if dist:
            out[flag_at] |= bit
            out += ((size - 3) << 12 | (dist - base_dist)).to_bytes(2, "big")
        else:
            out.append(data[pos])
        bit >>= 1
        if pos + size - len(out) >= best[1] - best[0]:
            best = len(out), pos + size
    return out, best


def lz10(data, old_tool=False):
    """One LZ10 stream, byte for byte as the original's tool wrote it. A few files went through another tool, the
    first game's: it takes the nearest match, not the farthest, and none nearer than 4 bytes instead of 2."""
    if len(data) >= 1 << 24:
        raise ValueError("LZ10 holds less than 16 MiB")
    return bytes(b"\x10" + len(data).to_bytes(3, "little")
                 + _encode(data, 1, 4 if old_tool else 2, 4096, True, not old_tool)[0])


def ozl(data):
    """One 1OZL file. The original's tool ran LZO1X-999 at level 9; python-lzo stops at 8 (its 9), which gives the same
    bytes for 14,666 of the 15,702 files and slightly more for the others."""
    stream = lzo.compress(data, 9, False)
    return b"1OZL" + struct.pack("<II", len(data), len(stream)) + stream


def blz(data, plain=0):
    """Code -> its stored form (LZ from the end backwards), byte for byte as the original's tool. The first `plain`
    bytes stay as they are."""
    packed, (length, unpacked) = _encode(bytes(data[plain:])[::-1], 3, 3, 4098, False, False)
    # It unpacks in place, so past the point of the biggest saving it would overwrite bytes still to be read: from
    # there on the data stays plain. In the original that point is the very end.
    plain = len(data) - unpacked
    pad = -(plain + length) % 4
    size = plain + length + pad + 8
    out = bytes(data[:plain]) + packed[:length][::-1] + b"\xff" * pad
    return out + struct.pack("<II", (pad + 8) << 24 | (size - plain), len(data) - size)


def compress_arm9(data):
    out = bytearray(blz(data, ARM9_PLAIN))
    struct.pack_into("<I", out, ARM9_END_WORD, ARM9_RAM + len(out))
    return bytes(out)


def decompress_code(stored):
    """The ARM9 or an overlay, decompressed."""
    return bytes(ndspy.codeCompression.decompress(stored))


def unpack_file(name, stored):
    """A file's content: names that end in `_` are compressed."""
    return bytes(nitro.expand(stored)) if name.endswith("_") else stored


def pack_file(name, data, was):
    """The stored form of `data`, in the format of the original's stored bytes `was`; those, if the content is the same."""
    if data == unpack_file(name, was):
        return was
    if not name.endswith("_"):
        return bytes(data)
    return ozl(bytes(data)) if was[:4] == b"1OZL" else lz10(bytes(data))


def file_ids(orig):
    """{path in the ROM: file id}. The overlays have no path."""
    return {name: i for i, name in nitro.rom_names(ndspy.rom.NintendoDSRom(orig)).items()}


def spans(orig):
    """[(start, end)] of every file, by file id."""
    fat, size = struct.unpack_from("<II", orig, 0x48)
    return list(struct.iter_unpack("<II", orig[fat:fat + size]))


def stored_arm9(orig):
    at, size = struct.unpack_from("<I", orig, 0x20)[0], struct.unpack_from("<I", orig, 0x2C)[0]
    return orig[at:at + size]


def _pool():
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")  # else each process holds 600 MB of buffers for numpy's threads
    return concurrent.futures.ProcessPoolExecutor(min(max(1, (os.cpu_count() or 2) // 2), 6))


def rebuild(orig, files=None, arm9=None, overlays=None, align=512):
    """The image with `files` ({path: bytes}), `arm9` and `overlays` ({number: bytes}), all decompressed, in place of
    the originals. What isn't named keeps its stored bytes. Exits if the result doesn't fit the cartridge."""
    ids, where = file_ids(orig), spans(orig)
    unknown = sorted(set(files or {}) - set(ids)) + [f"overlay {n}" for n in overlays or {} if n not in range(OVERLAYS)]
    if unknown:
        sys.exit(f"not in the ROM: {', '.join(unknown[:5])}")
    jobs = [(name, data, orig[slice(*where[ids[name]])])
            for name, data in sorted((files or {}).items(), key=lambda j: -len(j[1]))]
    if len(jobs) > 50:
        with _pool() as pool:
            packed = list(pool.map(pack_file, *zip(*jobs), chunksize=8))
    else:
        packed = [pack_file(*j) for j in jobs]
    stored = {ids[name]: data for (name, *_), data in zip(jobs, packed)}
    table = struct.unpack_from("<I", orig, 0x50)[0]
    for n, data in (overlays or {}).items():
        size = struct.unpack_from("<I", orig, table + 32 * n + 8)[0]
        if len(data) != size:
            sys.exit(f"overlay {n} must stay {size} bytes long: its RAM slot is shared and its bss follows it")
        stored[n] = blz(data)
    return assemble(orig, stored, compress_arm9(arm9) if arm9 is not None else None, align)


def assemble(orig, stored, arm9=None, align=512):
    """Lay the image out again. `stored` ({file id: bytes}) and `arm9` are in their stored form."""
    def u32(at):
        return struct.unpack_from("<I", orig, at)[0]

    def part(field, size):
        return orig[u32(field):u32(field) + size]

    def pad(to, fill):
        out.extend(fill * (-len(out) % to))

    def add(field, data):
        pad(512, b"\0")
        struct.pack_into("<I", out, field, len(out))
        out.extend(data)

    old, new = spans(orig), {}

    def add_file(i):
        start = len(out)
        out.extend(stored[i] if i in stored else orig[slice(*old[i])])
        new[i] = start, len(out)

    out = bytearray(orig[:u32(0x20)])
    a9_size = u32(0x2C)
    if arm9 is None:
        arm9 = part(0x20, a9_size)
    struct.pack_into("<I", out, 0x2C, len(arm9))
    add(0x20, arm9 + orig[u32(0x20) + a9_size:][:FOOTER])
    table = bytearray(part(0x50, u32(0x54)))
    for i in range(OVERLAYS):
        if i in stored:  # the low 24 bits of the entry's last word are the compressed size
            word = struct.unpack_from("<I", table, 32 * i + 28)[0]
            struct.pack_into("<I", table, 32 * i + 28, word & 0xFF000000 | len(stored[i]))
    add(0x50, table)
    for i in range(OVERLAYS):
        pad(512, b"\0")
        add_file(i)
    add(0x30, part(0x30, u32(0x3C)))
    add(0x40, part(0x40, u32(0x44)))
    add(0x48, bytes(u32(0x4C)))  # the file table, filled in below
    add(0x68, part(0x68, 0x840))
    pad(512, b"\xff")
    for i in sorted(range(OVERLAYS, len(old)), key=lambda i: old[i]):  # the cartridge's order isn't the id order
        pad(align, b"\xff")
        add_file(i)
    fat = struct.unpack_from("<I", out, 0x48)[0]
    for i, span in new.items():
        struct.pack_into("<II", out, fat + 8 * i, *span)

    struct.pack_into("<I", out, 0x80, len(out))
    if len(out) > len(orig):
        raise TooBig(f"the image is {len(out) - len(orig)} bytes too big for the cartridge")
    out.extend(b"\xff" * (len(orig) - len(out)))
    if out[:0x15E] != orig[:0x15E]:
        # Flashcart menus and nds-bootstrap know a game by its header CRC, so keep it: two unused bytes make up for
        # the changed fields.
        out[0xBE:0xC0] = _crc_fill(out[:0xBE], out[0xC0:0x15E], struct.unpack_from("<H", orig, 0x15E)[0])
    return bytes(out)


def _crc_fill(head, tail, want):
    """The 2 bytes that make the CRC-16 of head + them + tail equal `want`."""
    def back(crc, bits):
        for _ in range(bits):
            crc = ((crc ^ 0xA001) << 1 | 1) if crc & 0x8000 else crc << 1
        return crc
    for b in reversed(tail):
        want = back(want, 8) ^ b
    return (back(want, 16) ^ _common.crc16(head)).to_bytes(2, "little")


def _repack(job):
    """(format, content, compressed again) of one stored file; name None is an overlay."""
    name, was = job
    if name is None:
        data = decompress_code(was)
        return "BLZ", data, blz(data)
    data = unpack_file(name, was)
    if not name.endswith("_"):
        return "raw", data, data
    if was[:4] == b"1OZL":
        again = ozl(data)
        if nitro.expand(again) != data:
            raise ValueError(f"{name}: the LZO stream does not unpack to its input")
        return "LZO", data, again
    again = lz10(data)
    if again != was and lz10(data, old_tool=True) == was:
        return "LZ10, old tool", data, was
    if again != was and was.startswith(again):  # two files end in bytes that no decompressor reads
        return "LZ10 before leftover bytes", data, again
    return "LZ10", data, again


def repack_all(orig):
    """Every file and overlay unpacked and compressed again: {file id: (path or None, format, content, stored form)}."""
    where = spans(orig)
    jobs = {i: (None, orig[slice(*where[i])]) for i in range(OVERLAYS)}
    jobs |= {i: (name, orig[slice(*where[i])]) for name, i in file_ids(orig).items()}
    order = sorted(jobs, key=lambda i: -len(jobs[i][1]))
    with _pool() as pool:
        return {i: (jobs[i][0], *res) for i, res in zip(order, pool.map(_repack, map(jobs.get, order), chunksize=16))}


def rebuild_from(orig, packed):
    """The build's own path with everything repack_all() unpacked given back to it, unedited."""
    return rebuild(orig, {name: data for name, _, data, _ in packed.values() if name},
                   decompress_code(stored_arm9(orig)), {i: packed[i][2] for i in range(OVERLAYS)})


def main():
    import check_rom
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--align", type=int, default=512, help="file alignment (the original's is 512)")
    ap.add_argument("--out", type=Path, help="write the image with every file recompressed here")
    args = ap.parse_args()
    orig = check_rom.check()[0].read_bytes()
    packed, where = repack_all(orig), spans(orig)
    tally = collections.Counter((kind, again == orig[slice(*where[i])]) for i, (_, kind, _, again) in packed.items())
    for (kind, same), n in sorted(tally.items()):
        print(f"{kind}: {n} files {'identical' if same else 'differ, same content'} when compressed again")
    if args.out:
        arm9 = compress_arm9(decompress_code(stored_arm9(orig)))
        out = assemble(orig, {i: again for i, (*_, again) in packed.items()}, arm9, args.align)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_bytes(out)
        print(f"{args.out}: used {struct.unpack_from('<I', out, 0x80)[0]:#x} of {len(out):#x}")
    out = rebuild_from(orig, packed)
    if out != orig:
        sys.exit(f"not identical: first difference at {next(i for i, (a, b) in enumerate(zip(out, orig)) if a != b):#x}")
    print("rebuilt image identical")


if __name__ == "__main__":
    main()
