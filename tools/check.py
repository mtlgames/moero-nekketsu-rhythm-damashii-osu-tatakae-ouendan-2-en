"""check.py: the repo's one-command check (tests + lint). The pre-commit hook runs it; exit non-zero fails the commit.

Runs every file of tests/ in a pytest of its own, five at a time (tests that need the ROM skip when rom/ is absent). The
long ones start processes of their own; each held 670 MB, nearly all of it numpy's buffers for a thread per core, and Windows
ran out of memory (MemoryError, or OSError 22 on reading a small file). With one thread it is 60 MB. Keep it under two minutes."""
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def run(test):
    return subprocess.run([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "-p", "no:cacheprovider", str(test)], cwd=ROOT,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")


def main():
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    data = ROOT / "work/unpacked"
    if any((ROOT / "rom").glob("*.nds")) and not (data / "data/2d").is_dir():
        import nitro
        nitro.unpack(data)  # once, before several test files want it
    long = ("test_pictures", "test_identity", "test_extract", "test_insert", "test_scope", "test_script")  # first
    tests = sorted((ROOT / "tests").glob("test_*.py"), key=lambda p: (p.stem not in long, p.name))
    failed = []
    with ThreadPoolExecutor(5) as pool:
        for test, done in zip(tests, pool.map(run, tests)):
            print(f"{test.name}: {done.stdout.strip().splitlines()[-1] if done.returncode == 0 else done.stdout}", flush=True)
            if done.returncode:
                failed.append(test.name)
    print("failed: " + ", ".join(failed) if failed else f"{len(tests)} test files passed")
    return 1 if failed or not tests else 0


if __name__ == "__main__":
    sys.exit(main())
