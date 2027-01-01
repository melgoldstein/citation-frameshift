# Plan, written before the final set was opened

Written on 29 December 2026. The commit that adds this file also holds the finished method and its evidence table.
Nothing in `frameshift/align.py`, `frameshift/evidence.py`, `frameshift/table.json` or the limit in `frameshift/report.py`
may change after this commit. If it must change, a new final set is needed.

## What was seen while building

Building set: sample numbers 0 to 3386 of `sample.py`, 2,052 articles with licence CC BY, 1,337 of them cite with plain
numbers. The method was tuned on these papers. 11 of them (0.8%) have a real shift; I (the AI that wrote this code) read all 11.
They score 6.7 to 47.7. The best other paper scores 1.1, the best paper in the coin-flip control 0.5. The limit was set to 3.0.
The costs in `align.py` come from these papers: about one break in 120 papers, mean size about three places, and 6 of 11
come back to 0 before the end of the list.

An AI pilot used 7 of the 11 papers, one run each: Claude Opus 5.6 noticed the shift in 7 of 7 runs and mostly wrote the right
source. Claude Haiku 5.5 mentioned a problem in 7 of 7 answers but still wrote the printed, wrong source into the file in
about 29 of 34 shifted rows. So "AI does not notice" is not the claim of this project.

## Final set

Sample numbers 6000 to 14999 (5,336 articles with licence CC BY). Downloaded, not parsed, not read.

## Claim 1: published papers with shifted numbers exist in measurable numbers, and the program finds them

Every numbered paper of the final set is checked once. For every reported paper up to 8 sentences are drawn by a fixed seed from
its shifted stretch. Fresh AI readers see one sentence and two entries of the reference list in random order: the printed one and
the one that the program says is meant. They choose A, B or "cannot tell". They do not know what this is about. The same number
of healthy papers is mixed in, with a made-up shift, so that "the other entry" is wrong there. Two readers per question.

A paper is confirmed when at least 4 answers choose an entry and at least 75% of these choose the meant one.

* Pass: at least 10 confirmed papers, and at least 80% of the reported papers confirmed.
* Fail: anything less. Then the program is not good enough to count, and the README says so.

Every reported paper is also looked up in the publisher's PDF, if the bucket has one: are the same numbers printed there?

## Claim 2: the exact sum over all walks finds more than simpler methods

Opponents (`opponents.py`): author names, each citation alone, one loop over offsets, list only. Test: 600 papers of the final set
that the program does not report, drawn by a fixed seed. In each paper one entry is removed, or one entry of another paper is put
in, at a random place between 20% and 80% of the list. For every method the limit is the highest score that it gives to the
600 untouched papers, so nobody has a false alarm there.

* Pass: the program finds at least 10 percentage points more of the planted shifts than the best opponent.
* Fail: otherwise the README says on its first screen that the simple loop is as good.

## Claim 3: what lands in the file of an AI reader

Ten confirmed papers (the first ten by sample number that have at least 5 usable sentences in the shifted stretch). Task: find the
sources of 8 sentences and write them into a table. Claude Haiku 5.5 reads the printed text (30 runs) and the text with repaired
numbers (30 runs). Claude Opus 5.6 reads the printed text (30 runs). Three runs per paper and version.
Counted: rows from the shifted stretch that name the wrong source.

* Pass: Haiku writes at least 50% of these rows wrong with the printed numbers and at most 15% with the repaired numbers.
* Opus: no pass mark. I expect that it notices the shift by itself; its rate, tokens and time are reported next to the program's.
* Runs that leave their folder or stop with an error do not count and are repeated; their number is reported.

## Notes added later

* 29 December, 8:46, before anything of the final set was read: the program was made faster (`score` skips the backward sum when
  only the score is needed). On 59 papers of the building set the old and the new version give the same numbers (difference 0).
  The count had just started with the old version; its first 162 lines were deleted unread and the count was started again.
* 29 December, 8:52, while the count was running and before its result was read: a test showed that the costs in `align.py` add up to
  a prior of 3.6% for a paper with 100 numbers, not to the 0.8% that was counted in the building set. The sentence above ("the costs
  come from these papers") is therefore only true for the mean size of a break and for the way back to 0. The limit of 3.0 does not depend
  on this: it was set between the real shifts and the healthy papers. So the score orders papers, but it is not a calibrated probability.

## Result of the first final set, 29 December, 8:56

* 3,443 of the 5,336 articles cite with plain numbers. The program reports 29 of them (0.84%).
* Claim 1 FAILED as it was written: the readers confirmed only 16 of the 29 papers (55%, pass mark 80%), and 0 of 29 healthy ones.
  Files: `results/first-final-set/blind-single`. The script of that test is `experiment/blind.py` in commit aea335a.
* Claim 2 passed: the program finds 81% (entry lost) and 75% (entry added) of the planted shifts, the best opponent (one loop over
  offsets) 50% and 57%. File: `results/first-final-set/planted.json`.

Why did claim 1 fail? I read the 13 papers that were not confirmed. Most have a clear shift ("Peters et al. [40]", and Peters is entry 39),
but a single sentence with two neighbouring sources about the same subject is often a coin toss: in the healthy papers, too, the readers
chose the wrong one in 14% of their answers. The test was too weak, not the program. So the program stays as it is, and the reader test
changes: a reader now sees up to 8 sentences of one paper together with two complete sets of sources, the printed one and the
meant one, and chooses one set. Three readers (Claude Opus 5.6, Sonnet 5.6, Haiku 5.5) judge each paper, two of three decide.

This new test was tried on the same, now used, papers: 28 of 29 reported papers and 0 of 29 healthy ones confirmed
(`results/first-final-set/blind-sets`). That is no proof, because the test was made after I had seen these papers. So:

## Second final set

Sample numbers 15000 to 23999. Downloaded, not parsed, not read. The files of the program are the same as in the first count.

* Claim 1, second try. Pass: at least 10 confirmed papers, at least 80% of the reported papers confirmed, and at most one healthy
  paper "confirmed". A paper with fewer than 4 usable sentences in its shifted stretch counts as not confirmed.
* Fail: anything less. There is no third try with this program: then the README says that the count is not proven.

## Claim 3, changed before its first run

The ten papers come from the first final set (confirmed by the new reader test, first ten by sample number with at least 5 usable
sentences). Nobody had looked at how an AI reads them. Pass marks as above. The 60 runs of Haiku come first; the 30 runs of Opus follow only
if the shared usage limit allows it, because they have no pass mark.

## Result of claim 3, 29 December, 9:14

* Passed. Printed numbers: 138 of 180 rows from the shifted stretches name a wrong source (77%); 136 of them name the printed one. Repaired
  numbers: 1 of 180. Rows from the healthy parts of the same papers: 45 of 45 right in both versions.
* 26 of the 30 answers with printed numbers contain a warning (word search, `WARNING` in `experiment/reading.py`), 9 of 30 with repaired numbers.
* Three of the first 60 runs made an empty call to a connected service, although the task forbade it. Two calls were refused, one gave a menu;
  nothing was created. These three runs do not count and were repeated. The numbers of the table did not change by that.
* The script that finds out which entry a row names was corrected after the first look at the result: web pages without a title were not
  recognised, and two papers of the same authors were confused. Before: 129 rows with the printed source, 42 right, 7 "nothing", 2 another.
  After: 136, 42, 0, 2.
* The 30 runs of Opus were not done. The README only names the 7 pilot runs (`results/pilot.jsonl`).

## Result of the second final set, 29 December, 9:19

* 3,415 of 5,342 articles cite with plain numbers. The program reports 20 of them (0.59%): 2,567 "no shift found", 828 "cannot tell".
* Claim 1, second try: PASSED. The readers confirm 19 of 20 papers (95%) and 0 of 20 healthy ones. Files: `results/second-final-set/blind-sets`.
  Not confirmed: PMC12348214, the lowest score of all (3.8).
* 14 papers are in both final sets (the places are random, so an article can be hit twice). None of them is reported.
* PDF check, both sets together: of the 47 confirmed papers 44 have the same shift in the publisher's PDF, 1 only in the XML (PMC10064715),
  2 have no PDF in the bucket. The first version of `pdf_check.py` could not read the numbers of the lists; it was written again before
  any number of it was used.

## Added after the final sets were used

* 29 December, 9:35: one more comparison for claim 2, "only the best walk": the same evidence and the same costs, but the single best history of
  slips instead of the sum of all. It finds 79% (lost) and 71% (added) without a false alarm. So most of the gain over the simple loop comes
  from the learned evidence and the costs; the sum over all histories adds 2 to 4 points and gives the probabilities.

## What fresh attackers found, 29 December, 10:05

Five subagents who had not worked on this project tried to break it. The worst findings about the method:

* The program cut "Donaldson et al. [67] because they were young; the study of Scrimshaw et al. [68] ..." behind "al.", so the number lost its
  author and went to the next one. PMC10578022, one of the 19 confirmed papers of the second final set, is healthy: the readers were
  fooled because they saw the same broken sentences. So the second try of claim 1 is not a proof either.
* PMC10469982 ("12 places") and PMC9504786 ("3 places") fit their list badly, but not better with the shift that the program named.
* PMC6024853 is shifted by 13 places, the program can only see 12 and said 12.
* When two parts of an author's name were equally long, the score depended on the random order of Python's sets.
* A better simple loop (titles of different length made comparable, author names, gains cut off at 1) finds 61% and 67% of the planted
  slips, not 50% and 57%.

Changes of the method, all of them made on the building set and on the two used final sets:

* `paper.py`: no sentence ends behind "et al.", "e.g.", "Fig." and similar words. `evidence.py`: fixed order for name parts. After that
  `table.json` was learned again from the building set.
* `align.py`: calling a number "lost" now costs 2 bits for each further number (before: 0.6, less than a sentence costs that shares no
  word with its entry, so "lost" was a cheap way out).
* `report.py`: a slip is only reported when at least two sentences point clearly (3 bits or more) to the entries that are meant. A slip
  of 12 places is reported as "12 places or more" and is not repaired. The limit of 3.0 stays.
* `opponents.py`: the better loop takes the place of the old one.

With these changes 8 of the 49 papers reported before are not reported any more: four without a clear slip (PMC10578022, PMC10469982,
PMC9504786, PMC11597561), two that the readers had not confirmed (PMC13263465, PMC12348214), and two real ones, PMC8929027 and
PMC8574176 (now 2.9).

## Third final set

Written on 29 December at 10:30, before it was opened. Sample numbers 24000 to 32999, downloaded at 10:05, not parsed, not read. The commit that
adds this text holds the repaired method. Every number in the first part of the README will come from this set.

* Claim 1, with the repaired program. The readers do not see the program's sentences any more, but the text of the paper around the
  citation, cut only by its length (`blind.py`, `places`). Everything else as in the second try: three readers per paper, two
  of three decide. Pass: at least 10 confirmed papers, at least 80% of the reported papers confirmed, at most one healthy paper
  "confirmed". Fail: anything less, and then the README says on its first screen that the count is not proven.
* Claim 2, with 600 papers of this set that the program does not report. Pass as before: at least 10 percentage points more of the planted
  slips (both kinds together) than the best opponent, each method at its own limit without a false alarm. Also shown: the program at its
  built-in limit, and every method at a limit with 1% false alarms.
* Claim 3: PMC9504786 and PMC11597561 leave the reading test, because the repaired program does not report them. In their place come the
  first two papers of the third set, by sample number, that the readers confirm and that have at least 5 usable sentences. 3 runs of
  Haiku per version and paper, so 12 new runs. For the other eight papers the repaired program gives the same meaning for every row.
  Pass marks as before.

## Results of the third final set, 29 December, 10:46 to 10:55

5,358 articles, 3,433 of them numbered, 24 reported (0.70%), 2,651 "no shift found", 758 "cannot tell".

- Claim 1 passed: three blind readers confirm 23 of the 24 reported papers and none of the 24 healthy ones. A Haiku 5.5 reader was stopped by a
  safeguard of its maker on one batch (a text about biology). It was not asked again, so 10 papers have two readers. They agree on all of them.
- **Claim 2 failed.** Planted slips, no false alarm: program 84% (lost) and 78% (added), simple loop 75% and 77%. The lead is 5 points, the mark
  was 10. On the real papers it is worse: at the same limit the loop reports 25 papers, and readers confirm 24 of them. 19 are the same.
- Claim 3 passed: printed numbers 135 of 180 rows with a wrong source, repaired numbers 7 of 180.

Then a second round of attackers read the frozen program. They found a healthy text that it reports as slipped: a list of plants, "Zingiber
officinale L. [11], an extract of Curcuma longa L. [12]". The sentence splitter took the stop of "L." for the end of a sentence.
They also found that the self-test behind "no shift found" did not ask for the two clear sentences. Both must be repaired, so the method
changes again and needs new papers.

## Fourth final set

Written on 29 December at 11:35, before it was opened. Sample numbers 33000 to 41999, downloaded at 11:02, not parsed, not read. The commit that
contains this section freezes the method.

What changed, all of it tried only on papers that were used before (11,628 numbered papers of the building set and the first three final sets):

- The splitter: a citation behind a stop belongs to the words before it. Only a citation that goes on in lower case ("[12] showed that") opens a
  new sentence. In 900 papers of the building set, where one side fits better, it is the words before in 80 of 81 other cases and the words behind in 23 of 25 of these.
- The self-test asks for the same as the test: score and two clear sentences.
- Numbers that are cited with the same words are one witness, not several.
- The costs. Opening a slip cost 15 bits and closing it 7. They came from the 11 slips of the building set. Reading the papers just below the limit
  by eye showed that most of them are real: short slips, and lists that slip two or three times. A likelihood fit on all used papers wants
  about 13 and 3 to 4. Now: 13 and 5, and 0.5 for each further place. The limit stays at 3.0. On the used papers the program now reports about 100
  instead of 73. The AI that builds this project read about 30 of the new ones sentence by sentence: nearly all are real.

Pass marks:

1. **Claim 1.** Blind readers confirm at least 80% of the papers that the program reports, and at most 5% of 30 healthy papers.
2. **Claim 2, new.** The program reports N papers. The simple loop hands in its N best ones, whatever its limit would be. The readers judge all
   papers of both lists and do not know which list a paper is from. Pass: the program has at least 1.25 times as many confirmed papers as the loop.
   Fail: the README says on its first screen that the simple loop is as good.
3. **Claim 3** stays as it is, if the repaired program gives the rows of the reading test the same meaning. If not, the rows that changed are named.

Three readers again: Opus 5.6, Sonnet 5.6, Haiku 5.5, one run each per batch of ten papers. Two of three decide. If a safeguard stops a
reader, its papers have two readers, and both must agree. Planted slips and borders are measured again and reported, without a pass mark.

Changed on 31 December 2026, after the count and before any reader had answered: there is a limit on helpers now, so only two readers are asked,
Sonnet 5.6 and Haiku 5.5. The rule above for two readers holds for all papers: a paper is confirmed only when both choose the meant set. That is
stricter than two of three. The batches, the questions and the pass marks are the ones of the frozen script.

## Results of the fourth final set, 31 December

5,309 articles, 3,483 of them numbered, 38 reported (1.09%), 2,756 "no shift found", 689 "cannot tell".

1. **Claim 1 FAILED.** Both readers confirm 29 of the 38 reported papers (76%, the mark was 80%) and none of the 30 healthy ones. One paper had too few usable places
   and counts as not confirmed. Two more papers have one vote for the meant set, so with a third reader it could have been 31 (82%). No third reader
   was asked, because the result was known by then.
2. **Claim 2 FAILED.** Of the 38 best papers of the simple loop 26 are confirmed. 29 is 1.12 times as many, the mark was 1.25. 22 confirmed papers are in both lists, 33 in
   at least one. Planted slips, no false alarm: program 69% (lost) and 67% (added), loop 71% and 73%. With 6 false alarms in 600: 84% and 82%, loop 77% and 81%.
3. **Claim 3** stays. The frozen program gives all rows of the ten papers the same meaning but one: [12] of PMC7912610. The old version said entry 18, the new one says entry 2, the
   PRISMA statement. All three repaired runs had written that one, so 3 of the 7 "wrong" rows after the repair were right.

The method stays as it is frozen. There is no fifth set.

Changed after these results, on 31 December, because of a third attack: Markdown lists and tables whose items open with a citation were joined, so healthy texts were reported
(`plain.py`, which no sample goes through). `align.py`, `evidence.py`, `table.json`, `report.py` and `paper.py` are the frozen files, and in `jats.py` only one message is new.
A last check found more signs of items (quotes, letters, HTML, `[?]`), they are read now too. The same fault in JATS XML (a list inside a paragraph, items without a full stop) is left as it is and named in the README: a repair would ask for a fifth set.
