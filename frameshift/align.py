"""Align the printed numbers with the reference list, like two strands of DNA.

A lost entry, or an entry that stands in the list twice, moves all later numbers by a constant: a frameshift.
Walk through the printed numbers 1, 2, 3 ... and remember the offset s: number n really means entry n + s.
A healthy paper stays at s = 0. Every change of s costs bits, every number pays or costs its evidence:

    match   number n means entry n + s        + evidence in bits
    lost    number n has no entry at all      s falls by one per lost number, OPEN once, LOST for each further one
    jump    s changes between two numbers     OPEN once, MORE for each further place; HOME for a jump back to 0

There are more such walks than atoms in the universe. `odds` adds up all of them exactly, forward and backward,
in time (numbers x offsets), and gives the probability that the paper is shifted, and where.
"""
import math

OPEN, MORE, HOME = 13.0, 0.5, 5.0       # bits, fitted on the 11,628 papers of the building set and three used final sets: see experiment/PLAN.md
LOST = 2.0                              # more than a sentence costs that shares no word with its entry, so "lost" is no way out
NO = float("-inf")


def add(a, b):
    """log2(2**a + 2**b)"""
    if a < b:
        a, b = b, a
    return a if a - b > 60 or b == NO else a + math.log2(1 + 2 ** (b - a))


def jumps(value, home, into_home):
    """For each offset: all ways to be there after a possible jump. `home` is the index of offset 0.

    Forward (into_home) a jump that ends at 0 is cheap. Backward the same jumps are read from the other end.
    """
    out = list(value)
    for order in (range(len(value)), range(len(value) - 1, -1, -1)):       # upwards, then downwards
        run = NO
        for s in order:
            if not (into_home and s == home):
                out[s] = add(out[s], run)
            if into_home or s != home:
                run = add(run - MORE, value[s] - OPEN)
            else:
                run = run - MORE                                           # a jump to 0 is counted below
    if into_home:
        for s, v in enumerate(value):
            if s != home:
                out[home] = add(out[home], v - HOME)
    else:
        for s in range(len(value)):
            if s != home:
                out[s] = add(out[s], value[home] - HOME)
    return out


def step(match, lost, row):
    """All walks up to this number, from all walks up to the number before."""
    size = len(row)
    ready = jumps([add(a, b) for a, b in zip(match, lost)], size // 2, True)
    new_match = [NO if row[s] is None else ready[s] + row[s] for s in range(size)]
    new_lost = [add(match[s + 1] - OPEN, lost[s + 1] - LOST) if s + 1 < size else NO for s in range(size)]
    return new_match, new_lost


def step_back(match, lost, row):
    """The same step from the other end: all ways to finish, as seen before this number."""
    size = len(row)
    ready = jumps([NO if row[s] is None else match[s] + row[s] for s in range(size)], size // 2, False)
    down = [NO] + lost[:-1]
    return ([add(ready[s], down[s] - OPEN) for s in range(size)], [add(ready[s], down[s] - LOST) for s in range(size)])


def walk(rows):
    """The sums after 0, 1, 2 ... numbers, as pairs (last number matched, last number lost)."""
    size, home = len(rows[0]), len(rows[0]) // 2
    state = [0.0 if s == home else NO for s in range(size)], [NO] * size
    yield state
    for row in rows:
        state = step(*state, row)
        yield state


def log_odds(rows, end):
    """log2 odds that the paper is shifted: all walks against the one walk that never leaves offset 0."""
    everything = NO
    for v in (*end[0], *end[1]):
        everything = add(everything, v)
    share = 2 ** (sum(row[len(row) // 2] for row in rows) - everything)
    return 60.0 if share < 2 ** -60 else -60.0 if share >= 1 else math.log2(1 / share - 1), everything


def score(rows):
    """Only the log2 odds: half of the work of `odds`."""
    for state in walk(rows):
        pass
    return log_odds(rows, state)[0]


def odds(rows):
    """(log2 odds that the paper is shifted, for each number a dict: offset -> probability, None -> no entry)"""
    size, home = len(rows[0]), len(rows[0]) // 2
    forward = list(walk(rows))
    total, everything = log_odds(rows, forward[-1])
    behind = [0.0] * size, [0.0] * size
    where = []
    for row, (fm, fl) in zip(reversed(rows), reversed(forward)):
        p = {s - home: 2 ** (fm[s] + behind[0][s] - everything) for s in range(size)}
        p[None] = sum(2 ** (fl[s] + behind[1][s] - everything) for s in range(size))
        where.append(p)
        behind = step_back(*behind, row)
    return total, where[::-1]


def planted(rows, shift):
    """The same paper with a shift planted at its middle: from there on every number is off by `shift` places."""
    half, size = len(rows) // 2, len(rows[0])
    out = rows[:half]
    for row in rows[half:]:
        new = [row[s + shift] if 0 <= s + shift < size else None for s in range(size)]
        out.append(new if new[size // 2] is not None else [0.0] * size)      # behind the end of the list: says nothing
    return out


def flipped(rows, coin):
    """Control: at every number a coin decides whether the offsets -s and +s change places.

    Entries near by still look alike and every number keeps its evidence. Only a shift that many numbers share
    is destroyed. What `odds` still finds in such a paper is a false alarm.
    """
    return [row if coin.random() < 0.5 else row[::-1] for row in rows]
