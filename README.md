# Citation frameshift

In some published papers the reference numbers slip. One entry of the list gets lost or is added, and from there on the numbers are off,
often until a second slip puts them right again: the text says "a scale developed by Edmondson [15]", but entry 15 is Cook and Wall.
Whoever follows the numbers, a person or an AI, ends up at a source that says something else.

**This program finds such papers and tells which numbers are off and by how much. In Markdown and plain text it also repairs them.** It needs no language model.

* In a random sample of 3,483 open-access papers with numbered sources, **29 have slipped numbers (0.8%)**, confirmed by two AI readers who did not know what was printed.
* A small AI model looked up sources that are cited in the slipped parts of ten papers. It wrote **135 of 180** of them down wrong. After the repair: **7 of 180**.
* **Two pass marks of the last test were missed.** The program reported 38 papers, and the readers confirmed 29 of them: 76%, the pass mark was 80%. And a simple loop
  of about 20 lines is as good: of its 38 best papers 26 are confirmed. The pass mark was 1.25 times as many as the loop.

![Four sentences of a real paper, joined first to the sources under the printed numbers, then to the sources that are meant](docs/example.svg)

Download this repository, go into its folder and type:

```
python -m frameshift
```

You need Python 3.10 or newer, nothing else, and no account. A page (`out/frameshift.html`) opens with the 29 slipped papers that were found and confirmed.

**Biggest limit:** one report in four was not confirmed, so a report is a hint to look, not a proof. For 20% of the papers the answer is "cannot tell".
And a strong AI model that reads the whole paper sees the problem by itself: Claude Opus 5.6 did in 7 of 7 [pilot runs](results/pilot.jsonl). This program is for the case where nobody reads: thousands of papers, 0.04 seconds each.

## Check a paper

```
python -m frameshift check PMC8037335
python -m frameshift check paper.xml --page out.html
python -m frameshift check report.md --repair fixed.md
```

The first line fetches an open paper from PubMed Central. The second reads JATS XML and also draws the picture. The third reads Markdown or plain
text with numbers like [12] and a numbered list of sources at the end, and writes a repaired copy. It changes only [12], [3, 7] and [5-7]; [12, p. 5] stays as printed and is named. A number whose entry is lost becomes [?]. The first one prints:

```
Assessment of Workplace Social Encounters: Social Profiles, Burnout, and Engagement
28 entries, 28 of the numbers are cited.

[11] to [18]: 1 place too low. [11] means entry 12.
Less than 90% sure about [9], [10], [17] to [20].
```

This is the paper of the picture, from an earlier sample. Read by hand, the slip begins at [13]. The program sees that numbers have slipped
and by how much, but the place where a slip begins or ends is often off by a few numbers. So look at the borders before you use a repaired text.

## The 29 papers

Each small ladder is one paper: numbers in the text above, entries of the list below. A red, tilted rung is a number that, says the program, leads to the wrong source.
In the longest slipped part the numbers are off by one place in 18 of them, in the others by up to 8.

![29 small ladders](docs/wall.svg)

Slipped numbers say nothing about the quality of the research. They can come from the authors, from their software, from typesetting
or from the conversion for the web: in 2 of the 29 papers the publisher's PDF is right and only the version in PubMed Central has slipped. The page says which.
The authors were not contacted.

## How it works

1. **Two strands.** One strand is the sentences that cite [1], [2], [3] and so on. The other strand is the reference list. In a healthy
   paper sentence n fits entry n. After a lost entry it fits entry n - 1, like the reading frame in DNA after a lost letter.
2. **Evidence without labels.** In nearly every paper the numbers are right. So the 1,337 papers of the building set show how well a sentence fits its own
   entry (rare words in common, the first author's name) and how well it fits an entry a few lines away. The difference is counted in bits:
   139 numbers in [`table.json`](frameshift/table.json).
3. **All explanations at once.** One sentence proves little. [`align.py`](frameshift/align.py) walks through the paper and adds up every
   possible history of slips, up to 12 places in each direction, exactly and in 128 lines. The result: a score for the whole paper,
   and for each number the entry that it most probably means, with its probability.
4. **Doubt is said.** A slip is only reported when at least two different sentences point clearly to the entries that are meant. And before it says "no shift
   found", the program plants a shift into the same paper and looks whether it would have found it. If not, it says "cannot tell".

## What was measured

The tests and their pass marks were written down before each sample was opened: [`experiment/PLAN.md`](experiment/PLAN.md). Later changes and
additions stand there too, with their time. All numbers come from the last of four samples, unless the line says something else.

| Question | Result |
| --- | --- |
| How many papers slip? | 3,483 numbered papers, 38 reported, 29 confirmed: 0.83% (95% range 0.58 to 1.19%). |
| Do blind readers agree? | With 29 of 38 reported papers, and with 0 of 30 healthy papers. **The pass mark was 80%: failed.** |
| Does a simpler method do it? | Yes. Of the 38 best papers of a [simple loop](experiment/opponents.py) 26 are confirmed. **The pass mark was 1.25 times as many as the loop: failed.** |
| And with planted slips? | 600 papers, entry lost and entry added, each method set so that the 600 untouched papers give no false alarm: the program finds 69% and 67%, the loop 71% and 73%. With 6 false alarms: 84% and 82%, the loop 77% and 81%. As it is shipped, the program finds 73% and 71%. The 600 papers were drawn from those that it does not report, so its false alarms are not counted here. A variant of the program that follows only the most probable history, not the sum of all: 71% and 68%, with 6 false alarms 78% and 75%. |
| How exact is it? | In half of the planted slips that it finds, the begin that it names is off by at most 1, in nine of ten by at most 5 numbers. 99.4% of the numbers that it is sure about are right, and 70% of the others. |
| Is it only the web version? | Of the 29 confirmed papers, 25 have the same slip in the publisher's PDF, 2 only in the XML, for 2 the PDF is missing or not clear. |
| What does an AI reader do? | It wrote 135 of 180 sources down wrong with the printed numbers, and 7 of 180 with the repaired ones. |

**The blind readers.** Two AI models (Claude Sonnet 5.6 and Haiku 5.5) saw up to 8 places of the text and two sets of sources, printed and meant, in random order. Both must choose the same. They chose the meant set for 29 of 38 reported papers and for 0 of 30 healthy papers with a made-up slip. The pass mark was 80%. The plan had three readers, two of three decide. A limit on AI runs came before the reading, so it was two, and both must agree. Under the old rule it could have been at most 31 of 38, which is 82%.

**The simple loop.** For each offset, the loop looks for the stretch where shared rare words and author names fit best. Its 38 best papers were judged by the same readers, who did not know which method had named a paper. Confirmed: **26 of its 38, 29 of 38 for the program**. Two papers of the loop and one of the program had too few usable places to be shown and count as not confirmed. For the 24 papers that both name, the readers saw the sources that the program means, so this compares which papers are found, not who repairs them better. 22 confirmed papers are in both lists, 33 in at least one. The mark was 1.25 times as many, so this test is failed too: the simple loop is as good.

**The AI reader.** Claude Haiku 5.5, 10 slipped papers, 30 runs with printed and 30 with repaired numbers: "find the sources of these sentences and write a table". Wrong rows from the slipped parts: **135 of 180** (range 52 to 94% if other papers had been drawn) and **7 of 180**. The 51 rows from the healthy parts of the same papers were all right in both versions. A word search finds a warning in 26 of the 30 answers with printed numbers and in 7 of the 30 with repaired numbers. The tables were wrong anyway. "Right" is the source that the program names. These papers come from earlier samples and were repaired with an earlier version. For one sentence, [12] of PMC7912610, the program now names another source, the one that all three repaired runs had written. So 3 of the 7 wrong rows were right.

**Three samples were used up before**, because the method had to change after each of them. After the fourth the method was not changed, and there will be no fifth.
Only the reading of lists and tables in Markdown was repaired since. What happened with the first three:

1. The blind readers saw one sentence at a time and confirmed only 16 of 29 papers. The pass mark was 80%. The test was changed.
2. The readers confirmed 19 of 20 papers. Then other AI models, asked to attack the project, found that one of the 19 is healthy: the program had cut its
   sentences at "et al." and the readers saw the same broken sentences. Now the readers see the text as it is printed.
3. The readers confirmed 23 of 24 papers. But the simple loop was as good: 24 of 25. And the attackers found one more way to fool the program, a list of
   plants with names like "Curcuma longa L." So the sentences are cut differently now, and the cost of a slip was fitted again on all papers used so far.
   The new costs report more papers, but a smaller share of them is confirmed: 29 of 38.

The files of the first three tests are still in [`results/`](results).

## What it cannot do

* It reads only papers that cite with plain numbers, at least 30 times in JATS XML, and whose list is numbered 1, 2, 3 (66% of the sampled articles).
* It sees slips that go on for a while. With fewer than 5 cited numbers behind the slip it found 0 of 10 planted slips, with 5 to 9 numbers 14 of 76.
  So the real share of slipped papers is higher than 0.8%.
* It counts up to 12 places. A slip of 12 or more is reported, but not repaired.
* "No shift found" does not mean that each citation is right. It means that no stretch of them has slipped.
* 39 of the 3,483 papers had been seen before, 30 in an earlier sample and 9 in the building set, because the places are drawn at random. None of them is among the 38 reported ones.
* The sample holds open papers with the licence CC BY from PubMed Central, mostly about medicine and biology. The words that it ignores are English.
* A sentence that opens with its citation can be given to the wrong neighbour, and then a healthy paper is reported. This has fooled the program three times. In Markdown
  it now reads tables right, and lists with one item in each line or with a usual sign (`-`, `*`, `1.`, `a)`). Other signs (`A.`, `1.1`) can still fool it, and so can running text in which
  many sentences open with their number, "[7] Smith measured ...". In JATS XML it also happens when a list
  stands inside a paragraph and each item opens with its citation and has no full stop.
* The readers were AI models, not people, and two of them can make the same mistake. All runs were made inside Claude Code, where temperature and other settings cannot be fixed.
* Three of the first 60 reading runs called a connected service although the task forbade it (empty calls, nothing came of them). They were not counted and were repeated.

## Close to this

A search on 29 December 2026 found no earlier count of slipped numbers and no tool for them. The nearest work:

* [RefChecker](https://github.com/markrussinovich/refchecker) checks whether the entries of a list exist and are written correctly. In a slipped paper they can all be real. It can also
  check whether the numbers first appear in the order 1, 2, 3. That is another mistake: it reports something for 22 of 29 slipped papers and for 438 of 600 healthy ones. For 4 and 81 it gave no answer.
* [Cite Lens](https://blog.mdpi.com/2025/12/01/cite-lens/) and [a study with language models](https://arxiv.org/abs/2411.06101) judge one statement with one source.
  Here all numbers of a paper are judged together, because one pair alone says too little.
* [CiteFix](https://arxiv.org/abs/2504.15629) repairs the citations in answers that an AI has just written.
* Correction notices for single papers exist, for example [this one](https://pmc.ncbi.nlm.nih.gov/articles/PMC4913643/).

## Repeat the numbers

```
python -m unittest                    all tests; test_results.py counts the numbers above again from the files in results/
python tests/safeguards.py            takes one safeguard out at a time: each time a test must fail (about one minute)
```

From the beginning, with a download of about 650 MB:

```
python experiment/sample.py data 33000 41999                 the papers of the last sample
python experiment/count.py data results/again.jsonl          check them all, about 5 minutes on one core
python experiment/blind.py make data results/again.jsonl results/again 10        the questions for the readers
```

[`experiment/`](experiment) also holds the planted slips, the PDF check and the reading test. [`results/`](results) holds every count, every answer of
the readers and the recordings of the reading runs. In them folder names are replaced by `<folder>`, and long tool results are cut.

Tested on Windows 11 with Python 3.12. GitHub runs the tests on Windows and Linux with Python 3.10 and 3.13, and all pass.

## Who made this

An AI wrote the code, the tests, the experiments and this text: Claude Opus 5.6 in Claude Code, on 29 and 31 December 2026. Mel Goldstein gave the task.

Code: [MIT](LICENSE). Titles and sentences of the papers belong to their authors, licence
[CC BY](https://creativecommons.org/licenses/by/4.0/): [`CREDITS.md`](CREDITS.md) lists all of them.
