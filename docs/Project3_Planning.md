# Project 3 - Starting Out

Part of the problem with implementing Raft is knowing precisely where
to begin.  In this project, we're going to focus on two goals--one
concrete and one more abstract.

## Networking

In order to have an actually working version of Raft at the end of the
course, it is absolutely essential for servers to be able to send
messages to each other.  There's no way around that. Therefore, one of
our first tasks is to build some kind of networking layer.  Plus, by
starting with this now, it gives us a few days to work out bugs.

First, you should establish some of basic configuration concerning
the Raft network.   Make a file `raftconfig.py` and hardcode some
network settings.  In real production, this would eventually demand
a separate configuration file, but for now this will work.

```
# raftconfig.py

# Mapping of logical server numbers to network addresses.  All network
# operations in Raft will use the logical server numbers (e.g., send
# a message from node 2 to node 4). 
SERVERS = {
    1: ('localhost', 15000),
    2: ('localhost', 16000),
    3: ('localhost', 17000),
    4: ('localhost', 18000),
    5: ('localhost', 19000),
    }
```

Next, make some kind of object that encapsulates the two essential 
network operations--sending and receiving a message.

```
# raftnet.py

class RaftNet:
    def __init__(self, nodenum:int):
        # My own address
        self.nodenum = nodenum       
        
    # Send a message to a specific node number
    def send(self, destination: int, message:bytes):
        ... 

    # Receive and return any message that was sent to me
    def receive(self) -> bytes:
        ...
```

Try to implement these operations using actual network connections
(via sockets).  You already did something similar for the key-value
server and the traffic light.  This won't be much different.

## Writing a Network Console

To see your network in action, you should create a small debugging
console that allows you to interactively send/receive messages on the network.
Here's a sample in Python:

```
def console(nodenum):
    net = RaftNet(nodenum)
    
    def receiver():
        while True:
            msg = net.receive()
            print("Received:", msg)
        
    threading.Thread(target=receiver).start()

    while True:
        cmd = input(f"Node {nodenum} > ")
        dest, message = cmd.split()
        net.send(int(dest), message.encode('utf-8'))

if __name__ == '__main__':
    import sys
    console(int(sys.argv[1]))
```

You'll need to flesh out a few details (and maybe provide a bit of
error handling) but this is a program that can be started on the
command line.  Once started, you can send messages to different places
by typing the destination and the message at the prompt.  For
example, this would start node 1 on the network and have it send the
message "hello" to node 2 and "world" to node 3. 

```
shell % python raftnet.py 1
Node 1 > 1 hello
Node 1 > 2 world
...
shell %
```

In different terminal windows, you should be able to run `python
raftnet.py 2` and `python raftnet.py 3`.  With everything running, you
should see messages being delivered between nodes when you type
messages into the terminal as shown above.

**Pro Tip:** Having some kind of network/debugging console can be a
VERY useful thing to have as you start to work on the larger project.
If you are using a language other than Python, consider the possibililty
of extending this console with special commands related to Raft.
For example, maybe you will add a command to put new entries on the
log or a command to make a node leader.

## Sketching of Raft

After you're done with the network, spend some time think about the
overall "shape" of the Raft project. Figure 1 of the [Raft
Paper](https://raft.github.io/raft.pdf) shows the major components at
a high level.  Section 5 gets into some of the mechanics of the
algorithm which is also described in Figure 2.  Think about the
different things you're probably going to need in the code.

As an example, Raft involves sending messages between servers.  Many
of these messages are described in Figure 2 of the Raft paper.
Perhaps you define classes for the content of these messages:

```
# raftmessage.py

class AppendEntries:
    ...

class AppendEntriesResponse:
    ...
```

Raft servers store a certain amount of state.  This includes a log,
current term, state, voting information, and so forth.  Perhaps this
information should be put in some kind of class definition.

Raft is used to serve an application.  In our case, this is the
key-value store from Project 1.  How does that application interact
with Raft?  How do you WANT the application to interact with Raft?
This might involve a bit of "wishful thinking" on your part.  At a
minimum, there must be a way for an application to submit new
commands to Raft and there must be some way for those commands to
execute once Raft has achieved consensus.

This is the basic gist of the idea. Think about what you are going to
need based on your understanding of the paper.  Sketch out a few files,
the data structures, and other details.  We're not so focused on
actually making anything work yet--this is all just planning and
thinking.  Implementation details will be filled in later and are
likely to change.




