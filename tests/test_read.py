"""Reading papers: only printed numbers count, and papers without plain numbers are refused."""
import contextlib
import re
import time
import unittest

from frameshift import jats, plain
from frameshift.paper import CLOSE, OPEN, NotNumbered, Paper, numbers_in, split_sentences
from frameshift.report import check
from tests.helpers import double, lose, made_up


def xml(marks, labels=None, size=40):
    refs = "".join(f'<ref id="B{i}"><label>{labels[i - 1] if labels else i}</label><element-citation publication-type="journal">'
                   f'<person-group><name><surname>Name{i}</surname></name></person-group><article-title>Title {i}</article-title>'
                   f'<source>Journal</source><year>2001</year></element-citation></ref>' for i in range(1, size + 1))
    return (f'<article><front><article-title>A &lt;test&gt;</article-title></front><body><p>{marks}</p></body>'
            f'<back><ref-list>{refs}</ref-list></back></article>').encode()


def mark(n, link=None):
    return f'<xref ref-type="bibr" rid="B{link or n}">{n}</xref>'


class Jats(unittest.TestCase):
    many = " ".join(f"Sentence about something new {mark(i)}." for i in range(1, 41))

    def test_printed_number_counts_and_not_the_link(self):
        paper = jats.read(xml(self.many.replace('rid="B7"', 'rid="B9"')))
        self.assertIn(7, paper.cites)
        self.assertEqual(len(paper.cites[9]), 1)
        self.assertEqual(paper.title, "A <test>")

    def test_range_of_two_links_is_filled(self):
        paper = jats.read(xml(self.many + f" Another long sentence here {mark(3)}\u2013{mark(6)}."))
        self.assertEqual([len(paper.cites[n]) for n in (2, 3, 4, 5, 6, 7)], [1, 2, 2, 2, 2, 1])
        self.assertEqual(paper.cites[4][1][2], 4)

    def test_author_and_year_style_is_refused(self):
        with self.assertRaises(NotNumbered):
            jats.read(xml(" ".join(f"Someone wrote this {mark(1900 + i, i)}." for i in range(1, 41))))

    def test_list_that_is_not_1_2_3_is_refused(self):
        with self.assertRaises(NotNumbered):
            jats.read(xml(self.many, labels=[f"{i}a" for i in range(1, 41)]))

    def test_one_other_mark_in_ten_is_the_limit(self):
        for others, fine in ((3, True), (8, False)):
            text = self.many + " ".join(f" Someone wrote this {mark(1900 + i, i)}." for i in range(1, others + 1))
            with contextlib.nullcontext() if fine else self.assertRaises(NotNumbered):
                jats.read(xml(text))

    def test_few_citations_are_refused(self):
        with self.assertRaises(NotNumbered):
            jats.read(xml(" ".join(f"Sentence about something new {mark(i)}." for i in range(1, 30))))

    def test_tables_and_figures_are_not_read(self):
        paper = jats.read(xml(self.many + f"<table-wrap><p>Words in a table {mark(5)}.</p></table-wrap><fig><caption><p>Seen here {mark(6)}.</p></caption></fig>"))
        self.assertEqual([len(paper.cites[n]) for n in (5, 6, 7)], [1, 1, 1])

    def test_paragraph_inside_a_paragraph_is_read_once(self):
        paper = jats.read(xml(self.many + f"<list><list-item><p>Point about this {mark(5)}.</p></list-item></list>"))
        self.assertEqual(len(paper.cites[5]), 2)

    def test_citations_outside_the_running_text_do_not_count(self):
        for name in ("disp-formula", "supplementary-material", "table-wrap", "table", "fig", "ref-list"):
            paper = jats.read(xml(self.many + f"<p>More words here <{name}><p>Other words {mark(5)}.</p></{name}>.</p><{name}><p>Other words {mark(5)}.</p></{name}>"))
            self.assertEqual(len(paper.cites[5]), 1, name)

    def test_paper_without_full_text_is_refused(self):
        with self.assertRaises(NotNumbered):
            jats.read(xml(self.many).replace(b"<body>", b"<other>").replace(b"</body>", b"</other>"))

    def test_note_in_the_list_is_no_entry(self):
        with_note = xml(self.many).replace(b"</ref-list>", b'<ref id="N"><note><p>Papers of interest</p></note></ref></ref-list>')
        self.assertEqual(len(jats.read(with_note).entries), 40)

    def test_journal_without_article_title_has_no_title(self):
        paper = jats.read(xml(self.many).replace(b"<article-title>Title 5</article-title>", b""))
        self.assertEqual(paper.entries[4].title, "")


class Numbers(unittest.TestCase):
    def test_lists_and_ranges(self):
        self.assertEqual(numbers_in("[9\u201311, 14]", 20), [9, 10, 11, 14])
        for bad in ("2019", "0", "11-9", "3a", "", "[]", "1-90"):
            self.assertEqual(numbers_in(bad, 100 if bad == "1-90" else 20), [], bad)

    def test_new_words_start_a_new_group(self):
        paper = Paper([None] * 9)
        paper.add_sentence(f"First point here {OPEN}1{CLOSE}, second point there {OPEN}2{CLOSE},{OPEN}3{CLOSE}.")
        self.assertEqual(paper.cites[1][0][0], "First point here")
        self.assertEqual(paper.cites[3][0][0], ", second point there")
        self.assertEqual([paper.cites[n][0][2] for n in (1, 2, 3)], [1, 2, 2])

    def test_et_al_does_not_end_a_sentence(self):
        cite = lambda n: OPEN + str(n) + CLOSE  # noqa: E731
        text = f"We left out Donaldson et al. [{cite(7)}] because they were young; the study of Scrimshaw et al. [{cite(8)}] due to age. New one."
        self.assertEqual(split_sentences(text), [text[:-9], "New one."])
        paper = Paper([None] * 9)
        for sentence in split_sentences(text):
            paper.add_sentence(sentence)
        self.assertIn("Donaldson", paper.cites[7][0][0])
        self.assertIn("Scrimshaw", paper.cites[8][0][0])

    def test_citation_behind_the_stop_stays_with_its_sentence(self):
        self.assertEqual(split_sentences(f"It is so.{OPEN}4{CLOSE} Then more."), [f"It is so.{OPEN}4{CLOSE}", "Then more."])

    def test_citation_goes_with_the_right_sentence(self):
        def cut(text):
            marked = re.sub(r"\[(\d+)\]", f"[{OPEN}\\1{CLOSE}]", text)
            return [s.replace(OPEN, "").replace(CLOSE, "") for s in split_sentences(marked)]
        self.assertEqual(cut("An extract of Curcuma longa Lam. [12], an extract of Lunaria L. [13] and more."),
                         ["An extract of Curcuma longa Lam. [12], an extract of Lunaria L. [13] and more."])
        self.assertEqual(cut("It was found. [12] We saw it. [13]"), ["It was found. [12]", "We saw it. [13]"])
        self.assertEqual(cut("It was found. [12] showed more. Then us."), ["It was found.", "[12] showed more.", "Then us."])

    def test_thirty_citations_in_a_row_are_cut_quickly(self):
        start = time.process_time()
        split_sentences("Seen. " + "  ".join(f"{OPEN}{n}{CLOSE}" for n in range(1, 31)) + "  %")
        self.assertLess(time.process_time() - start, 1)

    def test_numbers_behind_the_list_are_kept_apart(self):
        paper = Paper([None] * 9)
        paper.add_sentence(f"Many words here {OPEN}4{CLOSE} and other words {OPEN}8, 12{CLOSE} in {OPEN}2019{CLOSE}.")
        self.assertEqual((sorted(paper.cites), paper.beyond), ([4], {12, 2019}))

    def test_wide_range_of_two_citations_is_no_range(self):
        paper = Paper([None] * 99)
        paper.add_sentence(f"Many words here {OPEN}1{CLOSE}-{OPEN}90{CLOSE}.")
        self.assertEqual(sorted(paper.cites), [1, 90])


def as_markdown(paper):
    body = "\n\n".join(c[0][0].replace(" [", "") + f" [{n}]." for n, c in sorted(paper.cites.items()))
    return f"# {paper.title}\n\n{body}\n\n## References\n\n" + "\n".join(f"{i}. {e.text}" for i, e in enumerate(paper.entries, 1)) + "\n"


class Markdown(unittest.TestCase):
    def test_shift_is_found_and_repaired(self):
        text = as_markdown(lose(made_up(), 20))
        paper = plain.read(text)
        result = check(paper)
        self.assertEqual([(s.first, s.last, s.offset) for s in result.stretches], [(20, 20, None), (21, 39, -1)])
        fixed, changed, left = plain.repair(text, result)
        self.assertEqual((changed, left), (21, []))
        self.assertIn("[?]", fixed)
        again = check(plain.read(fixed))
        self.assertEqual(again.verdict, "no shift found")
        self.assertEqual(text.split("## References")[1], fixed.split("## References")[1])

    def repaired(self, words, behind=""):
        """These words in a paper that has lost its entry 20."""
        result = check(plain.read(as_markdown(lose(made_up(), 20))))
        fixed, _, self.left = plain.repair(words + "\n\n# References\n\n1. Aaa bbb\n2. Ccc ddd\n" + behind, result)
        return fixed.split("\n")[0] if not behind else fixed.split("2. Ccc ddd\n")[1]

    def test_repair_keeps_steady_ranges_and_splits_broken_ones(self):
        self.assertEqual(self.repaired("Words [3-5], [19, 21], [22\u201324] and [19-21]."), "Words [3-5], [19, 20], [21-23] and [19, ?, 20].")

    def test_range_across_an_added_entry_is_written_out(self):
        result = check(plain.read(as_markdown(double(made_up(), 20))))
        text = "Words [19-22].\n\n# References\n\n1. Aaa bbb\n2. Ccc ddd\n"
        self.assertEqual([result.entry(n) for n in (19, 22)], [19, 23])
        self.assertRegex(plain.repair(text, result)[0], r"^Words \[19, 2[01], 22, 23\]")

    def test_line_that_begins_with_a_citation_belongs_to_its_sentence(self):
        paper = plain.read("Sleep loss harms the memory of mice\n[2]. Coffee is good.\n\n# References\n\n1. Aaa bbb\n2. Ccc ddd\n")
        self.assertIn("memory", paper.cites[2][0][0])

    def test_repair_leaves_alone_what_is_no_citation(self):
        text = "In [2019] x was in [0, 1] or [1-300], see [30](link), 25 m<sup>30</sup> and 10^25^ cells, steps [35-33]."
        self.assertEqual(self.repaired(text + " So [30]."), text + " So [29].")
        self.assertEqual(self.left, ["[2019]", "[0, 1]", "[1-300]", "[35-33]"])

    def test_places_that_cannot_be_repaired_are_named(self):
        text = "So [30, p. 5], [30 pp. 5-6], [see 30], [ 30 ], but [3 weeks], [95% CI 1.1 to 1.9], [30 links](x) and `[30, x]`."
        self.assertEqual((self.repaired(text), self.left), (text, ["[30, p. 5]", "[30 pp. 5-6]", "[see 30]", "[ 30 ]"]))

    def test_repair_leaves_code_and_links_alone(self):
        for text in ("`row[25]`", "```\nx = data[25] + y[20]\n```", "~~~\ny[20]\n~~~", "[the docs][25]", "[25]: https://example.org/doc"):
            fixed, changed, _ = plain.repair(f"{text}\n\nSo [30] and [3][31].\n\n# Sources\n\n1. Aaa\n2. Bbb\n", check(plain.read(as_markdown(lose(made_up(), 20)))))
            self.assertEqual((fixed.split("\n\nSo")[0], changed), (text, 2), text)
            self.assertIn("So [29] and [3][30].", fixed)

    def test_wide_range_is_no_citation(self):
        text = as_markdown(lose(made_up(60), 20)).replace("## References", "Scale [1-55] and [25-28].\n\n## References")
        self.assertIn("Scale [1-55] and [24-27].", plain.repair(text, check(plain.read(text)))[0])

    def test_number_behind_the_end_of_the_list_is_repaired(self):
        self.assertEqual(self.repaired("Last [40], [38-40], too far [41]."), "Last [39], [37-39], too far [41].")

    def test_text_behind_the_list_is_repaired_too(self):
        self.assertEqual(self.repaired("Words [30].", "\n## Appendix\n\nMore [30].\n"), "\n## Appendix\n\nMore [29].\n")

    def test_healthy_text_is_not_touched(self):
        text = as_markdown(made_up()).replace("## References", "Range [1-300], year [2019], [5-3].\n\n## References")
        self.assertEqual(plain.repair(text, check(plain.read(text))), (text, 0, []))

    def test_what_ends_the_list(self):
        for behind in ("## Appendix", "**Appendix**", "Appendix\n--------", "<h2>Appendix</h2>", "---", "New words."):
            text = f"One [1].\n\n**References**\n\n1. Aaa\n\n2. Bbb\n   goes on\n\n{behind}\n\nMore words here [2].\n"
            paper = plain.read(text)
            self.assertEqual(([e.title for e in paper.entries], sorted(paper.cites)), (["Aaa", "Bbb goes on"], [1, 2]), behind)
        paper = plain.read("One [1].\n\n# Sources\n\n1. Aaa\n\nBooks:\n\n2. Bbb\n")                  # the count goes on
        self.assertEqual(len(paper.entries), 2)

    def test_paragraphs_are_not_joined(self):
        paper = plain.read("One thing [1]\n\nother words [2]\n\n# Sources\n\n1. Aaa\n2. Bbb\n")
        self.assertEqual(paper.cites[2][0][1], "other words")

    def test_item_that_opens_with_its_citation_keeps_it(self):
        """Healthy lists and tables are no slip, whatever the sign before the item is. With a slip in them it is found."""
        healthy = made_up()
        for sign, end in (("- ", ""), ("  - ", ""), ("    * ", ""), ("+ ", ""), ("\u2022 ", ""), ("1) ", ""), ("1. ", "."), ("1. ", ""), ("   12. ", ""), ("| ", " |"), ("", ""), ("", " | yes"),
                          ("> - ", ""), ("> ", ""), ("a) ", ""), ("(b) ", ""), ("c. ", ""), ("iv) ", ""), ("\u2013 ", ""), ("\u25aa ", ""), ("<li>", "</li>"), ("<tr><td>", "</td></tr>"), ("", "<br>"), ("yes\t", "")):
            for paper, wanted in ((healthy, "no shift found"), (lose(healthy, 20), "shifted")):
                items = [f"{sign}[{n}]{' |' if '|' in end else ''} shows that {' '.join(healthy.entries[n - 1].title.split()[:3])}{end}" for n in range(1, 41)]
                text = "Findings:\n" + "\n".join(items) + "\n\n## References\n\n" + "\n".join(f"{i}. {e.text}" for i, e in enumerate(paper.entries, 1))
                with self.subTest(sign=sign, end=end, wanted=wanted):
                    self.assertEqual(check(plain.read(text)).verdict, wanted)

    def test_lines_with_a_lost_entry_or_a_line_between_them_stay_items(self):
        healthy = made_up()
        items = [f"[{n}] shows that {' '.join(healthy.entries[n - 1].title.split()[:3])}" for n in range(1, 41)]
        entries = [e.text for e in healthy.entries]
        text = lambda entries: "\n".join(items[:20] + ["Second group:"] + items[20:]) + "\n\n## References\n\n" + "\n".join(f"{i}. {e}" for i, e in enumerate(entries, 1))  # noqa: E731
        self.assertEqual(check(plain.read(text(entries))).verdict, "no shift found")
        slipped = text(entries[:19] + entries[20:])
        once, changed, _ = plain.repair(slipped, check(plain.read(slipped)))
        self.assertEqual((changed, "[?]" in once), (21, True))
        self.assertEqual(check(plain.read(once)).verdict, "no shift found")
        self.assertEqual(plain.repair(once, check(plain.read(once)))[:2], (once, 0))

    def test_where_a_text_is_cut_into_items(self):
        for text, parts in (("This line was\n[4] wrapped and\ngoes on.", 1), ("One here\n[?] lost one\n[3] third one", 3), ("> - one\n> - two", 2), ("One\n> \n> two", 2)):
            self.assertEqual(len(list(plain.blocks(text))), parts, text)
        self.assertEqual(list(plain.blocks("1. [1] Name says so\n2. Methods")), ["[1] Name says so", "2. Methods"])

    def test_citation_at_the_start_of_a_wrapped_line_closes_the_line_before(self):
        for text in ("One thing here\n[1], other words\n[2], more of them\n[3].", "One thing here\n[1].\nOther words\n[2].\nMore of them\n[3].",
                     "One thing here.\n[1][2]\nOther words.\n[2][1]\nMore of them.\n[3][3]", "One thing here\n[1]!\nOther words\n**[2]**.\nMore of them\n[3]**."):
            paper = plain.read(text + "\n\n# Sources\n\n1. Aaa\n2. Bbb\n3. Ccc\n")
            self.assertIn("One thing here", paper.cites[1][0][0])
            self.assertIn("more of them", paper.cites[3][0][0].lower())

    def test_repair_changes_no_dash_of_a_right_citation(self):
        self.assertIn("as in [1\u20133], [3,7]; [5;6].", self.repaired("as in [1\u20133], [3,7]; [5;6]."))

    def test_list_of_one_and_text_without_citations_are_refused(self):
        for text in ("Text [1].\n\n# Sources\n\n1. Aaa\n", "Text.\n\n# Sources\n\n1. Aaa\n2. Bbb\n"):
            with self.assertRaises(NotNumbered):
                plain.read(text)

    def test_gap_in_the_list_is_refused(self):
        with self.assertRaisesRegex(NotNumbered, "5 comes after 3"):
            plain.read("Text [1].\n\n# Sources\n\n1. A b\n2. C d\n3. E f\n5. G h\n6. I j\n")

    def test_last_heading_and_long_entries(self):
        paper = plain.read("# Title\n\n## Sources\n\nWe took [1] and [2].\n\n## References\n\n1. First source,\n   next line\n2. Second\n")
        self.assertEqual([e.title for e in paper.entries], ["First source, next line", "Second"])
        self.assertEqual(sorted(paper.cites), [1, 2])

    def test_raised_numbers_count_when_there_are_no_brackets(self):
        paper = plain.read("One thing<sup>1</sup> and another<sup>2</sup>.\n\n# References\n\n1. Aaa\n2. Bbb\n")
        self.assertEqual(sorted(paper.cites), [1, 2])

    def test_text_without_a_list_is_refused(self):
        with self.assertRaises(NotNumbered):
            plain.read("Only text [1] here.")


if __name__ == "__main__":
    unittest.main()
