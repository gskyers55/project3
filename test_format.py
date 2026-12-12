"""Checks for the file format layer. Run: python test_format.py"""
import os
import subprocess
import sys
import tempfile

import project3 as p

failures = 0


def check(name, ok):
    global failures
    print(("pass  " if ok else "FAIL  ") + name)
    if not ok:
        failures += 1


def run(*args):
    r = subprocess.run([sys.executable, "project3.py", *args], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


tmp = tempfile.mkdtemp()
idx = os.path.join(tmp, "t.idx")

# create makes a 512-byte file with the right header
code, out, err = run("create", idx)
check("create succeeds", code == 0)
data = open(idx, "rb").read()
check("new file is exactly 512 bytes", len(data) == 512)
check("magic number is 4348PRJ3", data[:8] == b"4348PRJ3")
check("root id is 0", int.from_bytes(data[8:16], "big") == 0)
check("next block id is 1", int.from_bytes(data[16:24], "big") == 1)
check("rest of header block is zeros", data[24:] == b"\x00" * (512 - 24))

# create on an existing file fails and leaves it unchanged
code, out, err = run("create", idx)
check("create on existing file fails", code != 0 and "exists" in err)
check("existing file left unmodified", open(idx, "rb").read() == data)

# node round trip
n = p.Node(5, 2)
n.keys = [3, 9, 2 ** 64 - 1]
n.values = [30, 90, 7]
n.children = [0, 6, 7, 8] + [0] * 16
packed = n.pack()
check("packed node is 512 bytes", len(packed) == 512)
m = p.Node.unpack(packed)
check("node round trip", (m.block_id, m.parent, m.keys, m.values, m.children) ==
      (5, 2, [3, 9, 2 ** 64 - 1], [30, 90, 7], n.children))
full = p.Node(1)
full.keys = list(range(19))
full.values = list(range(100, 119))
check("full node (19 keys) round trip", p.Node.unpack(full.pack()).keys == list(range(19)))
check("keys are big-endian on disk", packed[24:32] == (3).to_bytes(8, "big"))

# header / file validation
bad = os.path.join(tmp, "bad.idx")
open(bad, "w").write("hello this is not an index")
code, out, err = run("insert", bad, "1", "2")
check("text file rejected as invalid index", code != 0 and "not a valid" in err)
open(bad, "wb").write(b"")
check("empty file rejected", run("print", bad)[0] != 0)
open(bad, "wb").write(b"4348PRJ3")
check("truncated header rejected", run("print", bad)[0] != 0)
code, out, err = run("print", os.path.join(tmp, "missing.idx"))
check("missing file gives error", code != 0 and "does not exist" in err)

# argument checking
check("unknown command fails", run("frobnicate")[0] != 0)
check("no command fails", run()[0] != 0)
check("uppercase command fails", run("CREATE", os.path.join(tmp, "u.idx"))[0] != 0)
check("create without filename fails", run("create")[0] != 0)
check("insert with non-integer key fails", "not an integer" in run("insert", idx, "abc", "5")[2])
check("insert with negative key fails", "out of range" in run("insert", idx, "-3", "5")[2])
check("insert with too-large key fails", "out of range" in run("insert", idx, str(2 ** 64), "5")[2])
check("insert with missing value fails", run("insert", idx, "5")[0] != 0)
check("load with missing csv fails", "does not exist" in run("load", idx, os.path.join(tmp, "nope.csv"))[2])
existing = os.path.join(tmp, "out.csv")
open(existing, "w").write("keep me")
check("extract refuses an existing file", "already exists" in run("extract", idx, existing)[2])
check("extract left the existing file alone", open(existing).read() == "keep me")


# strict integer parsing: int() alone would accept all of these
for bad_text in ("1_000", "+7", " 8", "\u0661\u0662", "5.0", "0x10", "", "--3"):
    code, out, err = run("search", idx, bad_text)
    check(f"key {bad_text!r} is rejected as not an integer", code == 1 and "not an integer" in err)
check("a plain number still works", "not found" in run("search", idx, "12345")[2])
check("a number with a leading zero still works", "not found" in run("search", idx, "007")[2])

print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)