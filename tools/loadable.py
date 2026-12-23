"""Which graphics files the game can load: a movie script names them, or a path string in the code or a .gui file does.

  python -X utf8 tools/loadable.py        lists the graphics files that nothing names (needs work/unpacked)

Path strings may hold printf fields (`menu/lvsel_chr%02d_%d`, `mv/%s/ED_%02d_S/bg0_m`); they are matched as patterns, so
a file listed here is certainly not named, while one left out may still be unused. Names have no extension and are
relative to data/2d or data/3d; the same string can mean either.
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "work/unpacked"
GRAPHICS = re.compile(r"\.(N[CS]\w\w_|nt\w\w_|nsbmd_)$")


def patterns():
    """One compiled pattern for all names in the ARM9, the overlays and the .gui layouts."""
    names = set()
    for p in [SRC / "arm9_dec.bin", *SRC.glob("overlay*_dec.bin"), *(SRC / "data/menu").glob("*.gui")]:
        for m in re.finditer(rb"[A-Za-z0-9_%][A-Za-z0-9_%/]{1,}(?=\0|\.N|\.nt)", p.read_bytes()):
            s = re.sub(r"^data/[23]d/", "", m[0].decode())
            if "/" in s or re.match(r"[a-z_]{3}", s) or "%" not in s:
                names.add(s)
    fields = {"s": r"[^/]+", "c": r"[^/]", "d": r"\d+", "x": r"[0-9a-f]+"}

    def regex(s):
        return "".join(re.escape(part) if i % 2 == 0 else fields[part[-1]]
                       for i, part in enumerate(re.split(r"(%\d*[scdx])", s)))
    # The code also numbers a base name itself (`%s%d`: menu/sky -> menu/sky0), hence the digits at the end.
    return re.compile("(?:" + "|".join(sorted(map(regex, names))) + r")\d*\Z", re.I)


def unnamed():
    """Graphics files (relative to data/) that no script, code string or layout names."""
    known = patterns()
    scripted = set()
    for p in (SRC / "data/mov").rglob("*.omv_"):
        scripted |= {m[0].decode().lower() for m in re.finditer(rb"mv/[A-Za-z0-9_/]+", p.read_bytes())}
    out = []
    for p in sorted((SRC / "data").rglob("*")):
        rel = p.relative_to(SRC / "data").as_posix()
        if GRAPHICS.search(rel):
            name = rel.split("/", 1)[1].split(".")[0]
            if name.lower() not in scripted and not known.match(name):
                out.append(rel)
    return out


if __name__ == "__main__":
    sys.stdout.write("\n".join(unnamed()) + "\n")
