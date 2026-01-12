# traffic.py
#
# Implement traffic light control software.  
#
# Challenge:  Make something that can be tested/debugged. 

# Discussion:  I am a big fan of taking a "layered" approach to
# this problem where the algorithmic logic of a traffic signal
# is separated from its runtime environment.   A big part of
# the goal is to have something I can test and debug without
# getting mired in technical details of sockets, threads, etc.

class SignalLogic:
    # Good idea: Make it possible to create in any configuration.
    def __init__(self, clock=0, ew_color='G', ns_color='R',
                 ew_button=False, ns_button=False):
        # What is the overall "state" of the traffic signal system?
        # Note: There are many components (lights, buttons, etc.),
        # but for a given intersection, they are all coordinated.
        self.clock = clock
        self.ew_color = ew_color
        self.ns_color = ns_color
        self.ew_button = ew_button
        self.ns_button = ns_button
        self.invariants()

    # Good idea: Make it easy to see the state (for debugging)
    def __repr__(self):
        return f'SignalLogic({self.clock}, {self.ew_color}, {self.ns_color}, {self.ew_button}, {self.ns_button})'

    # Good idea: Check for things that are never supposed to happen
    def invariants(self):
        assert not (self.ns_color in {'Y','G'} and
                    self.ew_color in {'Y','G'})
        assert self.clock <= 60

    # What actually happens on a traffic signal? (events)
    # There are some subtle issues here (potentially).
    # Does time advance in predictable increments (like 1) or
    # does it advance in a more unpredictable way? Not
    # really specified by problem.
    def advance_clock(self, delta):
        self.clock += delta
        self.update_colors()

    def button_press(self, which):
        # Thought experiment: Introduce intentional bug. See
        # if tests can find it.
        # Mutation testing: Make an intentional "mutation" in code
        # and see if your test suite catches it.  If not, your
        # tests are bad. 
        #if self.clock == 27 and which == 'ew':
        #    self.ns_color = 'G'
        #    self.ew_color = 'G'
        #    return
        if which == 'ew':
            self.ew_button = True
        elif which == 'ns':
            self.ns_button = True
        self.update_colors()            
        
    # Method that encodes the rules by which the light changes color.
    # Maybe this is some kind of runnable "specification."   Note:
    # this is not actually "running" the light--mainly just looking
    # at the state and deciding if a color change needs to be made.
    def update_colors(self):
        # Long-hold green (EW)
        if (self.ew_color == 'G'
            and self.clock >= 30
            and self.ns_button == False):
            self.ew_color = 'Y'
            self.clock = 0
        # Shortened-hold green (EW) (button press)
        elif (self.ew_color == 'G'
              and self.clock >= 15
              and self.ns_button == True):
            self.ew_color = 'Y'
            self.clock = 0
            self.ns_button = False
        # EW Yellow -> Red
        elif (self.ew_color == 'Y'
              and self.clock >= 5):
            self.ew_color = 'R'
            self.ns_color = 'G'
            self.clock = 0
        # Long-hold green (NS)
        elif (self.ns_color == 'G'
              and self.clock >= 60
              and self.ew_button == False):
            self.ns_color = 'Y'
            self.clock = 0
        # Short-hold green (NS)
        elif (self.ns_color == 'G'
              and self.clock >= 15
              and self.ew_button == True):
            self.ns_color = 'Y'
            self.clock = 0
            self.ew_button = False
        # NS Yellow -> Red
        elif (self.ns_color == 'Y'
              and self.clock >= 5):
            self.ns_color = 'R'
            self.ew_color = 'G'
            self.clock = 0

        self.invariants()            

# Examples of testing

# Basic unit test (maybe of a time transition).  You
# could obviously add more tests.  The key thing: the
# code is easily testable.
def test_simple():
    logic = SignalLogic(clock=29, ew_color='G', ns_color='R')
    logic.advance_clock(1.0)
    assert logic.clock == 0
    assert logic.ew_color == 'Y'

# Randomized testing.  There's no guarantee that this will
# find all bugs, but it can often be a good way to generate
# a large number of test cases and to validate behavior against
# some defensive programming checks. 
def test_random(nsteps):
    import random
    logic = SignalLogic()
    while nsteps > 0:
        r = random.random()
        # Goal: Break invariants check 
        if r < 0.99:
            logic.advance_clock(1.0)
        elif r < 0.995:
            logic.button_press('ew')
        else:
            logic.button_press('ns')
        nsteps -= 1

if __name__ == '__main__':
    test_simple()
    test_random(1000000)
        
# ---- Runtime
from socket import socket, AF_INET, SOCK_DGRAM
import time
import threading
import queue

NS_LIGHT = ('localhost', 10000)
EW_LIGHT = ('localhost', 11000)
CONTROL = ('localhost', 12000)

# The idea is that this class is going to wrap around the logic
# above and drive it in some way.   
class TrafficSignal:
    def __init__(self):
        self.logic = SignalLogic()
        self.event_queue = queue.Queue()
        self.sock = None

    def start(self):
        self.sock = socket(AF_INET, SOCK_DGRAM)
        self.sock.bind(CONTROL)
        threading.Thread(target=self.run_event_loop).start()
        threading.Thread(target=self.generate_clock_ticks).start()
        threading.Thread(target=self.watch_buttons).start()
        
    def run_event_loop(self):
        while True:
            print(self.logic)   # Debugging
            event = self.event_queue.get()
            if event == 'tick':
                self.logic.advance_clock(1)
            elif event == 'ew':
                self.logic.button_press('ew')
            elif event == 'ns':
                self.logic.button_press('ns')

            # Now update the colors by sending outgoing messages
            self.sock.sendto(self.logic.ew_color.encode('utf-8'),
                             EW_LIGHT)
            self.sock.sendto(self.logic.ns_color.encode('utf-8'),
                             NS_LIGHT)

    def generate_clock_ticks(self):
        while True:
            time.sleep(1.0)
            self.event_queue.put('tick')

    def watch_buttons(self):
        while True:
            msg, addr = self.sock.recvfrom(100)
            if msg[:2] == b'EW':
                self.event_queue.put('ew')
            elif msg[:2] == b'NS':
                self.event_queue.put('ns')
    
