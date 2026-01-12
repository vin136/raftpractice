# raftlog.py
#
# The Raft transaction log.  Figure 1 shows it as a separate
# thing.  It is also supposed to have some features like
# persistence.  So, it probably makes sense to define it
# as its own class.

# Project 4: Implement the Raft Log and the core append_entries()
# operation as a completely stand-alone thing that can be tested
# and debugged independently of everything else.

from dataclasses import dataclass

@dataclass
class LogEntry:
    term : int       # Term of leader that added command to log
    command : str    # Application command

# Commentary: "command" is part of the application (KV Store). Raft
# never looks at the command at all--it's only concerned with the term.
    
class RaftLog:
    def __init__(self, initial_entries, base_index=0):
        # To force 1-based indexing, I force the log to be initialized
        # with at least one entry in it.  This can serve as some kind of
        # "dummy value" to sit at index 0. 
        assert len(initial_entries) > 0, "Must always have at least 1 entry"

        # Note: I am interested in the problem of log compaction
        # where Raft deletes earlier parts of the log.  The base_index
        # value is the lowest log index that's stored.
        self._base_index = base_index
        self._entries = initial_entries

    def __repr__(self):
        return f'RaftLog({self._entries})'

    def __eq__(self, other):
        return (self._base_index, self._entries) == (other._base_index, other._entries)
    
    # Method used by leaders to add a new entry. This always works.
    def add_command(self, leader_term: int, command:str):
        assert leader_term >= self._entries[-1].term, "term must be monotonic"
        self._entries.append(LogEntry(term=leader_term,
                                      command=command))

    # Helper method to return last index
    def last_log_index(self):
        return self._base_index + len(self._entries)-1

    # Helper to return last term
    def last_log_term(self):
        return self._entries[-1].term
    
    # Return a subset of entries between [start, end)
    def get_entries(self, start, end):
        assert start >= self._base_index, "start out of range"
        assert end >= start and end <= self._base_index + len(self._entries), "end out of range"
        return self._entries[start-self._base_index:end-self._base_index]

    # Get the term at a specific index
    def get_term(self, n: int) -> int:
        assert n >= self._base_index, "get_term out of range"
        assert n < self._base_index + len(self._entries), "get_term out of range"
        return self._entries[n - self._base_index].term

    # This is the core operation that a leader uses to add entries
    # to a follower log.  This either works or fails.  A boolean is
    # returned to indicate success.
    def append_entries(self,
                       prev_log_index: int,
                       prev_log_term: int,
                       entries: list[LogEntry]) -> bool:
        # The log is not allowed to have gaps in it.
        if prev_log_index >= len(self._entries) + self._base_index:
            return False
        # The term of the prior log entry has to match prev_log_term.
        if self._entries[prev_log_index-self._base_index].term != prev_log_term:
            return False
        # "If an existing entry conflicts with a new one (same index
        # but different terms), delete the existing entry and all that
        # follow it."
        n = prev_log_index + 1
        for entry in entries:
            if n >= self._base_index + len(self._entries):
                break
            if self._entries[n-self._base_index].term != entry.term:
                del self._entries[n-self._base_index:]
                break
            n += 1

        self._entries[prev_log_index+1-self._base_index:prev_log_index+1+len(entries)-self._base_index] = entries
        return True

    
    
def test_log():
    log = RaftLog([LogEntry(1, '')])
    assert log.append_entries(prev_log_index=0,
                              prev_log_term=1,
                              entries=[LogEntry(1, 'abc')]) == True
    assert log._entries == [LogEntry(1, ''), LogEntry(1, 'abc') ]

    # Repeated operations should produce the same result (idempotence)
    assert log.append_entries(prev_log_index=0,
                              prev_log_term=1,
                              entries=[LogEntry(1, 'abc')]) == True
    assert log._entries == [LogEntry(1, ''), LogEntry(1, 'abc') ]
    
    # Log should not have gaps in it
    assert log.append_entries(prev_log_index=2,
                              prev_log_term=1,
                              entries=[LogEntry(1, 'xyz')]) == False

    # The prev_log_term has to match up correctly
    assert log.append_entries(prev_log_index=1,
                              prev_log_term=2,
                              entries=[LogEntry(1, 'xyz')]) == False

    # If you try to append an empty list of entries, True/False
    # should be returned if appending would have worked at that index.
    assert log.append_entries(prev_log_index=1,
                              prev_log_term=1,
                              entries=[]) == True
    assert log.append_entries(prev_log_index=1,
                              prev_log_term=2,   # bad
                              entries=[]) == False  

    # Tricky edge case.  If there are existing log entries in positions
    # that would be occupied by new entries, they must be deleted. However,
    # this only occurs if the terms are different.
    log = RaftLog([LogEntry(1, ''),
                   LogEntry(1, 'a'),
                   LogEntry(1, 'b'),
                   LogEntry(1, 'c'),    # should be replaced
                   LogEntry(1, 'd')])   # should be deleted
    
    assert log.append_entries(prev_log_index=1,
                              prev_log_term=1,
                              entries=[LogEntry(1, 'b'),
                                       LogEntry(2, 'e')]) == True
    assert log._entries == [LogEntry(1, ''),
                            LogEntry(1, 'a'),
                            LogEntry(1, 'b'),
                            LogEntry(2, 'e')]

    # Test some of the helper methods
    log = RaftLog([LogEntry(1, '')])
    log.add_command(2, 'abc')
    assert log.last_log_index() == 1

# A core feature of the Raft log is that *any* previously successful
# appendEntries operation should be successful if it were to be
# repeated for some reason (idempotency).  Might be able to
# build some kind of randomized test around this expected behavior.

def test_repeated(nsteps):
    import random
    initial_entries = [ LogEntry(1, ''),
                        LogEntry(1, 'a'),
                        LogEntry(1, 'b'),
                        LogEntry(2, 'c'),
                        LogEntry(2, 'd'),
                        LogEntry(3, 'e'),
                        LogEntry(4, 'f'),
                        LogEntry(4, 'g') ]
    log = RaftLog(initial_entries)
    for _ in range(nsteps):
        # Generate a random operation that should succeed and leave log
        # unchanged
        prev_log_index = random.randint(0, len(initial_entries)-1)
        prev_log_term = initial_entries[prev_log_index].term
        entries = initial_entries[prev_log_index+1:random.randint(prev_log_index+1, len(initial_entries))]
        assert log.append_entries(prev_log_index, prev_log_term, entries) == True
        assert log._entries == initial_entries
    
if __name__ == '__main__':
    test_log()
    test_repeated(1000)
    
    
