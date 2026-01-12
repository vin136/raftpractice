# rafttest.py
#
# What is our testing strategy for Raft?  This file intends to find out.

import raftconfig
from raftlog import RaftLog, LogEntry
from raftlogic import RaftLogic, Clock, SubmitCommand, Restart

# Make a log file with a specified list of terms.
# Note: Raft never concerns itself with the application command.
# Thus, we'll ignore that by setting it to a dummy value.
def make_log(terms):
    return RaftLog([LogEntry(0, '')] +    # Dummy entry
                   [LogEntry(t, '') for t in terms])

# Simulate messages being delivered on a "fake" Raft cluster.
# This runs until no more messages of any kind are available
# to deliver.  
def deliver_all_messages(cluster, initial_messages=(), dead=()):
    import random
    messages = list(initial_messages)
    while True:
        # Collect all of the outgoing messages (if any)
        for node in cluster[1:]:
            if node not in dead:
                messages.extend(node.get_outgoing_messages())

        # Discussion: I want to introduce various forms of randomness
        # into simulation to see how the algorithm responds.  This is
        # somewhat inspired by TLA+, but obviously it's not at the
        # same level of detail as that.  But, Raft needs to run in a
        # hostile environment where anything can happen at any time.

        # Idea: Introduce a slight timing "jitter" somewhere so
        # all nodes aren't completely in lock-step on timing
        if random.random() < 0.001:
            messages.append(Clock(dest=random.randint(1, len(cluster)-1),
                                  time_delta=random.random()*raftconfig.CLOCK_TICK))

        # Idea: Introduce a bit of randomness in message delivery order
        random.shuffle(messages)
        
        # Now deliver all of the messages
        if not messages:
            break
        for msg in messages:
            if msg.dest not in dead:
                # Idea: Randomly drop messages
                if random.random() < 0.001:
                    continue
                cluster[msg.dest].handle_message(msg)
                # Idea: Randomly duplicate a message (idempotency)
                if random.random() < 0.001:
                    messages.append(msg)
            # Validate some of the rules listed in Figure 3
            check_leaders(cluster)
        messages = []

def check_leaders(cluster):
    # Election Safety: At most one leader can be elected in a given term
    leader_terms = [ ]
    for node in cluster[1:]:
        if node.role == 'LEADER':
            leader_terms.append(node.current_term)
    assert len(leader_terms) == len(set(leader_terms)), "More than one leader with same term"
        
# The Raft paper shows some figures with different log
# configurations. These functions recreate the figures
# and return a list of Raft logic nodes.  Note: node[0]
# is set to dummy value because of 1-based indexing.

def make_figure_6(term: int):
    nodes = [
             RaftLogic(1, 5, log=make_log([1,1,1,2,3,3,3,3])),
             RaftLogic(2, 5, log=make_log([1,1,1,2,3])),
             RaftLogic(3, 5, log=make_log([1,1,1,2,3,3,3,3])),
             RaftLogic(4, 5, log=make_log([1,1])),
             RaftLogic(5, 5, log=make_log([1,1,1,2,3,3,3])),
             ]
    for n in nodes:
        n.current_term = term
    return [ None ] + nodes


def make_figure_7(term: int):
    nodes = [
             RaftLogic(1, 7, log=make_log([1,1,1,4,4,5,5,6,6,6])),
             RaftLogic(2, 7, log=make_log([1,1,1,4,4,5,5,6,6])),
             RaftLogic(3, 7, log=make_log([1,1,1,4])),
             RaftLogic(4, 7, log=make_log([1,1,1,4,4,5,5,6,6,6,6])),
             RaftLogic(5, 7, log=make_log([1,1,1,4,4,5,5,6,6,6,7,7])),
             RaftLogic(6, 7, log=make_log([1,1,1,4,4,4,4])),
             RaftLogic(7, 7, log=make_log([1,1,1,2,2,2,3,3,3,3])),
            ]
    for n in nodes:
        n.current_term = term
    return [ None ] + nodes

# This aims to test the core high-level functionality of Raft. Given
# a cluster of servers all in a follower state, if one executes
# nothing more than a series of clock ticks, the servers should
# elect a leader, the leader should replicate its log, and
# the commit_index should be set to the end of the leader log
# across all servers.   The algorithm involves a certain
# randomness (leader elections) as does the deliver_all_messages()
# function above.  If running repeatedly, it has the effect
# of "fuzzing" the Raft implementation with slightly random inputs.

def test_replicate(make_cluster, dead=(), repeat=1, ticks=1000):
    def run_once():
        cluster = make_cluster()
        
        # If we execute clock ticks on all nodes for awhile, one
        # of the machines should become leader and update all of the
        # other machines
        clocks = [ Clock(node.nodenum, raftconfig.CLOCK_TICK)
                   for node in cluster[1:] ]

        # Try to elect a leader
        leader = None
        for _ in range(ticks):
            deliver_all_messages(cluster, clocks)
            # Find the leader
            for node in cluster[1:]:
                if node.role == 'LEADER':
                    leader = node
            if leader:
                break
        else:
            if len(dead) < len(cluster) // 2:
                # Good. There shouldn't be a lead (no quorum)
                return
            else:
                assert False, "No leader elected!"

        # Add a new command on the leader.  Note: A new leader
        # will never commit prior log entries without also
        # committing a log entry from its own term (see Figure 8).
        # The purpose of doing this is to force the leader to
        # advance its commit index so we can verify replication below.
        leader.handle_message(SubmitCommand(dest=leader, command=''))

        # Have leader update through clock ticks
        for _ in range(ticks):
            deliver_all_messages(cluster, clocks)

        # Verify that commit index matches.  Is this enough?
        assert leader.commit_index == leader.log.last_log_index(), leader.commit_index
        for node in cluster[1:]:
            if node.nodenum not in dead:
                assert node.commit_index == leader.commit_index

    while repeat > 0:
        run_once()
        repeat -= 1

# Run Raft for awhile with random server restarts, elections,
# client commands, etc.   The objective here is to try and
# make the logic violate one of its invariant checks.
def test_chaos(cluster, dead=(), repeat=1, ticks=100000):
    import random

    clocks = [ Clock(node.nodenum, raftconfig.CLOCK_TICK)
                   for node in cluster[1:] ]

    while ticks > 0:
        ticks -= 1
        deliver_all_messages(cluster, clocks)
        # Node timeout.  Becomes a candidate
        if random.random() < 0.0001:
            dest = random.randint(1, len(cluster)-1)
            cluster[dest].handle_message(Clock(dest, time_delta=100000))
            
        # Randomly make a node restart.
        if random.random() < 0.0001:
            dest = random.randint(1, len(cluster)-1)
            cluster[dest].handle_message(Restart(dest))

        # Add a new command on the leader.
        if random.random() < 0.0001:
            for node in cluster[1:]:
                if node.role == 'LEADER':
                    node.handle_message(SubmitCommand(node.nodenum, command=''))
                    break
        
if __name__ == '__main__':
    repeat=10
    test_replicate(lambda: make_figure_6(term=3), repeat=repeat)
    test_replicate(lambda: make_figure_6(term=3), dead=[2,3], repeat=repeat)
    test_replicate(lambda: make_figure_6(term=3), dead=[2,3,4], repeat=repeat)
    for i in range(repeat):
        test_chaos(make_figure_6(term=3))
    
    

    
    
        
