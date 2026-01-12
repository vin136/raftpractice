# kvapp.py
#
# Discussion: The goal of Raft is to make it possible to implement
# a replicated application.  However, a critical part of that
# is actually having an application!    This file implements
# the basic logic of a Key-Value DB application as a standalone
# object.   
#
# Discussion: One general design issue of the application is
# in the handling of errors.  Suppose a 'get' operation is
# performed for a non-existent key.  What happens?  The
# "Python" thing to do would be to raise an exception.  However,
# that doesn't translate well to the network.  Not sure you
# need to solve that problem now, but it's generally something
# to think about.

class KVApp:
    def __init__(self):
        self._data = { }

    def get(self, key: str) -> str:
        return self._data.get(key, '')

    def set(self, key:str, value: str) -> str:
        self._data[key] = value
        return 'ok'

    def delete(self, key:str) -> str:
        if key in self._data:
            del self._data[key]
        return 'ok'

    def snapshot(self, filename) -> str:
        # Write all of the stored data to a file.  Note: this
        # would probably require more thought, but for now,
        # just using repr() and eval() to encode/decode data.
        with open(filename, "w") as file:
            for item in self._data.items():
                file.write(repr(item))
                file.write('\n')
        return 'ok'

    def restore(self, filename) -> str:
        # Restore data from a snapshot
        self._data.clear()
        with open(filename, "r") as file:
            for line in file:
                key, value = eval(line)
                self._data[key] = value
        return 'ok'

# I should be able to write some basic tests on the application
def test_app():
    kv = KVApp()
    assert kv.set('x', 'abc') == 'ok'
    assert kv.get('x') == 'abc'
    assert kv.delete('x') == 'ok'
    assert kv.get('x') == ''

def test_snapshot():
    kv = KVApp()
    kv.set('x', 'abc')
    kv.set('y', '123')
    assert kv.snapshot('test-snapshot') == 'ok'

    kv2 = KVApp()
    assert kv2.restore('test-snapshot') == 'ok'
    assert kv2.get('x') == 'abc'
    assert kv2.get('y') == '123'

if __name__ == '__main__':
    test_app()
    test_snapshot()
    

    
