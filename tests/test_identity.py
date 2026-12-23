"""Unpack, compress again, rebuild: no edits give the original's bytes, and an edit changes only what it should."""
import collections
import random
import struct
import sys
from pathlib import Path

import ndspy.rom
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build
import check_rom
import ndsimage
import nitro

needs_rom = pytest.mark.skipif(not build.ROM.is_file(), reason="no dump in rom/")
LZO = "data/2d/mv/s00/KNA_01/bg9_s.NCGR_"
LZ10 = "data/2d/mv/s07/KNC_06/obj_s.NCGR_"


@pytest.fixture(scope="module")
def orig():
    return check_rom.check()[0].read_bytes()


@pytest.fixture(scope="module")
def packed(orig):
    return ndsimage.repack_all(orig)


@pytest.mark.parametrize("pack", [ndsimage.lz10, lambda d: ndsimage.lz10(d, old_tool=True), ndsimage.ozl])
def test_compressors_round_trip_on_edge_cases(pack):
    rnd = random.Random(1)
    for data in (b"", b"a", b"ab" * 3, b"\0" * 5000, rnd.randbytes(5000), bytes(rnd.choices(b"abc", k=9000))):
        assert nitro.expand(pack(data)) == data


def test_arm9_with_a_start_that_does_not_compress():
    rnd = random.Random(1)
    data = bytearray(rnd.randbytes(0x6000) + b"code" * 0x4000)
    stored = ndsimage.compress_arm9(data)
    size = struct.unpack_from("<I", stored, ndsimage.ARM9_END_WORD)[0] - ndsimage.ARM9_RAM
    assert size == len(stored) < len(data)
    data[ndsimage.ARM9_END_WORD:ndsimage.ARM9_END_WORD + 4] = stored[ndsimage.ARM9_END_WORD:ndsimage.ARM9_END_WORD + 4]
    assert stored[:0x5000] == data[:0x5000]  # left plain well past the fixed 0x4000
    assert ndsimage.decompress_code(stored) == data


@needs_rom
def test_the_compressors_are_the_originals(orig, packed):
    """Only LZO may differ, for the files where the original's level 9 beats python-lzo's level 8."""
    where = ndsimage.spans(orig)
    assert sorted(packed) == list(range(len(where)))
    tally = collections.Counter((kind, again == orig[slice(*where[i])]) for i, (_, kind, _, again) in packed.items())
    assert tally == {("BLZ", True): 7, ("raw", True): 153, ("LZO", True): 14666, ("LZO", False): 1036,
                     ("LZ10", True): 4751, ("LZ10, old tool", True): 109, ("LZ10 before leftover bytes", False): 2}


@needs_rom
def test_everything_unpacked_and_rebuilt_is_the_original(orig, packed):
    """The build's own path, with every file, the overlays and the ARM9 given to it decompressed."""
    assert ndsimage.rebuild_from(orig, packed) == orig


@needs_rom
def test_edits_move_the_rest_and_change_nothing_else(orig):
    """A grown LZO file, a grown LZ10 file, an edited overlay and an edited ARM9."""
    ids, before = ndsimage.file_ids(orig), ndsimage.spans(orig)
    rnd = random.Random(1)
    new = {n: ndsimage.unpack_file(n, orig[slice(*before[ids[n]])]) + rnd.randbytes(3000) for n in (LZO, LZ10)}
    rom = ndspy.rom.NintendoDSRom(orig)
    overlay = bytearray(rom.loadArm9Overlays([1])[1].data)
    overlay[-64:] = rnd.randbytes(64)
    arm9 = bytearray(ndsimage.decompress_code(ndsimage.stored_arm9(orig)))
    arm9[0x80000:0x80400] = rnd.randbytes(0x400)

    out = ndsimage.rebuild(orig, new, arm9=arm9, overlays={1: overlay})
    after, got = ndsimage.spans(out), ndspy.rom.NintendoDSRom(out)
    assert len(out) == len(orig)
    assert out[0x15E:0x160] == orig[0x15E:0x160]
    for name, data in new.items():
        stored = out[slice(*after[ids[name]])]
        assert ndsimage.unpack_file(name, stored) == data
        assert (stored[:4] == b"1OZL") == (name == LZO)
    edited = {1, ids[LZO], ids[LZ10]}
    assert all(out[slice(*after[i])] == orig[slice(*before[i])] for i in range(len(before)) if i not in edited)
    loaded = got.loadArm9Overlays()  # reads the compressed size from the overlay table
    assert loaded[1].data == overlay and loaded[1].compressedSize == after[1][1] - after[1][0]
    assert all(loaded[i].data == o.data for i, o in rom.loadArm9Overlays().items() if i != 1)
    arm9[ndsimage.ARM9_END_WORD:ndsimage.ARM9_END_WORD + 4] = struct.pack("<I", ndsimage.ARM9_RAM + len(got.arm9))
    assert ndsimage.decompress_code(got.arm9) == arm9
    assert (got.arm7, got.iconBanner) == (rom.arm7, rom.iconBanner)
    assert got.filenames.idOf(LZO) == ids[LZO]
    assert not out[struct.unpack_from("<I", out, 0x80)[0]:].strip(b"\xff")


@needs_rom
def test_edits_that_cannot_be_stored_are_refused(orig):
    with pytest.raises(SystemExit, match="not in the ROM"):
        ndsimage.rebuild(orig, {"data/2d/typo.NCGR_": b""})
    with pytest.raises(SystemExit, match="not in the ROM: overlay 7"):
        ndsimage.rebuild(orig, overlays={7: b""})
    with pytest.raises(SystemExit, match="must stay"):
        ndsimage.rebuild(orig, overlays={1: b""})
    with pytest.raises(SystemExit, match="too big"):
        ndsimage.rebuild(orig, {"data/sound_data.sdat": bytes(70 << 20)})
