# raftserver.py
#
# Raft server.   This is some kind of top-level object that
# glues everything together as shown in Figure 1.

import threading
import time
import os

import raftconfig
from raftlogic import RaftLogic, RaftMessage, SubmitCommand, Clock
from raftnet import RaftNet

class RaftServer:
    def __init__(self, nodenum: int, application_callback=None):
        self.nodenum = nodenum
        self.application_callback = application_callback
        self.logic = RaftLogic(nodenum, len(raftconfig.SERVERS))
        self.net = RaftNet(nodenum)
        self.last_applied = 0

    # --- Application related
    def submit(self, command : str):
        # Submit a new command into the Raft server.  This is
        # (1) in Figure 1.
        self.send(SubmitCommand(dest=self.nodenum, command=command))

    def apply_command(self, command : str):
        # Apply a committed command to the state machine.
        # This is (3) in Figure 1.  It is invoked via the
        # run_server() method below.
        print("APPLYING:", command)
        
        # Q: How to pass to the application?
        # S: "Not my problem"
        if self.application_callback:
            self.application_callback(command)    # Callback
        

    def start(self):
        # Start the Raft server.    There are a number of background
        # threads for messages and timing.
        threading.Thread(target=self.run_server).start()
        threading.Thread(target=self.generate_clock_ticks).start()
        
    def send(self, msg: RaftMessage):
        self.net.send(msg.dest, msg)
        
    # Main run loop that receive and processes all messages
    def run_server(self):
        try:
            while True:
                msg = self.net.receive()
                orig_role_term = (self.logic.role, self.logic.current_term)
                self.logic.handle_message(msg)
                if (new_role_term := (self.logic.role, self.logic.current_term)) != orig_role_term:
                    print(f'{orig_role_term} -> {new_role_term}')

                # Persistent goes here. Must save before sending any response.
                ...
                for out in self.logic.get_outgoing_messages():
                    self.net.send(out.dest, out)

                # We constantly watch the commit_index.  If we notice
                # that it's advanced, we apply command to the application
                if self.logic.commit_index > self.last_applied:
                    for entry in self.logic.log.get_entries(self.last_applied+1,
                                                            self.logic.commit_index+1):
                        self.apply_command(entry.command)
                    self.last_applied = self.logic.commit_index

        # Should never be reached
        except BaseException as err:
            # Discussion: Raft servers should either be fully running
            # or fully dead.  If some critical thread dies for
            # some reason, don't want Raft running in some partial
            # failure state. 
            print(f"FATAL: run_server: {repr(err)}")
            raise
            os._exit(1)

    def generate_clock_ticks(self):
        # We generate clock ticks without any concern for their
        # meaning or usage.  The logic layer will decide what it
        # wants to do with them.
        try:
            while True:
                time.sleep(raftconfig.CLOCK_TICK)
                self.send(Clock(self.nodenum, raftconfig.CLOCK_TICK))
        except BaseException as err:
            print("FATAL: generate_clock_ticks:", err)
            os._exit(1)    # "Nuclear option" 

# Raft debugging console
def console(nodenum):
    import os
    server = RaftServer(nodenum)
    server.start()
    while True:
        cmd = input(f"Raft {nodenum} > ")
        if cmd == 'log':
            print(server.logic.log)
        elif cmd == 'status':
            print("role           =", server.logic.role)
            print("current_term   =", server.logic.current_term)
            print("last_log_index =", server.logic.log.last_log_index())
            print("next_index     =", server.logic.next_index)
            print("match_index    =", server.logic.match_index)
            print("commit_index   =", server.logic.commit_index)
            
        elif cmd.startswith('submit '):
            server.submit(cmd[7:])
        elif cmd == 'exit':
            os._exit(0)

if __name__ == '__main__':
    import sys
    if len(sys.argv) == 2:
        console(int(sys.argv[1]))
        
