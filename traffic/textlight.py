# light.py
#
# An internet connected light capable of displaying three colors (R,
# G, Y and responding to a button press. You pick a port number and send it a message via UDP to
# change the color.  When the button is pressed, it sends a message to a
# port of your choosing.   Here's an example of communication assuming the
# light is listening on port 10000.
#
# 
#    >>> from socket import socket, AF_INET, SOCK_DGRAM
#    >>> sock = socket(AF_INET, SOCK_DGRAM)
#    >>> sock.bind(('localhost', 11000))
#    >>> # Send a message to change the light color
#    >>> sock.sendto(b'G', ('localhost', 10000))
#
# Try sending messages such as b"R" or b"Y". You should see the
# output change.   Try receiving a message to get the button press
#
#    >>> sock.recvfrom(100)
#

from socket import socket, AF_INET, SOCK_DGRAM
import sys
import time
import os

codes = {
    'G': '\x1b[32mGREEN',
    'R': '\x1b[31mRED',
    'Y': '\x1b[33mYELLOW',
}

def main(label, inport, outport):
    sock = socket(AF_INET, SOCK_DGRAM)
    sock.bind(('', inport))
    sock.setblocking(False)
    os.set_blocking(0, False)
    light = 'R'
    while True:
        sys.stdout.write(f'\n{label}: {codes[light]}\x1b[0m')
        sys.stdout.write(f'\n[Press Return for Button]')
        sys.stdout.flush()
        while True:
            try:
                msg, addr = sock.recvfrom(8192)
                break
            except BlockingIOError:
                time.sleep(0.05)

            line = sys.stdin.readline()
            if line:
                sock.sendto(label.encode('ascii'), ('localhost', outport))
        
        msg = msg.decode('ascii')
        if msg in {'G', 'Y', 'R'}:
            light = msg

if __name__ == '__main__':
    import os
    if len(sys.argv) != 4:
        raise SystemExit(f'Usage: {sys.argv[0]} label inport outport')
    os.system('')  # Windows hack. Don't ask.
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
