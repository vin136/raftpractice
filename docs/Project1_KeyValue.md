# Project 1 - Key-Value Server

In the [Warmup](Warmup.md) exercise, you wrote code for sending and
receiving messages over a socket.  In this project, you are going to
use that code to build a networked key-value store.  A key value store
is essentially a dictionary that lives on the network.  For example,
it would provide networked version of the following operations:

```
data = { }

def get(key:str) -> str:
    return data.get(key)

def set(key:str, value:str) -> str:
    data[key] = value
    return 'ok'

def delete(key:str) -> str:
    if key in data:
        del data[key]
    return 'ok'
```

Write a program `kvserver.py` that contains the key-value store data
and responds to client messages such as `"set key value"`, `"get key"`,
and `"delete key"`.

You'll run the server as a standalone program like this:

```
bash % python kvserver.py
KV Server listening on port 12345
```

Next, write a `kvclient.py` program that connects to the remote server and
allows commands to be typed at the terminal like this:

```
bash % python kvclient.py
KV > set foo hello
ok
KV > get foo
hello
KV > delete foo
ok
KV >
```

If you're using a programming language other than Python, try to
follow the same model.   

Don't overthink things.  Read a command on the input as a string, send
the command string to the server, and receive the server's response
string.

## Supporting Concurrency

Your server should allow multiple clients to be connected at the same
time.  To do this, use threads or a similar concurrency primitive.

## Supporting Snapshots

A major part of our project concerns fault-tolerance and crash
recovery.  To help make this possible, your key-value server should
support two internal operations to save and restore snapshots. A
snapshot is basically just a backup file containing all of the
current application data.

Give your server a `snapshot` command that can be used to have the
server write all of its internal state to a file.   Likewise, have
some kind of `restore` command that can be used to load the contents
of a prior snapshot.   There are many ways that this would work,
but here's a rough idea:

```
KV > set x 23
ok
KV > set y abc
ok
KV > snapshot kvdata-1
ok
KV >
```

In this example, `kvdata-1` is a filename chosen by the user.   To restore
a prior snapshot, type something like this:

```
KV > restore kvdata-1
ok
KV >
```

For simplicity, we've made the command to create a snapshot an
ordinary client command like `set` and `get`.  In practice, we might
want to do something different to make it more special or secure, but
for now that's just a distraction. When writing the snapshot file,
write all of the key-value pairs currently stored in the database in a
form that is easy to restore later.

Note: When writing a snapshot, it's important that the data held in
the KV database be held stable.  Thus, while this is occurring, you
will probably need to use locking or some other kind of
synchronization to prevent mutations from occurring at the same time.

## How to Proceed

To make this work, you need to send messages back and forth between
the client and the server.  These messages need to contain the method
(i.e., "get", "set", "delete") as well as additional information about
the keys and values.  In addition, the server needs to send a response
message back. You can probably build the application as an extension of
the echo server written in the warmup.

## Big Picture

This key-value client/server is eventually going to serve as the
"application" or "state machine" for Raft.  It doesn't have to be
super-fancy, but spend some time to make sure that it works correctly.
Think about a strategy for testing it.

The main thing is that you have some kind of client-server program
to work with.  With Raft, the server portion will eventually
become replicated.  The client portion will then be modified to
make contact with the Raft leader.







