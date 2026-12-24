"""Phase 1: the graphics inventory is well-formed, names real files and covers the survey; docs/re/ facts hold."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

KINDS = {"bubble", "sfx", "sign", "label", "system", "unclear"}


def rows():
    lines = (ROOT / "script/graphics.tsv").read_text(encoding="utf-8").splitlines()
    assert lines[0].split("\t") == ["id", "kind", "tiles", "used", "jp", "notes"]
    return [line.split("\t") for line in lines[1:]]


def test_no_file_name_leads_out_of_the_folder(tmp_path):
    from nitro import inside
    assert inside(tmp_path, "data/2d/x.NCGR_") == tmp_path / "data/2d/x.NCGR_"
    for name in ("../x", "data/../../x", "/x", "C:/x"):
        with pytest.raises(ValueError):
            inside(tmp_path, name)


@pytest.fixture(scope="module")
def rom():
    dumps = sorted((ROOT / "rom").glob("*.nds"))
    if not dumps:
        pytest.skip("no ROM in rom/")
    import ndspy.rom
    return ndspy.rom.NintendoDSRom.fromFile(str(dumps[0]))


@pytest.fixture(scope="module")
def names(rom):
    from nitro import rom_names
    return {n: i for i, n in rom_names(rom).items()}


def test_inventory_columns():
    table = rows()
    assert len(table) > 1000
    assert [r for r in table if len(r) != 6 or not all(c.strip() for c in r)] == []
    assert {r[1] for r in table} <= KINDS
    assert {r[3] for r in table} <= {"yes", "no"}
    assert len({r[0] for r in table}) == len(table)


def test_inventory_covers_every_scene_folder():
    ids = [r[0] for r in rows()]
    scenes = [f"2d/mv/s{n:02d}/" for n in range(16)] + [f"2d/mv/m{n:02d}/" for n in range(1, 6)]
    scenes += [f"2d/mv/sb{n:02d}/" for n in range(1, 4)]
    scenes += [f"2d/mv/{n}/" for n in ("misc", "preview", "rnk")]
    scenes += ["2d/menu/", "3d/menu/", "3d/mdl/map/", "nested/trial/"]
    assert [s for s in scenes if not any(i.startswith(s) for i in ids)] == []


def test_inventory_files_exist(names):
    have = {n.lower() for n in names}
    files = {t.split(":")[0] for r in rows() for t in r[2].split(" ")}
    assert [t for t in sorted(files) if f"data/{t}".lower() not in have] == []


def test_compression_headers(rom, names):
    """Every `*_` file is `1OZL` + sizes + LZO, or a bare LZ10 stream."""
    kinds = {"lzo": 0, "lz10": 0}
    for n, i in names.items():
        if n.endswith("_"):
            d = rom.files[i]
            if d[:4] == b"1OZL":
                assert struct.unpack_from("<I", d, 8)[0] + 12 == len(d), n
                kinds["lzo"] += 1
            else:
                assert d[0] == 0x10, n
                kinds["lz10"] += 1
    assert kinds == {"lzo": 15702, "lz10": 4862}


def test_download_play_strings(rom, names):
    for name, start in (("mb_tut_ttl", "もえろねっけつリズムだましい/こころえ"), ("mb_tri_dsc", "たすけをもとめるひとびとを\r\n"),
                        ("mb_btl_dsc", "チームにわかれておうえんがっせん\r\n")):
        assert rom.files[names[f"data/rom/{name}.txt"]].decode("utf-16").startswith(start)


def test_children_hold_a_narc(rom, names):
    import ndspy.codeCompression
    import ndspy.rom
    for child, at in (("tutorial", 0x65900), ("trial", 0x180880)):
        srl = ndspy.rom.NintendoDSRom(rom.files[names[f"data/rom/{child}.srl"]])
        arm9 = ndspy.codeCompression.decompress(srl.arm9)
        assert arm9[at:at + 8] == b"NARC\xfe\xff\x00\x01"
