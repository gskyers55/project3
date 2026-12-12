@"
# Project 3: B-Tree Index File

A command-line program that creates and manages B-tree index files, written in Python.

## Run

python project3.py create <indexfile>
python project3.py insert <indexfile> <key> <value>
python project3.py search <indexfile> <key>
python project3.py load <indexfile> <csvfile>
python project3.py print <indexfile>
python project3.py extract <indexfile> <outputfile>

## File format

512-byte blocks. Block 0 is the header (magic number 4348PRJ3, root id, next block id).
Each other block is one node (block id, parent id, key count, 19 keys, 19 values,
20 child pointers). All numbers are 8-byte big-endian integers.

## Output choices

The spec does not define output formats, so: search prints key,value; print and extract
write one key,value line per pair in ascending key order; errors go to standard error as
"Error: ..." with exit status 1. A duplicate key is an error (skipped with a warning
during load).

## Testing

python test_format.py, python test_btree.py, and python test_tree.py.
"@ | Out-File README.md -Encoding utf8