"""Four simpler ways to notice shifted numbers, and one half of our own way. Each gives a paper one score; a high score means "looks shifted"."""
from frameshift.align import HOME, LOST, MORE, NO, OPEN
from frameshift.evidence import BAND


def names(fit):
    """Author names: numbers where the sentence names the first author of another entry near by, but not of its own."""
    count = 0
    for n in fit.numbers:
        if fit.first[n - 1] and fit.first[n - 1] not in fit.named[n]:
            around = range(max(1, n - BAND), min(fit.size, n + BAND) + 1)
            count += any(fit.first[m - 1] and fit.first[m - 1] in fit.named[n] for m in around)
    return count


def single(fit):
    """Each citation alone: share of numbers whose own entry has no word of the sentence, while a near one has two or more."""
    bad = 0
    for n in fit.numbers:
        text = fit.near[n] | fit.rest[n]
        if not text & fit.titles[n - 1]:
            around = range(max(1, n - BAND), min(fit.size, n + BAND) + 1)
            bad += any(len(text & fit.titles[m - 1]) >= 2 for m in around)
    return bad / max(1, len(fit.numbers))


def loop(fit):
    return stretch(fit)[0]


def stretch(fit):
    """One loop over the offsets, the best simple method that we know: how well does each sentence fit entry n + s instead of n?

    Fit: weight of the shared words, divided by the root of the title's weight, plus a bonus for the first author's name.
    Each number can win or lose at most 1. For each offset the best stretch counts; the score is how far the best offset
    stands above the next two. No learning, no probabilities, only one slip per paper. Returns (score, first number, last number, offset).
    """
    def fits(n, m):
        words = sum(fit.weight[w] for w in (fit.near[n] | fit.rest[n]) & fit.titles[m - 1])
        return words / fit.full[m - 1] ** 0.5 / 3 + 1.2 * (bool(fit.first[m - 1]) and fit.first[m - 1] in fit.named[n])
    own, tops = {n: fits(n, n) for n in fit.numbers}, []
    for s in range(-BAND, BAND + 1):
        run, start, top = 0.0, 1, (0.0, 0, 0, s)
        for n in fit.numbers:
            if s and 1 <= n + s <= fit.size:
                start = n if run == 0.0 else start
                run = max(0.0, run + max(-1.0, min(1.0, fits(n, n + s) - own[n])) * fit.trust[n])
                top = max(top, (run, start, n, s), key=lambda t: t[0])
        tops.append(top)
    best, second, third = sorted(tops, key=lambda t: -t[0])[:3]
    return best[0] - (second[0] + third[0]) / 2, *best[1:]


def structure(fit):
    """Only the numbers and the list, no sentence: entries that no number cites, and entries that stand there twice."""
    uncited = fit.size - len(fit.numbers)
    seen, doubled = {}, 0
    for i, title in enumerate(fit.titles):
        key = frozenset(title)
        doubled += len(key) >= 4 and key in seen
        seen[key] = i
    return doubled + (0.5 if uncited else 0) + min(uncited, 10) / 100


ALL = {"author names": names, "each citation alone": single, "one loop over offsets": loop, "list only": structure}


def best_walk(rows):
    """Not a simpler method but half of our own: the same bits and costs, but only the single best walk instead of the sum of all.

    How many bits better is it than the walk that stays at 0? Added after the first final set was used, see PLAN.md.
    """
    size, home = len(rows[0]), len(rows[0]) // 2
    match, lost = [0.0 if s == home else NO for s in range(size)], [NO] * size
    for row in rows:
        value = [max(a, b) for a, b in zip(match, lost)]
        lost = [max(match[s + 1] - OPEN, lost[s + 1] - LOST) if s + 1 < size else NO for s in range(size)]
        match = [NO if row[s] is None else row[s] + max(
            v - (0 if t == s else HOME if s == home else OPEN + MORE * (abs(s - t) - 1)) for t, v in enumerate(value)) for s in range(size)]
    return max(*match, *lost) - sum(row[home] for row in rows)
