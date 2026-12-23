"""Make or read the game's save file (DeSmuME .dsv; layout: docs/re/screens.md).

    python -X utf8 tools/debug/save.py work/saves/x.dsv --clear 0=16 --clear 1=5 [--rank S] [--score 1234567]
    python -X utf8 tools/debug/save.py --show work/saves/x.dsv
    python -X utf8 tools/debug/save.py --cases work/saves     the edited saves the phase check boots

--clear D=N: the first N stages (0-19: 16 of the story, then the 3 bonus stages) cleared at difficulty D (0 easy,
1 normal, 2 hard, 3 extra). Load one with emu.py --sav FILE. No replays: their slots stay empty.
"""
import argparse
import pathlib
import struct
import sys

MAGIC = b"--BKUPDEV HDR--\0"
STATE = 0xCF4                 # bytes of the save struct, then its CRC-16
SIZE = 0x40000                # the chip; a second copy of struct + CRC ends it, the replay index and replays lie between
MIRROR = SIZE - STATE - 2
FOOTER = (b"|<--Snip above here to create a raw sav by excluding this DeSmuME savedata footer:"
          + struct.pack("<6I", SIZE, SIZE, 5, 3, SIZE, 0) + b"|-DESMUME SAVE-|")
STORY, STAGES, DIFFS = 16, 19, 4
AREA_OF = (0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 3, 4, 5, 5, 6, 7)
RECORD = struct.Struct("<3i7H2xx2b3b6x")  # three best scores, counts, state, all good, three ranks
UNPLAYED = (-1, -1, -1, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1, -1, -1)
NO_REPLAY = bytes.fromhex("ff00ffff00000000ffffffff").ljust(0x3C, b"\0")  # an empty slot's entry in the replay index
OPEN, CLEARED = 1, 3
COUNTS = (321, 45, 6, 7, 123, 89, 10)  # 300, 100, 50, miss, best combo, geki, katsu
RANKS = "SABCD"


def crc16(data):
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = crc >> 1 ^ (0xA001 if crc & 1 else 0)
    return crc


def build(cleared=None):
    """cleared: {(stage 0-18, difficulty): (rank 0-4, score)}; the stages of an area open once the one before is done."""
    cleared = cleared or {}
    state = bytearray(struct.pack("<iiibbbb", 0, 1, 0, 0, 1, 1, 0))
    areas = [0] * DIFFS
    for d in range(DIFFS):
        done = [s for s in range(STORY) if (s, d) in cleared]
        if done:
            areas[d] = AREA_OF[min(len(done), STORY - 1)]
    for s in range(STAGES):
        for d in range(DIFFS):
            if (s, d) in cleared:
                rank, score = cleared[s, d]
                state += RECORD.pack(score, -1, -1, *COUNTS, CLEARED, 1, rank, -1, -1)
            elif s < STORY and areas[d] and AREA_OF[s] <= areas[d]:
                state += RECORD.pack(*UNPLAYED[:10], OPEN, *UNPLAYED[11:])
            else:
                state += RECORD.pack(*UNPLAYED)
    state = bytes(state + bytes(areas)).ljust(STATE, b"\0")
    assert len(state) == STATE
    state += struct.pack("<H", crc16(state))
    replays = NO_REPLAY * 20
    replays += struct.pack("<H", crc16(replays))
    raw = (MAGIC + state + replays).ljust(MIRROR, b"\xff") + state
    assert len(raw) == SIZE
    return raw + FOOTER


def read(data):
    """{(stage, difficulty): (rank, score)} of the cleared stages; ValueError when the magic, a CRC or the copy is wrong."""
    state = data[0x10:0x10 + STATE + 2]
    if data[:0x10] != MAGIC:
        raise ValueError("not this game's save")
    if crc16(state[:STATE]) != struct.unpack_from("<H", state, STATE)[0]:
        raise ValueError("bad CRC")
    if data[MIRROR:SIZE] != state:
        raise ValueError("the second copy differs")
    out = {}
    for s in range(STAGES):
        for d in range(DIFFS):
            r = RECORD.unpack_from(state, 0x10 + (s * DIFFS + d) * RECORD.size)
            if r[10] == CLEARED:
                out[s, d] = r[12], r[0]
    return out


def cleared(counts, rank=None, score=1234567):
    """counts {difficulty: stages cleared}; rank None = S to D in turn"""
    return {(s, d): ((s + d) % 5 if rank is None else rank, score) for d, n in counts.items() for s in range(n)}


# Stage 1 on easy is cleared in every case, so one RAM byte tells an accepted save from a fresh one.
CASES = {
    "stress_first": build(cleared({0: 1}, 0, 1)),
    "stress_half": build(cleared({0: 11, 1: 5})),
    "stress_finale": build(cleared({0: 14, 1: 15})),
    "stress_hard": build(cleared({0: 16, 1: 19, 2: 7})),
    "stress_everything": build(cleared({0: 19, 1: 19, 2: 19, 3: 19}, 0, 9999999)),
}


def write_cases(folder):
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in CASES.items():
        (folder / f"{name}.dsv").write_bytes(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?")
    ap.add_argument("--show")
    ap.add_argument("--cases")
    ap.add_argument("--clear", action="append", default=[], metavar="D=N")
    ap.add_argument("--rank", choices=RANKS)
    ap.add_argument("--score", type=int, default=1234567)
    a = ap.parse_args()
    if a.show:
        records = read(pathlib.Path(a.show).read_bytes())
        print(f"{len(records)} cleared, total {sum(score for _, score in records.values())}")
        for (s, d), (rank, score) in sorted(records.items()):
            print(f"stage {s + 1} difficulty {d}: {RANKS[rank]} {score}")
    elif a.cases:
        write_cases(a.cases)
    elif a.out:
        counts = {}
        for c in a.clear:
            d, n = map(int, c.split("="))
            if not (0 <= d < DIFFS and 0 <= n <= STAGES):
                sys.exit(f"--clear {c}: difficulty 0-3, stages 0-{STAGES}")
            counts[d] = n
        rank = RANKS.index(a.rank) if a.rank else None
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(build(cleared(counts, rank, a.score)))
    else:
        ap.error("give an output file, --show or --cases")


if __name__ == "__main__":
    main()
