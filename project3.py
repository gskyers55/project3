import os
import sys

BLOCK_SIZE = 512
MAGIC = b"4348PRJ3"
DEGREE = 10
MAX_KEYS = 2 * DEGREE - 1       # 19 key/value pairs per node
MAX_CHILDREN = 2 * DEGREE       # 20 child pointers per node
INT_SIZE = 8
MAX_UINT = 2 ** 64 - 1


class IndexFileError(Exception):
    """Raised for any problem with an index file or its contents."""


# ---------- 8-byte big-endian integers ----------

def to_bytes(n):
    return n.to_bytes(INT_SIZE, "big")


def from_bytes(data):
    return int.from_bytes(data, "big")


# ---------- header (block 0) ----------

class Header:
    def __init__(self, root=0, next_block=1):
        self.root = root                # block id of the root, 0 if the tree is empty
        self.next_block = next_block    # block id where the next new node goes

    def pack(self):
        data = MAGIC + to_bytes(self.root) + to_bytes(self.next_block)
        return data + b"\x00" * (BLOCK_SIZE - len(data))

    @staticmethod
    def unpack(data):
        if len(data) < 3 * INT_SIZE or data[:8] != MAGIC:
            raise IndexFileError("not a valid index file")
        root = from_bytes(data[8:16])
        next_block = from_bytes(data[16:24])
        if next_block < 1 or root >= next_block:
            raise IndexFileError("not a valid index file")
        return Header(root, next_block)


# ---------- node ----------

class Node:
    live = 0        # how many Node objects exist right now
    peak = 0        # the most that have existed at once (the spec allows 3)

    def __init__(self, block_id, parent=0):
        Node.live += 1
        Node.peak = max(Node.peak, Node.live)
        self.block_id = block_id
        self.parent = parent
        self.keys = []
        self.values = []
        self.children = [0] * MAX_CHILDREN

    def __del__(self):
        Node.live -= 1

    def is_leaf(self):
        return self.children[0] == 0

    def pack(self):
        n = len(self.keys)
        keys = self.keys + [0] * (MAX_KEYS - n)
        values = self.values + [0] * (MAX_KEYS - n)
        data = to_bytes(self.block_id) + to_bytes(self.parent) + to_bytes(n)
        data += b"".join(to_bytes(k) for k in keys)
        data += b"".join(to_bytes(v) for v in values)
        data += b"".join(to_bytes(c) for c in self.children)
        return data + b"\x00" * (BLOCK_SIZE - len(data))

    @staticmethod
    def unpack(data):
        block_id = from_bytes(data[0:8])
        parent = from_bytes(data[8:16])
        n = from_bytes(data[16:24])
        if n > MAX_KEYS:
            raise IndexFileError("corrupt node: too many keys")
        node = Node(block_id, parent)
        pos = 24
        keys = [from_bytes(data[pos + 8 * i: pos + 8 * i + 8]) for i in range(MAX_KEYS)]
        pos += 8 * MAX_KEYS
        values = [from_bytes(data[pos + 8 * i: pos + 8 * i + 8]) for i in range(MAX_KEYS)]
        pos += 8 * MAX_KEYS
        node.children = [from_bytes(data[pos + 8 * i: pos + 8 * i + 8]) for i in range(MAX_CHILDREN)]
        node.keys = keys[:n]
        node.values = values[:n]
        return node


# ---------- reading and writing blocks ----------

def read_block(f, block_id):
    f.seek(block_id * BLOCK_SIZE)
    data = f.read(BLOCK_SIZE)
    if len(data) < BLOCK_SIZE:
        raise IndexFileError("not a valid index file (file too short)")
    return data


def write_block(f, block_id, data):
    f.seek(block_id * BLOCK_SIZE)
    f.write(data)
    f.flush()


def read_header(f):
    f.seek(0)
    return Header.unpack(f.read(BLOCK_SIZE))


def write_header(f, header):
    write_block(f, 0, header.pack())


def read_node(f, block_id):
    return Node.unpack(read_block(f, block_id))


def write_node(f, node):
    write_block(f, node.block_id, node.pack())


# ---------- opening and validating ----------

def open_index(path):
    """Open an existing, valid index file. Returns (file, header)."""
    if not os.path.isfile(path):
        raise IndexFileError(f"index file '{path}' does not exist")
    try:
        f = open(path, "r+b")
    except OSError as e:
        raise IndexFileError(f"cannot open '{path}': {e.strerror}")
    try:
        header = read_header(f)
    except IndexFileError:
        f.close()
        raise IndexFileError(f"'{path}' is not a valid index file")
    return f, header


# ---------- argument helpers ----------

def parse_uint(text, name):
    try:
        n = int(text)
    except ValueError:
        raise IndexFileError(f"{name} '{text}' is not an integer")
    if n < 0 or n > MAX_UINT:
        raise IndexFileError(f"{name} '{text}' is out of range (0 to {MAX_UINT})")
    return n


def need_args(args, count, usage):
    if len(args) != count:
        raise IndexFileError(f"usage: {usage}")


# ---------- searching and inserting ----------

def position_in(node, key):
    """Index of the first key in the node that is >= key (len(keys) if none)."""
    i = 0
    while i < len(node.keys) and key > node.keys[i]:
        i += 1
    return i


def find(f, header, key):
    """Return the value stored for key, or None. Holds one node at a time."""
    if header.root == 0:
        return None
    node = read_node(f, header.root)
    while True:
        i = position_in(node, key)
        if i < len(node.keys) and node.keys[i] == key:
            return node.values[i]
        if node.is_leaf():
            return None
        node = read_node(f, node.children[i])


def insert_key(f, header, key, value):
    """Insert a key that is known not to be in the tree yet (no splitting yet)."""
    if header.root == 0:                        # empty tree: the first node becomes the root
        node = Node(header.next_block)
        node.keys = [key]
        node.values = [value]
        write_node(f, node)
        header.root = node.block_id
        header.next_block += 1
        write_header(f, header)
        return

    node = read_node(f, header.root)
    if len(node.keys) == MAX_KEYS:
        raise IndexFileError("the root is full and splitting is not implemented yet")
    while True:
        i = position_in(node, key)
        if node.is_leaf():
            node.keys.insert(i, key)
            node.values.insert(i, value)
            write_node(f, node)
            return
        child = read_node(f, node.children[i])
        if len(child.keys) == MAX_KEYS:
            raise IndexFileError("a node on the path is full and splitting is not implemented yet")
        node = child


# ---------- commands ----------

def cmd_create(args):
    need_args(args, 1, "project3 create <indexfile>")
    path = args[0]
    try:
        f = open(path, "xb")            # 'x' fails if the file already exists, leaving it untouched
    except FileExistsError:
        raise IndexFileError(f"file '{path}' already exists")
    except OSError as e:
        raise IndexFileError(f"cannot create '{path}': {e.strerror}")
    with f:
        f.write(Header().pack())


def cmd_insert(args):
    need_args(args, 3, "project3 insert <indexfile> <key> <value>")
    key = parse_uint(args[1], "key")
    value = parse_uint(args[2], "value")
    f, header = open_index(args[0])
    try:
        if find(f, header, key) is not None:
            raise IndexFileError(f"key {key} already exists")
        insert_key(f, header, key, value)
    finally:
        f.close()


def cmd_search(args):
    need_args(args, 2, "project3 search <indexfile> <key>")
    key = parse_uint(args[1], "key")
    f, header = open_index(args[0])
    try:
        value = find(f, header, key)
    finally:
        f.close()
    if value is None:
        raise IndexFileError(f"key {key} not found")
    print(f"{key},{value}")


def cmd_load(args):
    need_args(args, 2, "project3 load <indexfile> <csvfile>")
    f, header = open_index(args[0])
    f.close()
    if not os.path.isfile(args[1]):
        raise IndexFileError(f"csv file '{args[1]}' does not exist")
    raise IndexFileError("load is not implemented yet")


def cmd_print(args):
    need_args(args, 1, "project3 print <indexfile>")
    f, header = open_index(args[0])
    f.close()
    raise IndexFileError("print is not implemented yet")


def cmd_extract(args):
    need_args(args, 2, "project3 extract <indexfile> <outputfile>")
    f, header = open_index(args[0])
    f.close()
    if os.path.exists(args[1]):
        raise IndexFileError(f"output file '{args[1]}' already exists")
    raise IndexFileError("extract is not implemented yet")


COMMANDS = {
    "create": cmd_create,
    "insert": cmd_insert,
    "search": cmd_search,
    "load": cmd_load,
    "print": cmd_print,
    "extract": cmd_extract,
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print("usage: project3 <create|insert|search|load|print|extract> ...", file=sys.stderr)
        sys.exit(1)
    try:
        COMMANDS[sys.argv[1]](sys.argv[2:])
    except IndexFileError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()