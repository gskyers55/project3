"""Checks splitting, load, print, and extract on larger trees. Run: python test_tree.py"""
import os
import random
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


def verify_tree(path):
    """Return a list of structural problems (empty = a valid B-tree). Also returns the depth."""
    problems = []
    with open(path, "rb") as f:
        header = p.read_header(f)
        size = os.path.getsize(path)
        if size != header.next_block * 512:
            problems.append(f"file size {size} != next_block {header.next_block} * 512")
        if header.root == 0:
            return problems, 0
        seen = set()
        leaf_depths = set()

        def visit(block_id, parent_id, low, high, depth):
            if block_id in seen:
                problems.append(f"block {block_id} reached twice")
                return
            seen.add(block_id)
            node = p.read_node(f, block_id)
            if node.block_id != block_id:
                problems.append(f"block {block_id} stores id {node.block_id}")
            if node.parent != parent_id:
                problems.append(f"block {block_id} has parent {node.parent}, expected {parent_id}")
            n = len(node.keys)
            minimum = 1 if parent_id == 0 else p.DEGREE - 1
            if not (minimum <= n <= p.MAX_KEYS):
                problems.append(f"block {block_id} has {n} keys")
            if node.keys != sorted(set(node.keys)):
                problems.append(f"block {block_id} keys not strictly increasing")
            if node.keys and ((low is not None and node.keys[0] <= low) or (high is not None and node.keys[-1] >= high)):
                problems.append(f"block {block_id} keys outside the range its parent allows")
            if node.is_leaf():
                leaf_depths.add(depth)
                if any(node.children):
                    problems.append(f"leaf block {block_id} has child pointers")
            else:
                kids = node.children[:n + 1]
                if 0 in kids or any(node.children[n + 1:]):
                    problems.append(f"block {block_id} has wrong number of children")
                bounds = [low] + node.keys + [high]
                for j, kid in enumerate(kids):
                    visit(kid, block_id, bounds[j], bounds[j + 1], depth + 1)

        visit(header.root, 0, None, None, 1)
        if len(leaf_depths) > 1:
            problems.append(f"leaves at different depths {sorted(leaf_depths)}")
        if len(seen) != header.next_block - 1:
            problems.append(f"{len(seen)} nodes reachable but {header.next_block - 1} blocks used")
        return problems, max(leaf_depths) if leaf_depths else 0


tmp = tempfile.mkdtemp()


def build(name, keys):
    """Insert keys in-process (fast). Returns (path, peak nodes held at once)."""
    path = os.path.join(tmp, name)
    run("create", path)
    p.Node.live = 0
    p.Node.peak = 0
    with open(path, "r+b") as f:
        header = p.read_header(f)
        for k in keys:
            p.insert_key(f, header, k, k * 3)
    return path, p.Node.peak


def walked(path):
    with open(path, "rb") as f:
        return list(p.walk(f, p.read_header(f)))


cases = {
    "ascending 25": list(range(25)),
    "ascending 400": list(range(400)),
    "descending 400": list(range(400, 0, -1)),
    "random 400": random.sample(range(10 ** 6), 400),
    "ascending 3000 (deep)": list(range(3000)),
    "random 3000 (deep)": random.sample(range(10 ** 9), 3000),
}
for name, keys in cases.items():
    try:
        path, peak = build(name.split()[0] + str(len(keys)) + ".idx", keys)
        check(f"{name}: never more than 3 nodes in memory (peak {peak})", peak <= 3)
        problems, depth = verify_tree(path)
        check(f"{name}: valid B-tree (depth {depth})", not problems)
        for prob in problems[:3]:
            print("      ", prob)
        got = walked(path)
        check(f"{name}: walk returns every pair in order", got == [(k, k * 3) for k in sorted(keys)])
        del got
    except Exception as e:                     # a crash is a failure, not the end of the run
        check(f"{name}: raised {type(e).__name__}: {e}", False)

try:
    check("a tree with 4 or more levels was built", verify_tree(os.path.join(tmp, "ascending3000.idx"))[1] >= 4)
except Exception as e:
    check(f"4-level tree check raised {type(e).__name__}", False)

# ---- print and extract through the real commands ----
keys = random.sample(range(100000), 500)
path, _ = build("cli.idx", keys)
expected = "".join(f"{k},{k * 3}\n" for k in sorted(keys))
code, out, err = run("print", path)
check("print outputs every pair, sorted, as key,value", code == 0 and out == expected)
outfile = os.path.join(tmp, "out.csv")
code, out, err = run("extract", path, outfile)
check("extract writes the same lines", code == 0 and open(outfile).read() == expected)
check("extract refuses to overwrite", run("extract", path, outfile)[0] == 1)
empty = os.path.join(tmp, "empty.idx")
run("create", empty)
check("print on an empty tree prints nothing", run("print", empty) == (0, "", ""))

# ---- load ----
csv = os.path.join(tmp, "in.csv")
pairs = [(k, random.randint(0, 10 ** 6)) for k in random.sample(range(10 ** 6), 700)]
open(csv, "w", encoding="utf-8").write("".join(f"{k},{v}\n" for k, v in pairs))
loaded = os.path.join(tmp, "loaded.idx")
run("create", loaded)
code, out, err = run("load", loaded, csv)
check("load succeeds", code == 0)
check("loaded tree is a valid B-tree", not verify_tree(loaded)[0])
check("print shows exactly the loaded pairs", run("print", loaded)[1] == "".join(f"{k},{v}\n" for k, v in sorted(pairs)))
check("search finds a loaded pair", run("search", loaded, str(pairs[5][0])) == (0, f"{pairs[5][0]},{pairs[5][1]}\n", ""))

# load: bad input leaves the index untouched
snapshot = open(loaded, "rb").read()
bad = os.path.join(tmp, "bad.csv")
open(bad, "w").write("1,2\n3,four\n5,6\n")
code, out, err = run("load", loaded, bad)
check("malformed csv line is reported with its line number", code == 1 and "line 2" in err)
check("malformed csv leaves the index unchanged (nothing half-loaded)", open(loaded, "rb").read() == snapshot)
open(bad, "w").write("1,2,3\n")
check("line with three fields is rejected", run("load", loaded, bad)[0] == 1)
open(bad, "w").write("-4,2\n")
check("negative key in csv is rejected", "out of range" in run("load", loaded, bad)[2])

# load: duplicates, blank lines, BOM, spaces
dup = os.path.join(tmp, "dup.csv")
fresh = os.path.join(tmp, "fresh.idx")
run("create", fresh)
open(dup, "w", encoding="utf-8-sig").write("10,100\n\n 20 , 200 \n10,999\n30,300\n")
code, out, err = run("load", fresh, dup)
check("duplicate in csv is skipped with a warning and exit status 1", code == 1 and "line 4" in err)
check("the rest of the file still loaded (BOM, blank line, spaces handled)",
      run("print", fresh)[1] == "10,100\n20,200\n30,300\n")
check("original value kept for the duplicated key", run("search", fresh, "10")[1] == "10,100\n")

# load into an index that already has data
code, out, err = run("load", path, csv)
overlap = {k for k, _ in pairs} & set(keys)         # random keys can collide with existing ones
check("load into a populated index works (status 1 only if keys overlapped)",
      code == (1 if overlap else 0) and not verify_tree(path)[0])
check("loaded + existing pairs are all there",
      len(run("print", path)[1].splitlines()) == len(set(keys) | {k for k, _ in pairs}))


# ---- print piped into a reader that quits early must not crash ----
proc = subprocess.Popen([sys.executable, "project3.py", "print", path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
first = proc.stdout.readline()
proc.stdout.close()
errtext = proc.stderr.read()
proc.wait()
check("print into a closed pipe prints no traceback", "Traceback" not in errtext and first.strip() != "")

print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)