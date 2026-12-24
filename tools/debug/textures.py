"""Write script/textures.tsv: format, width and palette of every loose texture (data/3d/**/*.ntft_); the files carry none.

    python -X utf8 tools/debug/textures.py work/qa/texlog/_run

The header of texlog.lua says how to make those logs. Columns: texture (name under data/3d), DS texture format, width,
palette file beside it, source:
  loader   logged from the game's own loader. The height is what the file holds: for dlg_msg04, dlg_msg05 and tut_norm the
           loader is told a height twice that.
  look     no scene loaded it: format from the colour count, width by eye (hand-made rows; kept when this runs again)
  guess    no scene loaded it: format from the colour count, width by comparing neighbouring rows
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import nitro

DATA = ROOT / "work/unpacked/data/3d"
TABLE = ROOT / "script/textures.tsv"


def main():
    if len(sys.argv) != 2 or not pathlib.Path(sys.argv[1]).is_dir():
        sys.exit(__doc__)
    logged = {}
    for log in pathlib.Path(sys.argv[1]).glob("*/log.txt"):
        for m in re.finditer(r"^TEX (\S+) fmt (\d+) (\d+)x(\d+)", log.read_text("utf-8", "replace"), re.M):
            logged.setdefault(m[1].lower(), set()).add(tuple(map(int, m.groups()[1:])))
    old = [line.split("\t") for line in TABLE.read_text("utf-8").splitlines()[1:]]
    looked = {r[0]: r for r in old if r[4] == "look"}
    rows, unknown = [], dict(logged)
    for p in sorted(DATA.rglob("*.ntft_")):
        name = p.relative_to(DATA).as_posix()[:-len(".ntft_")]
        pal = nitro.best(p.parent.glob("*.ntfp_"), p.name.split(".")[0])
        seen = unknown.pop(name.lower(), None)
        if seen:
            # Two menus load a texture twice, once with a width that is not the file's: keep the one that fits.
            fit = {t for t in seen if t[1] * t[2] * nitro.TEX_BITS[t[0]] // 8 == p.stat().st_size}
            (fmt, width, _), = fit or seen
            rows.append([name, str(fmt), str(width), pal.name, "loader"])
        elif name in looked:
            rows.append(looked[name])
        else:
            rows.append([name, *map(str, nitro.guess_texture(p, pal)), pal.name, "guess"])
    with open(TABLE, "w", encoding="utf-8", newline="\n") as f:
        f.write("texture\tformat\twidth\tpalette\tsource\n")
        f.writelines("\t".join(r) + "\n" for r in rows)
    print(f"{len(rows)} textures: " + ", ".join(f"{sum(r[4] == s for r in rows)} {s}" for s in ("loader", "look", "guess")))
    print("logged but no such file:", *sorted(unknown) or ["none"])


if __name__ == "__main__":
    main()
