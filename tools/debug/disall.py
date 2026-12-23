"""Disassemble the ARM9 and every overlay to work/dis/*.txt, with literal-pool values and strings in the margin, for grep.

    python -X utf8 tools/debug/disall.py

Needs `tools/nitro.py unpack` and `pip install capstone`.
"""
import pathlib
import struct

import capstone

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SRC = ROOT / "work/unpacked"
OUT = ROOT / "work/dis"
IMAGES = [("arm9", 0x02000000, "arm9_dec.bin")]
IMAGES += [(f"ov{i}", 0x020A80A0 if i < 5 else 0x020B0CC0, f"overlay{i}_dec.bin") for i in range(7)]


def text_at(data, image, addr):
    """The string at addr, looked up in the image itself, then in the ARM9."""
    for name in dict.fromkeys([image, "arm9"]):
        base, raw = data[name]
        if base <= addr < base + len(raw):
            s = raw[addr - base:addr - base + 80].split(b"\x00")[0]
            if len(s) >= 3 and all(32 <= c < 127 or c == 10 for c in s):
                return repr(s.decode())
    return ""


def literal(word, addr):
    """Address a pc-relative LDR reads, or None."""
    if word & 0x0F7F0000 != 0x051F0000 or word >> 28 == 15:
        return None
    off = word & 0xFFF
    return addr + 8 + (off if word & 0x800000 else -off)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM)
    data = {n: (b, (SRC / f).read_bytes()) for n, b, f in IMAGES}
    for name, (base, raw) in data.items():
        words = struct.unpack(f"<{len(raw) // 4}I", raw[:len(raw) & ~3])
        pool = {literal(w, base + 4 * i) for i, w in enumerate(words)}
        lines = []
        for i, w in enumerate(words):
            a = base + 4 * i
            if a in pool:
                lines.append(f"{a:08X} .word {w:08X} {text_at(data, name, w)}")
                continue
            ins = next(md.disasm(raw[4 * i:4 * i + 4], a), None)
            if ins is None:
                lines.append(f"{a:08X} .data {w:08X}")
                continue
            line = f"{a:08X} {ins.mnemonic} {ins.op_str}"
            at = literal(w, a)
            if at is not None and 0 <= at - base < 4 * len(words) and at % 4 == 0:
                v = words[(at - base) // 4]
                line += f" ; ={v:08X} {text_at(data, name, v)}"
            lines.append(line)
        (OUT / f"{name}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(name, len(lines))


if __name__ == "__main__":
    main()
