# kvclient.py

from socket import socket, AF_INET, SOCK_STREAM
from message import send_message, recv_message
import kvserver

def main(addr):
    sock = socket(AF_INET, SOCK_STREAM)
    sock.connect(addr)
    while True:
        msg = input("KV > ")
        if not msg:
            break
        send_message(sock, msg.encode('utf-8'))       
        response = recv_message(sock)
        print(response.decode('utf-8'))
    sock.close()
     
main(kvserver.KVADDRESS)
