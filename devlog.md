### Session 1 Start Dec 6 20:14

I set up the repo and built the file format layer which are the header, the node packing and unpacking, the create command, and a check that an index file is valid. the functions insert, search, load, print, and extrack already check their arguments and the index file, but the real work for them is still to come, and i wrote a test script which is the test_format file and it passes all of its checks as well as bad input tries to make sure that it runs only when it has the correct inputs

the file made is composed of 512-byte blocks where block 0 is the header, the number 4348PRJ3, the root block id, and the next block id, with the rest unused. Every other block is one node: block id, parent id, key count, 19 keys, 19 values, and 20 child pointers which adds up to 488 bytes, so 24 bytes of each block go unused and since every block is the same size, finding block n is just a seek to n * 512 so nothing ahs to be scanned. All numbers are 8 bytes, big-endian, and in Python that is n.to_btyes(8 'big') and int.from_bytes(data, 'big') and when i ran the file, what i saw in the hex dump was 4349PRJ3 first, then zeros with a 1 at the end of the next block id.

Block 0 is the header, so no node can ever be there, meaning that 0 can safely mean "empty tree" for the root, "no parent" for the root node, and "no child" for a leaf's pointers in which i use the same value for all 3

i made it so that create opens the file in 'xb' and that fials if the file already exists, so an existing file is never touched, and the check and the creatoin happpen in one step instead of checking first and writing after. 


Should be noted that the spec does not say what search or print output should be and i have no reference for either to compare against so i decided that search prints key,value on one line, a missing key prints an error to stderr and exits with status 1, print shows one key,value line per pair in ascending key order, and inserting a key that already exists is an error, I chose the key,value form because extract has to write comma separated pairs, so print and extract can agree


Dec 6 22:52

Next session i need to write search and insert into a tree that does not need splitting yet in which the part that im worried about is the limit of 3 nodes in memory and when a full child is pslit, the three nodes should be parent, the full child, and the new sibling, but the children that move to the new sibling need their parent id updated, and they live on disk. Loading them would be a fourth node unless I load, fix, write, and drop them one at a time and work out the order of that before the session after that one.

### Session 2 End