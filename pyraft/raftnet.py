# raftnet.py
#
# There needs to be some kind of abstraction of the raft network.
# There is a cluster of identically configured servers.  The
# servers need to send and receive messages from each other.

from socket import socket, AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR
import queue
import threading
import os

import raftconfig
from message import send_message, recv_message

class RaftNet:
    def __init__(self, nodenum: int):
        self.nodenum = nodenum
        self.incoming = queue.Queue()
        self.outgoing = { node: queue.Queue() for node in raftconfig.SERVERS }
        self.started = False

    # Send a message to some other server.   This is based loosely
    # on ideas related to the "Actor Model".  In that model,
    # sending a message is a one-way operation. You don't wait
    # for delivery. You don't wait for a response.  There's
    # no guarantee the message even gets delivered.  Think of
    # it as making a "best effort."   We'll try to send a message
    # if we can, but if it doesn't work, oh well. 
    def send(self, dest:int, message:'Message'):
        # Short circuit sending to myself
        if dest == self.nodenum:
            self.incoming.put(message)
        else:
            self.outgoing[dest].put(message)

    def sender_thread(self, dest):
        sock = None
        try:
            while True:
                message = self.outgoing[dest].get()
                # Make a best effort to deliver the message.
                # Thought experiment: There are a LOT of bad things
                # that can happen on the network. DNS down. Network
                # partition. Slowly running server.  So, what
                # happens if the Raft leader is flooding the network
                # with AppendEntries?  Do they pile up somewhere?
                if not sock:
                    try:
                        sock = socket(AF_INET, SOCK_STREAM)
                        sock.connect(raftconfig.SERVERS[dest])
                    except IOError as e:
                        sock = None
                        continue
                try:
                    send_message(sock, encode_message(message))
                except IOError as e:
                    sock.close()
                    sock = None
        except BaseException as err:
            print(f"FATAL: sender_thread {dest}:", err)
            os._exit(1)
            
    # Receive a message from another server
    def receive(self) -> bytes:
        if not self.started:
            self.start()
        return self.incoming.get()
        
    # Discussion: I like to write a more traditional server that runs in
    # the background and dumps all incoming messages into a queue.
    # The receive() method then just pulls things from the queue.
    def start(self):
        self.started = True
        threading.Thread(target=self.listener_thread).start()
        for node in raftconfig.SERVERS:
            threading.Thread(target=self.sender_thread,
                             args=[node]).start()
    
    def listener_thread(self):
        sock = socket(AF_INET, SOCK_STREAM)
        sock.setsockopt(SOL_SOCKET, SO_REUSEADDR, True)
        sock.bind(raftconfig.SERVERS[self.nodenum])
        sock.listen()
        try:
            while True:
                client, addr = sock.accept()
                threading.Thread(target=self.receiver_thread, args=[client]).start()
        except BaseException as err:
            print("FATAL: listener_thread:", err)
            os._exit(1)

    def receiver_thread(self, sock):
        while True:
            try:
                msg = recv_message(sock)
                self.incoming.put(decode_message(msg))
            except IOError:
                break
        sock.close()
            
# Discussion: In most networked programs, there are well-defined
# roles of "server" and "client."   For example, a web server
# vs. a web browser.   In Raft, there is only one program.
# All nodes of the cluster are running the same program.  It both
# sends and receives messages--so, in some sense it has features
# of being both a client and a server at the same time!
# That is a little weird to think about and to code. 

# Messages will need to be encoded/decoded in some way.  JSON? Pickle?
# Something else?

import pickle
def encode_message(msg:"message") -> bytes:
    return pickle.dumps(msg)

def decode_message(data: bytes) -> "message":
    return pickle.loads(data)

def console(nodenum):
    net = RaftNet(nodenum)
    
    def receiver():
        while True:
            msg = net.receive()
            print("Received:", msg)
        
    threading.Thread(target=receiver).start()

    while True:
        cmd = input(f"Node {nodenum} > ")
        try:
            dest, message = cmd.split()
            net.send(int(dest), message.encode('utf-8'))
        except ValueError:
            return

if __name__ == '__main__':
    import sys
    if len(sys.argv) == 2:
        console(int(sys.argv[1]))
