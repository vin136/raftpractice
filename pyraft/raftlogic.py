# raftlogic.py
#
# Core logic of the Raft algorithm without any I/O or concurrency
# elements.  In earlier code such as the traffic light problem, I used
# a layered design.  I would like to do something similar for Raft
# because I'd like to have some code that I can more easily test and
# debug.
#
# This might be the "Consensus Module" as shown in Figure 1 (think about).

from dataclasses import dataclass
import random

import raftconfig
from raftlog import LogEntry, RaftLog

# Base class for messages. All messages must encode their destination
@dataclass
class RaftMessage:
    dest : int

# Message sent from Leader -> Follower to update log
@dataclass
class AppendEntries(RaftMessage):
    term : int
    leader_id : int
    prev_log_index : int
    prev_log_term : int
    entries : list[LogEntry]
    leader_commit : int

# Response sent from Follower -> Leader 
@dataclass
class AppendEntriesResponse(RaftMessage):
    term : int
    follower_id : int  # Needed so leader knows who sent response
    success : bool
    match_index : int  # Needed so leader can update match_index

# Sent from Candidate -> Follower
@dataclass
class RequestVote(RaftMessage):
    term : int
    candidate_id: int
    last_log_index : int
    last_log_term : int

# Sent from Follower -> Candidate
@dataclass
class RequestVoteResponse(RaftMessage):
    term : int
    follower_id: int
    vote_granted: bool
    
# I like making *EVERYTHING* a message.  Even clocks and client commands

# Application -> Leader to add a command to the log
@dataclass
class SubmitCommand(RaftMessage):
    command : str

# Runtime -> Server to provide a time update
@dataclass
class Clock(RaftMessage):
    time_delta : float        # time increment

# Runtime -> Server to make it restart.
# This would never happen in normal operation, but
# it might be useful in the context of testing (both
# under simulation and on an actual network).
@dataclass
class Restart(RaftMessage):
    pass

class RaftLogic:
    def __init__(self, nodenum:int, cluster_size:int, log=None):
        # Need to know some basic information about cluster configuration
        self.nodenum = nodenum
        self.cluster_size = cluster_size
        self.peers = [ n for n in range(1, cluster_size+1) if n != nodenum ]
        
        # Persistent state on all servers
        self.current_term = 0
        self.voted_for = None
        self.log = log or RaftLog([LogEntry(0, '')])  

        # Volatile state on all servers
        self.commit_index = 0
        
        # Volatile state on leaders
        self.next_index = { }   # Index of next log entry to send
        self.match_index = { }  # Index of highest log entry known to be replicated

        # Internal implementation
        self.role = 'FOLLOWER'

        # Outgoing messages (staged by the send() method)
        self._outbox = [ ]
        # Votes received in an election
        self._votes_received = { }
        
        # Timing.  The leader is supposed to update its followers on
        # periodic timing interval (the heartbeat).  This variable
        # holds the current update deadline for each follower.
        # It gets updated every time an AppendEntries message gets
        # sent out.
        self._update_time = { peer: raftconfig.UPDATE_TIME for peer in self.peers }
        self._election_time = 0
        self._reset_election_timeout()

    def _restart(self):
        # Reset a server back to its initial start state.
        # Note: Does not reset peristent state. Only volatile state.
        self.role = 'FOLLOWER'
        self.commit_index = 0
        self.next_index = { }
        self.match_index = { }
        self._update_time = { peer: raftconfig.UPDATE_TIME for peer in self.peers }
        self._outbox = [ ]
        self._votes_received = { }
        self._reset_election_timeout()
        
    def _reset_election_timeout(self):
        self._election_time = raftconfig.ELECTION_TIMEOUT + random.random()*raftconfig.ELECTION_RANDOM
        
    def _become_leader(self):
        assert self.role != 'LEADER', "already leader"
        # See Figure 2 for initialization rules
        last_log_index = self.log.last_log_index()
        for follower in self.peers:
            self.next_index[follower] = last_log_index + 1
            self.match_index[follower] = 0
        self.role = 'LEADER'

    def _become_candidate(self):
        self.current_term += 1
        self.voted_for = self.nodenum     # I vote for me
        self._votes_received = { }         # Status of received votes
        self.next_index = { }
        self.match_index = { }
        self.role = 'CANDIDATE'

    # Helper function to check the term of incoming messages.
    # If the term is less than the current term, we do nothing, but
    # we must reject the message (return False).  If the term
    # is greater than the current term, we have to become follower.
    def _check_term(self, msgterm: int) -> bool:
        if msgterm < self.current_term:
            # The message is from an old term. Reject entirely
            return False
        
        elif msgterm > self.current_term:
            # Message is from a new term.  We accept, but become follower
            self.current_term = msgterm
            self.voted_for = None
            self.role = 'FOLLOWER'
            self.next_index = { }
            self.match_index = { }

        return True
        
    # Discussion: In the "Actor Model", the sender of a message
    # doesn't wait for the message to be delivered. Because of that,
    # there is considerable flexibility.  Maybe it can be more like the
    # post office. Messages get dropped into a mailbox.  At some
    # point later, a mail carrier comes by to collect the messages.
    # How and when that occurs is not really our concern.
    #
    # Some nice things: No dependence on libraries, sockets, threads,
    # timers, etc.  Super simple to code.
    def send(self, msg: RaftMessage):
        self._outbox.append(msg)

    # Empty and return all pending messages in the outbox.
    def get_outgoing_messages(self):
        result = self._outbox[:]
        self._outbox.clear()
        return result
        
    # Process a single incoming message.
    #
    # Discussion: I like having a single point of handling for
    # all messages.  Some message has arrived (we don't really know
    # the details of how--nor do we care). This method will process
    # the message in some way.   If there is some response to
    # the message, it will be sitting in the outbox afterwards.
    def handle_message(self, msg: RaftMessage):
        # These are related to various invariants that I want to enforce.
        # If violated, it means something is seriously broken. 
        orig_term = self.current_term
        orig_commit_index = self.commit_index
        orig_match_index = [ self.match_index.get(peer, 0) for peer in self.peers ]
        orig_committed_entry = self.log.get_entries(orig_commit_index, orig_commit_index + 1)
        
        self._dispatch_message(msg)

        # Special case
        if isinstance(msg, Restart):
            return
        
        # Verify monotonic increasing on selected values from paper
        assert self.current_term >= orig_term,  "term must increase monotonically"
        assert self.commit_index >= orig_commit_index, "commit_index must increase monotonically"
        if self.role == 'LEADER':
            assert [ self.match_index.get(peer, 0) for peer in self.peers] >= orig_match_index, \
                ("match_index values must increase monotonically", orig_match_index, self.match_index)

        # This is a check to make sure we didn't accidentally overwrite
        # an already committed entry.  
        assert self.log.get_entries(orig_commit_index, orig_commit_index+1) == orig_committed_entry, "last committed entry changed!"

    def _dispatch_message(self, msg: RaftMessage):
        if isinstance(msg, AppendEntries):
            self._handle_append_entries(msg)
        elif isinstance(msg, AppendEntriesResponse):
            self._handle_append_entries_response(msg)
        elif isinstance(msg, RequestVote):
            self._handle_request_vote(msg)
        elif isinstance(msg, RequestVoteResponse):
            self._handle_request_vote_response(msg)
        elif isinstance(msg, SubmitCommand):
            self._handle_submit_command(msg)
        elif isinstance(msg, Clock):
            self._handle_clock(msg)
        elif isinstance(msg, Restart):
            self._restart()
        else:
            raise RuntimeError(f"Unknown message {msg}")
        
    # (1) There must be a way for clients to add new commands on a leader
    def _handle_submit_command(self, msg: SubmitCommand):
        if self.role == 'LEADER':
            self.log.add_command(self.current_term, msg.command)
        # Do we immediately send AppendEntries?
        # In visualizer: not sent if already in progress.

    # Discussion: The clock message contains nothing more than time-delta
    # value that indicates the passage of time.  We'll use this to
    # update some internal timers.  We may decide to update followers
    # or call an election timeout.
    #
    # Note: The decision of when to send messages like AppendEntries
    # is entirely internal to the RaftLogic.  The outer control layer
    # knows nothing about that--it just needs to generate periodic
    # "Clock" messages. 
    def _handle_clock(self, msg: Clock):
        # Handle election timeout on non-leaders
        if self.role != 'LEADER':
            self._election_time -= msg.time_delta
            if self._election_time < 0:
                self._become_candidate()
                self._reset_election_timeout()
                self._update_all_followers()
        
        # Handle follower updates
        for peer in self.peers:
            self._update_time[peer] -= msg.time_delta
            if self._update_time[peer] < 0:
                self._update_follower(peer)
            
        
    # (2) There must be a way for the leader to update it's followers
    def _update_follower(self, follower:int):
        self._update_time[follower] = raftconfig.UPDATE_TIME
        if self.role == 'LEADER':
            self._send_append_entries(follower)
        elif self.role == 'CANDIDATE':
            self._send_request_vote(follower)

    def _update_all_followers(self):
        for peer in self.peers:
            self._update_follower(peer)
            
    def _send_append_entries(self, follower:int, empty=False):
        # Send AppendEntries
        prev_log_index = self.next_index[follower] - 1
        last_log_index = prev_log_index if empty else self.log.last_log_index()
        # last_log_index = self.log.last_log_index()        
        # Note: This includes the prior log entry that we look at to
        # determine the value of prev_log_term. 
        entries = self.log.get_entries(prev_log_index, last_log_index+1)
        prev_log_term = entries[0].term
        self.send(
            AppendEntries(
                dest=follower,
                leader_id=self.nodenum,
                term=self.current_term,
                prev_log_index = prev_log_index,
                prev_log_term = prev_log_term,
                entries=entries[1:raftconfig.MAX_SEND_ENTRIES],   # Note: Don't send entry at [prev_log_index]
                leader_commit=self.commit_index,
            )
        )

    def _send_request_vote(self, follower: int):
        # We don't send requests to followers who have already responded
        if follower in self._votes_received:
            return
        self.send(
            RequestVote(
                dest=follower,
                term=self.current_term,
                candidate_id=self.nodenum,
                last_log_index=self.log.last_log_index(),
                last_log_term=self.log.last_log_term()
            )
        )
        
    # (3) Followers must be able to receive the AppendEntries
    def _handle_append_entries(self, msg: AppendEntries):
        if not self._check_term(msg.term):
            # This is an out of date message from old leader. Must ignore.
            success = False
        else:
            # If AppendEntries received from new leader, convert to follower.
            # See Figure 2, "Rules for Servers", "Candidate"
            if self.role == 'CANDIDATE':
                self.role = 'FOLLOWER'
            self._reset_election_timeout()  
            success = self.log.append_entries(msg.prev_log_index,
                                              msg.prev_log_term,
                                              msg.entries)
        # The leader learns information about the follower based on our
        # response.   Although the Raft paper only describes "success"
        # in the response, we really need more information than this.
        # The Raft visualizer shows the presence of a "matchIndex" value
        # in the response that tells the leader how many matching
        # log entries are present.     We should do the same.

        if success:
            match_index = msg.prev_log_index + len(msg.entries)

            # See if we can advance the leader commit index.
            # Carefully read Figure 2 part on "Receiver Implementation"
            # for AppendEntries.
            if msg.leader_commit > self.commit_index:
                self.commit_index = max(min(msg.leader_commit, match_index),
                                        self.commit_index)
            
        else:
            match_index = 0

        self.send(
            AppendEntriesResponse(
                dest=msg.leader_id,
                follower_id=self.nodenum,    # Who is sending response?
                term=self.current_term,
                success=success,
                match_index=match_index      # Missing in paper 
            )
        )

    # (4) Leader must receive the response
    def _handle_append_entries_response(self, resp: AppendEntriesResponse):
        if not self._check_term(resp.term) or self.role != 'LEADER':
            return
        
        if resp.success:
            # The append entries worked!  We update next_index and match_index
            self.match_index[resp.follower_id] = max(self.match_index[resp.follower_id], resp.match_index)
            self.next_index[resp.follower_id] = self.match_index[resp.follower_id] + 1

            # Advance the commit_index if we can.
            # Note: You can find the commit_index by sorting all of the match_index
            # values (including leader) and taking the median. 
            match_indices = sorted([self.log.last_log_index()] + list(self.match_index.values()))
            new_commit_index = match_indices[len(match_indices) // 2]
            if new_commit_index > self.commit_index: # and self.log.get_term(new_commit_index) == self.current_term:
                self.commit_index = new_commit_index

            if self.log.last_log_index() >= self.next_index[resp.follower_id]:
                self._update_follower(resp.follower_id)
                
        else:
            # It failed.  Back up one entry and retry
            if self.next_index[resp.follower_id] > 1:
                self.next_index[resp.follower_id] -= 1

            # If the append entries fails, reply immediately with a
            # retry.  Since we don't know how many times to retry,
            # going to send empty entries until it works.
            self._send_append_entries(resp.follower_id, empty=True)

    def _handle_request_vote(self, msg: RequestVote):
        # 1. Can only vote once in a given term
        # 2. Can only grant vote if candidate log is at least as up-to-date
        #    as my own log.
        if not self._check_term(msg.term):
            # This is an out of date message. Must ignore, but reply
            # false to send the current term number to the candidate.
            vote_granted = False
        else:
            if self.voted_for and self.voted_for != msg.candidate_id:
                # We already voted for someone else
                vote_granted = False
            else:
                # We only grant the vote if the candidate's log is
                # at least as up to date as our own log.  This requires
                # *VERY* careful reading of section 5.4.1 (see the
                # last paragraph).
                #
                # "If the logs have last entries with different terms,
                # then the log with the later term is more up-to-date.
                # If the logs end with the same term, then whichever
                # log is longer is more up-to-date."
                my_last_log_index = self.log.last_log_index()
                my_last_log_term = self.log.last_log_term()
                if my_last_log_term > msg.last_log_term:
                    vote_granted = False
                elif my_last_log_term < msg.last_log_term:
                    vote_granted = True
                else:
                    vote_granted = msg.last_log_index >= my_last_log_index

        if vote_granted:
            self.voted_for = msg.candidate_id
            # If we give the vote to someone, there is a good chance
            # they will become leader.  So, we reset our election timer.
            self._reset_election_timeout()
            
        self.send(
            RequestVoteResponse(dest=msg.candidate_id,
                                term=self.current_term,
                                follower_id=self.nodenum,
                                vote_granted=vote_granted)
            )

    def _handle_request_vote_response(self, resp: RequestVoteResponse):
        # 1. Must collect votes.
        # 2. Only become leader if a majority of "yes" votes received.
        if not self._check_term(resp.term) or self.role != 'CANDIDATE':
            return

        # Record their vote
        self._votes_received[resp.follower_id] = resp.vote_granted

        # Determine if we have enough votes to become leader
        if sum(self._votes_received.values()) >= (len(self.peers) // 2):
            self._become_leader()
            # Upon becoming leader, we need to send an "empty" heartbeat.
            for peer in self.peers:
                self._send_append_entries(peer, empty=True)

def test_update_follower():
    leader = RaftLogic(1, 2)      # Node 1 of 2
    leader._become_leader()

    leader.handle_message(SubmitCommand(dest=1, command='set x 42'))
    leader._update_follower(2)

    # What am I expecting the leader to send?
    assert leader.get_outgoing_messages() == [
        AppendEntries(dest=2,
                      term=0,
                      leader_id=1,
                      prev_log_index=0,
                      prev_log_term=0,
                      entries=[LogEntry(0, 'set x 42')],
                      leader_commit=leader.commit_index)
        ]
    
def test_successful_append_entries():
    # Test an successful append_entries exchange
    # between leader and follower

    leader = RaftLogic(1, 2)      # Node 1 of 2
    leader._become_leader()
    
    follower = RaftLogic(2, 2)    # Node 2 of 2

    leader.handle_message(SubmitCommand(dest=1, command='set x 42'))
    leader._update_follower(2)
    follower.handle_message(leader.get_outgoing_messages()[0])
    leader.handle_message(follower.get_outgoing_messages()[0])

    assert leader.log == follower.log
    assert leader.match_index[2] == 1
    assert leader.next_index[2] == 2

# Discussion:  One of the challenges of Raft is that there are
# lot of things that can go wrong and a lot of edge cases.
# For testing, it might make sense to focus on "big picture"
# behavior.   As an example, the sole job of the leader is
# to make every follower look exactly like the leader
# (this is the whole point of "replication").   The Raft
# paper describes various corner cases such as those shown
# in Figure 7.    Maybe that can form the foundation of
# some kind of test.
#
# As an example, set up a leader as shown in Figure 7.
# Then set up a follower in each of the configurations
# shown (a)-(f).  Have the leader update the follower.
# Verify that the follower now matches the leader.

def test_replicate(leader_term, leader_log_terms, follower_log_terms):
    def make_log(terms):
        return RaftLog([LogEntry(0, '')] +
                       [LogEntry(t, '') for t in terms])
    leader = RaftLogic(1, 2)    # Node 1 of 2
    leader.log = make_log(leader_log_terms)
    leader.current_term = leader_term
    leader._become_leader()
    
    follower = RaftLogic(2, 2)  # Node 2 of 2
    follower.log = make_log(follower_log_terms)
    follower.current_term = leader.current_term

    # Have the leader update it's follower
    leader._update_follower(2)
    
    # Process all resulting messages (until there are none)
    while (outgoing := leader.get_outgoing_messages()):
        for msg in outgoing:
            assert msg.dest == 2
            follower.handle_message(msg)
            for resp in follower.get_outgoing_messages():
                assert resp.dest == 1
                leader.handle_message(resp)

    assert leader.log == follower.log, (leader.log, follower.log)

def test_figure_7():
    # Note: Adding an entry for term 8 on leader (not shown in figure)
    # (a)
    test_replicate(8,
                   [1,1,1,4,4,5,5,6,6,6,8],
                   [1,1,1,4,4,5,5,6,6])
    # (b)
    test_replicate(8,
                   [1,1,1,4,4,5,5,6,6,6,8],
                   [1,1,1,4])
    # (c)
    test_replicate(8,
                   [1,1,1,4,4,5,5,6,6,6,8],
                   [1,1,1,4,4,5,5,6,6,6,6])
    # (d)
    test_replicate(8,
                   [1,1,1,4,4,5,5,6,6,6,8],
                   [1,1,1,4,4,5,5,6,6,6,7,7])
    # (e)
    test_replicate(8,
                   [1,1,1,4,4,5,5,6,6,6,8],
                   [1,1,1,4,4,4,4])
    # (f)
    test_replicate(8,
                   [1,1,1,4,4,5,5,6,6,6,8],
                   [1,1,1,2,2,2,3,3,3,3,3])

if __name__ == '__main__':
    test_update_follower()
    test_successful_append_entries()
    test_figure_7()
    
    

    
    
    
    
    

        

    
