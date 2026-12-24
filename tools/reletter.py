"""Change single lines of gfx/letters/*.tsv from a list, so that no tab gets lost and a line that doesn't match stops the run.

  python -X utf8 tools/reletter.py text FILE   lines `id<TAB>old text<TAB>new text`: the words, in every scene that letters the id
  python -X utf8 tools/reletter.py rows FILE   lines `id<TAB>op<TAB>old where<TAB>new where[<TAB>new style]`: the place, the style
Nothing is written unless every line matches. Then: tools/preview.py check SCENE."""
import argparse
import sys
from pathlib import Path

LETTERS = Path(__file__).resolve().parents[1] / "gfx/letters"


def change(files, what, line):
    """Apply one line to the rows of all files (id, op, where, style, text)."""
    if what == "text":
        i, old, new = line.split("\t")
        hits = [r for rows in files.values() for r in rows if r[0] == i and r[1] == "text" and r[4] == old]
        for r in hits:
            r[4] = new
        return bool(hits)
    i, op, old, new, *style = line.split("\t")
    hits = [r for rows in files.values() for r in rows if r[:3] == [i, op, old]]
    if len(hits) == 1:
        hits[0][2:4] = [new, *(style or hits[0][3:4])]
    return len(hits) == 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["text", "rows"])
    ap.add_argument("file", type=Path)
    a = ap.parse_args()
    before = {p: p.read_text(encoding="utf-8") for p in sorted(LETTERS.glob("*.tsv"))}
    files = {p: [r.split("\t") for r in t.split("\n")] for p, t in before.items()}
    bad = [line for line in a.file.read_text(encoding="utf-8").splitlines() if not change(files, a.what, line)]
    if bad:
        sys.exit("no line (or more than one) matches, nothing written:\n" + "\n".join(bad))
    for p, rows in files.items():
        after = "\n".join("\t".join(r) for r in rows)
        if after != before[p]:
            p.write_text(after, encoding="utf-8", newline="\n")
            print("changed", p.name)


if __name__ == "__main__":
    main()
