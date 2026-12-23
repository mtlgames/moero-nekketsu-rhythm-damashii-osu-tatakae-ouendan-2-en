"""build.py: rom/<dump> -> build/osu-tatakae-ouendan-2_en.nds. Refuses any dump not listed in rom.sha1.

No edits are inserted yet, so the rebuilt image is the original. Later phases add their files in main(). Files are
packed at 4 bytes instead of the original's 512 when the result would not fit otherwise (docs/re/files.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_rom
import ndsimage

ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "rom" / "Moero! Nekketsu Rhythm Damashii - Osu! Tatakae! Ouendan 2 (J)(Independent).nds"
OUT = ROOT / "build" / "osu-tatakae-ouendan-2_en.nds"


def build(orig, files=None):
    """The patched image for the original image `orig`; files = {path in the ROM: decompressed bytes}."""
    try:
        return ndsimage.rebuild(orig, files)
    except ndsimage.TooBig:
        return ndsimage.rebuild(orig, files, align=4)


def main():
    check_rom.check()
    out = build(ROM.read_bytes())
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(out)
    print(f"built {OUT.relative_to(ROOT).as_posix()} ({len(out)} bytes)")


if __name__ == "__main__":
    main()
