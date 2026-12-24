"""The game's few real strings (docs/re/text.md) <-> script/strings.tsv.

  python -X utf8 tools/romtext.py extract   fill the jp column of script/strings.tsv from the ROM (keeps en and notes)

script/strings.tsv: id; place (`banner`, or the path of a text file in the ROM); offset in it (hex); size: the most bytes the
slot (banner) or the whole file can have; jp; en; notes. Line breaks are written \\n and \\r\\n, as the game stores them.
banner_1..6 are the title in the six banner languages. A text file is UTF-16 with a byte order mark and no NUL.
"""
import argparse
import struct
import sys
from pathlib import Path

import build
import check_rom
import nitro

TABLE = Path(__file__).resolve().parent.parent / "script/strings.tsv"
COLUMNS = ["id", "place", "offset", "size", "jp", "en", "notes"]
BANNER = 0x68  # header field: banner offset
BANNER_CRC = 0x20, 0x840  # the part its CRC (at +2) covers
BOM = b"\xff\xfe"


def rows():
    lines = TABLE.read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == COLUMNS
    return [dict(zip(COLUMNS, line.split("\t"), strict=True)) for line in lines[1:]]


def english():
    """{id: English text} of the strings that have one."""
    return {r["id"]: r["en"] for r in rows() if r["en"]}


def decode(raw):
    text = raw.removeprefix(BOM).decode("utf-16-le")
    return text.split("\0")[0].replace("\r", "\\r").replace("\n", "\\n")


def encode(text, size, place="banner"):
    """The slot's bytes, zero-filled behind the text; for a text file all of the file."""
    raw = text.replace("\\r", "\r").replace("\\n", "\n").encode("utf-16-le")
    raw = raw + b"\0\0" if place == "banner" else BOM + raw
    if len(raw) > size:
        raise ValueError(f"{text!r}: {len(raw)} bytes, room for {size}")
    return raw.ljust(size, b"\0") if place == "banner" else raw


def crc16(data):
    c = 0xFFFF
    for b in data:
        c ^= b
        for _ in range(8):
            c = c >> 1 ^ (0xA001 if c & 1 else 0)
    return c


def write(place, data, texts):
    """`data` (the banner or a text file) with {id: text} written into it."""
    for r in rows():
        if r["place"] == place and r["id"] in texts:
            at, size = int(r["offset"], 16), int(r["size"])
            new = encode(texts[r["id"]], size, place)
            data = data[:at] + new + data[at + size:] if place == "banner" else new
    if place == "banner":
        data = data[:2] + struct.pack("<H", crc16(data[slice(*BANNER_CRC)])) + data[4:]
    return data


def places(image):
    """{place: bytes} of a ROM image."""
    import ndspy.rom
    at = struct.unpack_from("<I", image, BANNER)[0]
    rom = ndspy.rom.NintendoDSRom(image)
    ids = {name: i for i, name in nitro.rom_names(rom).items()}
    files = {r["place"] for r in rows()} - {"banner"}
    return {"banner": image[at:at + BANNER_CRC[1]], **{f: bytes(rom.files[ids[f]]) for f in sorted(files)}}


def extract():
    check_rom.check()
    data = places(build.ROM.read_bytes())
    table = rows()
    for r in table:
        at = int(r["offset"], 16)
        r["jp"] = decode(data[r["place"]][at:at + int(r["size"])])
    with open(TABLE, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(COLUMNS) + "\n")
        f.writelines("\t".join(r[c] for c in COLUMNS) + "\n" for r in table)
    print(f"{len(table)} strings -> script/strings.tsv")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("extract",))
    ap.parse_args()
    sys.exit(extract())
