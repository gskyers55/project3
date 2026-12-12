"""Checks for search and insert. Run: python test_btree.py"""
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
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def new_index(name):
    path = os.path.join(tmp, name)
    run("create", path)
    return path


def node_on_disk(path, block_id):
    with open(path, "rb") as f:
        return p.read_node(f, block_id)


def header_on_disk(path):
    with open(path, "rb") as f:
        return p.read_header(f)


tmp = tempfile.mkdtemp()

# ---- empty tree ----
idx = new_index("empty.idx")
code, out, err = run("search", idx, "5")
check("search on an empty tree reports not found", code == 1 and "not found" in err and out == "")

# ---- first insert creates the root ----
before = open(idx, "rb").read()
check("first insert succeeds", run("insert", idx, "15", "100")[0] == 0)
h = header_on_disk(idx)
check("header now points at root block 1, next block 2", (h.root, h.next_block) == (1, 2))
check("file is now 2 blocks (1024 bytes)", os.path.getsize(idx) == 1024)
root = node_on_disk(idx, 1)
check("root node holds the pair, parent 0, no children",
      (root.block_id, root.parent, root.keys, root.values) == (1, 0, [15], [100]) and root.is_leaf())
check("search finds the pair", run("search", idx, "15") == (0, "15,100", ""))

# ---- sorted order, many inserts ----
idx = new_index("sorted.idx")
keys = random.sample(range(0, 1000), 19)
for k in keys:
    assert run("insert", idx, str(k), str(k * 10))[0] == 0
check("19 random inserts all succeed", True)
root = node_on_disk(idx, 1)
check("keys are stored in sorted order on disk", root.keys == sorted(keys))
check("values stay paired with their keys", root.values == [k * 10 for k in sorted(keys)])
check("still a single node (next block is 2)", header_on_disk(idx).next_block == 2)
check("every inserted key can be found", all(run("search", idx, str(k)) == (0, f"{k},{k * 10}", "") for k in keys))
check("a key that was never inserted is not found", run("search", idx, "1000")[0] == 1)

# ---- duplicates, extremes, and a full node ----
snapshot = open(idx, "rb").read()
code, out, err = run("insert", idx, str(keys[0]), "7")
check("duplicate key is rejected", code == 1 and "already exists" in err)
check("duplicate leaves the file unchanged", open(idx, "rb").read() == snapshot)
code, out, err = run("insert", idx, "5000", "1")
check("20th insert succeeds by splitting the full root", code == 0)
h = header_on_disk(idx)
check("split made a new root (block 2) and a sibling (block 3)", (h.root, h.next_block) == (2, 4))
check("new root holds only the median key", len(node_on_disk(idx, 2).keys) == 1)
check("every key still findable after the split",
      all(run("search", idx, str(k))[0] == 0 for k in keys + [5000]))

idx = new_index("extremes.idx")
big = 2 ** 64 - 1
run("insert", idx, "0", "0")
run("insert", idx, str(big), str(big))
check("key 0 and value 0 round trip", run("search", idx, "0") == (0, "0,0", ""))
check("largest unsigned key and value round trip", run("search", idx, str(big)) == (0, f"{big},{big}", ""))

# ---- search is read-only ----
snapshot = open(idx, "rb").read()
run("search", idx, "0")
run("search", idx, "12345")
check("search does not modify the file", open(idx, "rb").read() == snapshot)

# ---- hand-built three-level-free tree: root with 3 leaf children ----
#       root(1): [10, 20]
#   leaf(2):[5]   leaf(3):[15]   leaf(4):[25]
idx = new_index("tree.idx")
with open(idx, "r+b") as f:
    r = p.Node(1); r.keys = [10, 20]; r.values = [100, 200]; r.children = [2, 3, 4] + [0] * 17
    for bid, k in ((2, 5), (3, 15), (4, 25)):
        leaf = p.Node(bid, 1); leaf.keys = [k]; leaf.values = [k * 10]
        p.write_node(f, leaf)
    p.write_node(f, r)
    p.write_header(f, p.Header(1, 5))
del r, leaf

check("search finds a key in the root", run("search", idx, "20") == (0, "20,200", ""))
check("search finds keys in every leaf",
      all(run("search", idx, str(k)) == (0, f"{k},{k * 10}", "") for k in (5, 15, 25)))
check("search misses between and beyond keys", all(run("search", idx, str(k))[0] == 1 for k in (1, 12, 22, 99)))
check("insert descends to the correct leaf (12 -> block 3)", run("insert", idx, "12", "120")[0] == 0
      and node_on_disk(idx, 3).keys == [12, 15] and node_on_disk(idx, 3).values == [120, 150])
check("insert into leftmost leaf (1 -> block 2)", run("insert", idx, "1", "10")[0] == 0
      and node_on_disk(idx, 2).keys == [1, 5])
check("insert into rightmost leaf (30 -> block 4)", run("insert", idx, "30", "300")[0] == 0
      and node_on_disk(idx, 4).keys == [25, 30])
check("root unchanged by those inserts", node_on_disk(idx, 1).keys == [10, 20])
check("header unchanged when no new node is made", (header_on_disk(idx).root, header_on_disk(idx).next_block) == (1, 5))
check("duplicate key inside a leaf is rejected", "already exists" in run("insert", idx, "12", "1")[2])

# ---- the 3-node memory limit (in-process) ----
with open(idx, "rb") as f:
    h = p.read_header(f)
p.Node.live = 0
p.Node.peak = 0
with open(idx, "r+b") as f:
    h = p.read_header(f)
    for k in (1, 5, 10, 12, 20, 25, 99):
        p.find(f, h, k)
check(f"search never held more than 2 nodes at once (peak {p.Node.peak})", p.Node.peak <= 2)
p.Node.peak = 0
with open(idx, "r+b") as f:
    h = p.read_header(f)
    p.insert_key(f, h, 13, 130)
check(f"insert never held more than 3 nodes at once (peak {p.Node.peak})", p.Node.peak <= 3)

print(f"\n{failures} failure(s)")
sys.exit(1 if failures else 0)