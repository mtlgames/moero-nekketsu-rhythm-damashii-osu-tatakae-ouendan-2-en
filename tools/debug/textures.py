"""Collect what texlog.lua logged into script/textures.tsv: the format and size the game really gives its texture loader.

    python -X utf8 tools/debug/textures.py work/qa/texlog/_run

The header of texlog.lua says how to make those logs. `fits` = no means format x size is not the size of the file, so look
before trusting it. Textures that no scene loaded are not listed (printed as a count): theirs are still guesses.
"""
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "work/unpacked/data/3d"
BITS = {1: 8, 2: 2, 3: 4, 4: 8, 5: 2, 6: 8, 7: 16}  # per pixel, by DS texture format


def size(path):
    raw = path.read_bytes()
    return struct.unpack_from("<I", raw, 4)[0] if raw[:4] == b"1OZL" else len(raw)


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    files = {p.relative_to(DATA).as_posix()[:-len(".ntft_")].lower(): p for p in DATA.rglob("*.ntft_")}
    seen = {}
    for log in pathlib.Path(sys.argv[1]).glob("*/log.txt"):
        for m in re.finditer(r"^TEX (\S+) fmt (\d+) (\d+)x(\d+)", log.read_text("utf-8", "replace"), re.M):
            seen.setdefault(m[1].lower(), set()).add(tuple(map(int, m.groups()[1:])))
    rows = ["texture\tformat\twidth\theight\tfits"]
    for name in sorted(seen.keys() & files.keys()):
        real = size(files[name])
        fits = [t for t in seen[name] if t[1] * t[2] * BITS[t[0]] // 8 == real]
        for fmt, w, h in sorted(fits or seen[name]):
            rows.append(f"{name}\t{fmt}\t{w}\t{h}\t{'yes' if fits else 'no'}")
    (ROOT / "script/textures.tsv").write_text("\n".join(rows) + "\n", "utf-8", newline="\n")
    print(f"{len(rows) - 1} rows; not loaded by any scene: {len(files.keys() - seen.keys())} of {len(files)}")
    print("logged but no such file:", *sorted(seen.keys() - files.keys()) or ["none"])


if __name__ == "__main__":
    main()
