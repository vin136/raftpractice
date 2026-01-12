# raftkvclient.py

from socket import socket, AF_INET, SOCK_STREAM
from message import send_message, recv_message
import raftkvserver

def main(nodenum):
    sock = socket(AF_INET, SOCK_STREAM)
    sock.connect(raftkvserver.KVSERVERS[nodenum])
    while True:
        msg = input(f"KV {nodenum} > ")
        if not msg:
            break
        send_message(sock, msg.encode('utf-8'))       
        response = recv_message(sock)
        print(response.decode('utf-8'))
    sock.close()

import sys
if len(sys.argv) != 2:
    exit("Usage: raftkvclient.py nodenum")
main(int(sys.argv[1]))
