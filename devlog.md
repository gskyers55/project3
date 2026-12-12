## Session 1 Start Dec 6 20:14

I set up the repo and built the file format layer which are the header, the node packing and unpacking, the create command, and a check that an index file is valid. the functions insert, search, load, print, and extrack already check their arguments and the index file, but the real work for them is still to come, and i wrote a test script which is the test_format file and it passes all of its checks as well as bad input tries to make sure that it runs only when it has the correct inputs

the file made is composed of 512-byte blocks where block 0 is the header, the number 4348PRJ3, the root block id, and the next block id, with the rest unused. Every other block is one node: block id, parent id, key count, 19 keys, 19 values, and 20 child pointers which adds up to 488 bytes, so 24 bytes of each block go unused and since every block is the same size, finding block n is just a seek to n * 512 so nothing ahs to be scanned. All numbers are 8 bytes, big-endian, and in Python that is n.to_btyes(8 'big') and int.from_bytes(data, 'big') and when i ran the file, what i saw in the hex dump was 4349PRJ3 first, then zeros with a 1 at the end of the next block id.

Block 0 is the header, so no node can ever be there, meaning that 0 can safely mean "empty tree" for the root, "no parent" for the root node, and "no child" for a leaf's pointers in which i use the same value for all 3

i made it so that create opens the file in 'xb' and that fials if the file already exists, so an existing file is never touched, and the check and the creatoin happpen in one step instead of checking first and writing after. 


Should be noted that the spec does not say what search or print output should be and i have no reference for either to compare against so i decided that search prints key,value on one line, a missing key prints an error to stderr and exits with status 1, print shows one key,value line per pair in ascending key order, and inserting a key that already exists is an error, I chose the key,value form because extract has to write comma separated pairs, so print and extract can agree


### Dec 6 22:52

Next session i need to write search and insert into a tree that does not need splitting yet in which the part that im worried about is the limit of 3 nodes in memory and when a full child is pslit, the three nodes should be parent, the full child, and the new sibling, but the children that move to the new sibling need their parent id updated, and they live on disk. Loading them would be a fourth node unless I load, fix, write, and drop them one at a time and work out the order of that before the session after that one.

### Session 1 End

## Session 2 Start Dec 6 15:47 

The goal for todays session is to implement `search` that works on a tree of any depth and `insert` that handles every case that doesn't need a split in which i build that and test it before handing it over

the search works by starting at the root and scan its key for the first one that's greater than or equal to your key where if it matches then its done but otherwise it follows the chidl pointer at that same positon or ir stops if the node is a leaf

The insert without splits works by the empty-tree case where a new node becomes block 1, adn the headers root and enxt block fields change, and then the case where the root is a leaf with room: insert in sorted position and rewrite that block 

overall plan is to test with a few keys, then 19 and say what i find 


### Dec 6 16:53 

Finished session 2 and the serach now works on a tree of any depth, and insert works for every case that doesn't need a split in which both test scripts pass 

the search starts at the root and scans its keys for the first one that is freater than or equal to the key I wanted it to have, if it is equal then it returns the value and if not it follows the child pointer at that same position or it gives up if the node is a leaf. That and it only holds one node at a time, and the counter I added to the class reported a peak of 2 where the frist insert on an empty tree makes block 1 the root and updates the header, and later inserts put the key in sorted positions inside the leaf 


i checked for a duplicate with a read only search before any insert and i did this because once splitting exists, an insert on the way down might split a node before i find out the key was already there, and the file would change even though the insert was rejected 

the 20th key is refused with an error for now because the root is full and needs a split, and i knew this would happen in which my tests even confirmed which 


The splits don't exist yet so the tests include a tree with a root and three leaves so i could check that search follows child pointers that insert goes down to the right leaf. 

next session will be big because i will need to split a full node and the tree nodes in memory will be the parent, the full child, and the new sibling but the children that move to the new sibling need their parent field updates, and they are on disk, i need to load, fix, write, and drop them one at a time so i never hold more than three and after that load, print and extract 


### Session 2 End


## Session 3 Start Dec 10 00:45

The goal for todays session is adding splitting full nodes , then load, print, and extract 

A full node has 19 keys, and the median moves up into the parent, the lower 8 keys aray and the upper 9 goto a new sibling along with the upper 10 children


### Dec 11 22:12 

Finished session 3 Inserts now split full nodes, and load, print, and extract work. All three test scripts pass with 0 failures.

A split works like this. When a node is full (19 keys), its median key moves up into the parent, the lower 9 keys stay, and the upper 9 keys and 10 children move to a new sibling. I split full nodes on the way down, so by the time I reach a leaf it always has room, and I never have to climb back up. When the root is full I make a new root above it, which is the only way the tree gets taller.

The part I had open from last session was the 3-node limit. During a split, the three nodes in memory are the parent, the full child, and the new sibling. The children that move to the sibling still say the old node is their parent, and loading them while holding those three would be a fourth. So split_child writes everything, returns the ids of the moved children, and fix_parents loads each one on its own, updates its parent field, writes it, and drops it before loading the next. That keeps the count at three: the parent, the child, and one grandchild. I added a counter to the Node class, and the tests report a peak of exactly 3, so the limit is reached and never exceeded.

print and extract use a walk that does not use recursion. A recursive walk holds a node for every level of the tree, which would break the limit on a deep tree. Instead the walk goes down to the leftmost leaf, and when it finishes a node it climbs up using the parent pointer and finds which child it came from, to know which key comes next. That means wrong parent pointers would break print, so the parent fix after a split matters. The test builds a 4-level tree from 3000 ascending keys to check this.

Next sessions goal is for the final testing against the spec, a readme since the commands ran to test and output things in this program are a little bit extravagent and to pack it up and ship it, and posibly test what happens with bad input like a directory instead of a file. 

### Session 3 End 

## Session 4 Start Dec 11 22:25

the goal for this session is to test the whole program against the spec and write out the readme and run the checks, i still think that there is a possibility that some tings could break like odd numbers in arguments, directories used as files or csv oddities

the last thing is that we still havent receieved what testing.sh should've looked like so ive kept it as key,value 

### Dec 11 22:54 

Finished Session 4. I tested the program against the spec, fixed two problems, wrote the README, and checked the repo against the rubric. All three test scripts (test_format.py, test_btree.py, test_tree.py) pass with 0 failures.

I checked the file layout with a hex dump of an index holding the keys 1 to 20. The header shows 4348PRJ3, then root id 2 and next block id 4, and the file is four blocks (2048 bytes). Block 2 is the root with one key (10), parent 0, and child pointers 1 and 3. Block 1 holds keys 1 to 9 and its parent field is 2, which shows the old root was told about its new parent after the split. Block 3 holds keys 11 to 20, also with parent 2. All numbers are 8 bytes, big-endian. 

Testing unusual input found a real problem. I ran insert with the key 1_000 and it was accepted and stored as 1000, because Python's int()accepts underscores, a leading plus, spaces, and non-ASCII digits. I reproduced this on my own copy, then changed parse_uint to accept only ASCII digits (a leading minus is still rejected as out of range). After the change, 1_000 and +7 both print "is not an integer". I also found that piping print into a reader that quits early, like head, crashed with a BrokenPipeError after printing the right lines, so the program now exits quietly in that case. In PowerShell, loading 200 pairs and running print with Select-Object -First 2 printed 1,2 and 2,4 with no traceback, but PowerShell may not close the pipe the way head does, so I only know the fix works from the test I ran. I had help finding these,  and I readthrough what each change does.

I also checked the error cases from the spec by hand: create on an existing file, insert on a missing index file, load with a missing CSV, and a text file that is not an index (it says it is not a valid index file). extract refuses to overwrite: I ran it twice, one command at a time, and the second printed "output file 'existing.csv' already exists". It works because the output file is opened in exclusive-create mode, so the check and the creation are one step and an existing file is never touched. One thing I know is imperfect: giving print a directory says the index file does not exist, which is slightly off. The spec also does not say what search or print should output, so I chose key,value and could not compare against a reference.

Looking back at the whole project: a B-tree on disk is mostly about keeping every pointer correct. A split moves children to a new node, and the children on disk still name the old parent until I update them one at a time, which is also what keeps me at three nodes in memory. The walk for print climbs back up using those parent pointers instead of recursion, so a wrong pointer shows up as a broken print. The counter I added to the Node class showed a peak of exactly 3 in the tests, so the limit is reached and never exceeded.

### Session 4 End