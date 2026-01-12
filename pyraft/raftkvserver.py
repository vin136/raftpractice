# raftkvserver.py
#
# A raft enabled version of the KV Application (work in progress)

# -- Standard Library
from socket import socket, AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR
import threading

# -- Raft
import message
import kvapp
import raftserver

# Each KV server lives on a different machine. Needs its own
# address for clients to connect to.   This is *different* than Raft.

KVSERVERS = {
    1: ('localhost', 15050),
    2: ('localhost', 16050),
    3: ('localhost', 17050),
    4: ('localhost', 18050),
    5: ('localhost', 19050)
    }

class RaftKVServer:
    def __init__(self, nodenum):
        self.nodenum = nodenum
        self.kvapp = kvapp.KVApp()
        self.lock = threading.Lock()
        self.raft = raftserver.RaftServer(nodenum,
                                          application_callback=self.apply_command)
        
    # Raft calls this
    def apply_command(self, cmd):
        print("KV Applying:", cmd)

        # Finally, the command actually runs on the KV app.   
        resp = self.run_command(cmd)

        print("KV Response:", resp)
        # Major headache: How to get the response above, back to the
        # handle_client() method that's running below so it can be
        # communicated back to the client.
        #
        # Other headache: On followers, there is *no* handle_client
        # code running, because clients don't connect to followers.  They
        # only connect to leaders.
        
    def run_command(self, cmd: str) -> str:
        # Discussion: If concurrency is involved, probably want
        # some kind of lock.  Where to put the lock?  I say put
        # the lock in the same software layer where the concurrency
        # happens (so, I'm putting it here and *NOT* on the lower
        # level KVApp object). 
        with self.lock:
            # Command is a string such as "get key" or "set key value".
            match cmd.split():
                case ['get', key]:
                    return self.kvapp.get(key)

                case ['set', key, value]:
                    return self.kvapp.set(key, value)

                case ['delete', key]:
                    return self.kvapp.delete(key)

                case ['snapshot', filename]:
                    return self.kvapp.snapshot(filename)

                case ['restore', filename]:
                    return self.kvapp.restore(filename)

                case _:
                    return 'badcommand'

    def handle_client(self, sock):
        try:
            while True:
                command = message.recv_message(sock).decode('utf-8')
                self.raft.submit(command)

                # How do I get the response?    
                response = "pending"

                # Tell the client (4)
                message.send_message(sock, response.encode('utf-8'))
        except IOError:
            sock.close()
            
    def run(self):
        self.raft.start()
        address = KVSERVERS[self.nodenum]
        sock = socket(AF_INET, SOCK_STREAM)
        sock.setsockopt(SOL_SOCKET, SO_REUSEADDR, True)
        sock.bind(address)
        sock.listen()
        print(f"Raft KV server running on {self.nodenum}")
        while True:
            client, addr = sock.accept()
            threading.Thread(target=self.handle_client,
                             args=[client]).start()

if __name__ == '__main__':
    import sys
    if len(sys.argv) != 2:
        exit("Usage: raftserver.py nodenum")
    server = RaftKVServer(int(sys.argv[1]))
    server.run()
    
            

            
            
