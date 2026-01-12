# raftconfig.py
#
# There needs to be some kind of configuration of the Raft cluster
# that specifies network addresses and other information.   In
# a "production" system, this would probably be in some sort of config
# file, but for our purposes, it's easier to hard-code it in here.

# In the implementation, I will use a logical server address like
# 1 or 2.  For example, send a message from Node 1 to Node 2.
# However, at some point, these will need to be mapped to actual
# network addresses.

# Caution: Raft paper uses 1-based indexing for everything.  The
# Raft visualizer uses 1-based indexing.   I am going to use
# 1-based indexing.  So, nodes 1-5.

SERVERS = {
    1 : ('localhost', 15000),
    2 : ('localhost', 16000),
    3 : ('localhost', 17000),
    4 : ('localhost', 18000),
    5 : ('localhost', 19000)
    }

# Might be other configuration related to timeouts, etc.
UPDATE_TIME = 1.0         # Time between leader updates (the heartbeat)
CLOCK_TICK = 0.1          # How often to generate a clock tick (in runtime)

ELECTION_TIMEOUT = 5.0    # Minimum election timeout
ELECTION_RANDOM = 5.0     # Amount of randomness to add to it

MAX_SEND_ENTRIES = 100    # Maximum number of entries to send in a single AppendEntries
