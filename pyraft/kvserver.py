# kvserver.py
#
# A networked version of the KV Application

# -- Standard Library
from socket import socket, AF_INET, SOCK_STREAM, SOL_SOCKET, SO_REUSEADDR
import threading

# -- Raft
import message
import kvapp

KVADDRESS = ('localhost', 12345)

class KVServer:
    def __init__(self):
        self.kvapp = kvapp.KVApp()
        self.lock = threading.Lock()    # ?? Where to put
        self.raft = ...    # Rafty thing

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
                command = message.recv_message(sock)
                # KV Server
                # fut = raft.submit(command)    # Returns Future
                # response = fut.result()    # Wait for result? (blocking)
                
                # self.raft.submit(command)  # (2)
                ... # Waiting around for consensus (replication)

                # After replication.... run command (3)

                # ...
                response = self.run_command(command.decode('utf-8'))
                # Tell the client (4)
                message.send_message(sock, response.encode('utf-8'))
        except IOError:
            sock.close()
            
    def run(self, address):
        sock = socket(AF_INET, SOCK_STREAM)
        sock.setsockopt(SOL_SOCKET, SO_REUSEADDR, True)
        sock.bind(address)
        sock.listen()
        print(f"KV server running at {address}")
        while True:
            client, addr = sock.accept()
            threading.Thread(target=self.handle_client,
                             args=[client]).start()

if __name__ == '__main__':
    server = KVServer()
    server.run(KVADDRESS)
    
            

            
            
