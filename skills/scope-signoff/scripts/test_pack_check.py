"""Tests for pack_check.py. Run: python3 test_pack_check.py"""
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "pack_check.py")
sys.path.insert(0, HERE)
import pack_check  # noqa: E402


def docx(path, paras):
    body = "".join("<w:p><w:r><w:t>%s</w:t></w:r></w:p>" % p for p in paras)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", "<w:document><w:body>%s</w:body></w:document>" % body)


def pptx(path, slides):
    with zipfile.ZipFile(path, "w") as z:
        for i, paras in enumerate(slides, 1):
            body = "".join("<a:p><a:r><a:t>%s</a:t></a:r></a:p>" % p for p in paras)
            z.writestr("ppt/slides/slide%d.xml" % i, "<p:sld>%s</p:sld>" % body)


def pptx_with_notes(path, slide_text, note_text, author):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ppt/slides/slide1.xml", "<p:sld><a:p><a:r><a:t>%s</a:t></a:r></a:p></p:sld>" % slide_text)
        z.writestr("ppt/notesSlides/notesSlide1.xml", "<p:notes><a:p><a:r><a:t>%s</a:t></a:r></a:p></p:notes>" % note_text)
        z.writestr("docProps/core.xml", "<cp:coreProperties><dc:creator>%s</dc:creator></cp:coreProperties>" % author)


class PackCheck(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def p(self, name):
        return os.path.join(self.d, name)

    def kinds(self, files, **kw):
        return [f[0] for f in pack_check.check(files, kw.get("banned", []), kw.get("em", False))]

    def test_clean_pack(self):
        docx(self.p("doc.docx"), ["1B.2 Search people.", "Two steps are still to finish.", "1B.7 Should the default country be Singapore?"])
        pptx(self.p("deck.pptx"), [["Two steps to finish"]])
        self.assertEqual(self.kinds([self.p("doc.docx"), self.p("deck.pptx")]), [])

    def test_count_drift_across_files(self):
        docx(self.p("doc.docx"), ["Two steps are still to finish."])
        pptx(self.p("deck.pptx"), [["Three steps left"]])
        out = pack_check.check([self.p("doc.docx"), self.p("deck.pptx")], [], False)
        self.assertEqual([f[0] for f in out], ["count"])  # "left" and "to finish" mean the same
        pptx(self.p("deck.pptx"), [["Two steps left", "Three pages"]])
        out = pack_check.check([self.p("doc.docx"), self.p("deck.pptx")], [], False)
        self.assertEqual(out, [])  # a bare count with no "still open" ending is not compared

    def test_banned_word_whole_word_only(self):
        pptx(self.p("deck.pptx"), [["Connect it to the platform.", "Platformer games"]])
        self.assertEqual(self.kinds([self.p("deck.pptx")], banned=["platform"]), ["banned"])

    def test_em_dash_only_when_asked(self):
        docx(self.p("doc.docx"), ["Scope \u2014 agreed"])
        self.assertEqual(self.kinds([self.p("doc.docx")]), [])
        self.assertEqual(self.kinds([self.p("doc.docx")], em=True), ["em-dash"])

    def test_double_punctuation_but_not_ellipsis(self):
        docx(self.p("doc.docx"), ["Checked against connections..", "Wait for it..."])
        self.assertEqual(self.kinds([self.p("doc.docx")]), ["punctuation"])

    def test_question_without_mark(self):
        pptx(self.p("deck.pptx"), [["Do you set Singapore as default country", "What we need from you", "Staff can pick a persona"]])
        self.assertEqual(self.kinds([self.p("deck.pptx")]), ["question"])

    def test_placeholder_left_in(self):
        docx(self.p("doc.docx"), ["Prepared for <client>", "Date TBD"])
        self.assertEqual(self.kinds([self.p("doc.docx")]), ["placeholder", "placeholder"])

    def test_stale_and_missing_ids(self):
        docx(self.p("doc.docx"), ["1A.1 Find startups.", "A1 API key."])
        pptx(self.p("deck.pptx"), [["1A.6 Skip table"]])
        with open(self.p("copy.md"), "w") as fh:
            fh.write("- [ ] **1A.1** Find startups\n")
        out = pack_check.check([self.p("doc.docx"), self.p("deck.pptx"), self.p("copy.md")], [], False)
        got = sorted((f[0], f[1]) for f in out)
        self.assertEqual(got, [("id-missing", "A1"), ("id-stale", "1A.6")])

    def test_html_copy_is_read(self):
        with open(self.p("copy.html"), "w") as fh:
            fh.write("<p>Use the platform</p><script>var platform=1</script>")
        self.assertEqual(self.kinds([self.p("copy.html")], banned=["platform"]), ["banned"])

    def test_never_terms_in_notes_and_properties(self):
        pptx_with_notes(self.p("deck.pptx"), "Overview", "Ask Sam about the margin", "Sam Lee")
        out = pack_check.check([self.p("deck.pptx")], [], False, ["Sam"])
        self.assertEqual(sorted(f[1].split(": ")[1] for f in out), ["notes 1", "property creator"])

    def test_notes_not_checked_for_style(self):
        pptx_with_notes(self.p("deck.pptx"), "Overview", "Do you set this up..", "Team")
        self.assertEqual(pack_check.check([self.p("deck.pptx")], ["platform"], False), [])

    def test_headers_footers_deletions_masters(self):
        with zipfile.ZipFile(self.p("doc.docx"), "w") as z:
            z.writestr("word/document.xml", "<w:document><w:p><w:r><w:delText>Ask Sam</w:delText></w:r></w:p></w:document>")
            z.writestr("word/footer1.xml", "<w:ftr><w:p><w:r><w:t>Prepared by Sam</w:t></w:r></w:p></w:ftr>")
        with zipfile.ZipFile(self.p("deck.pptx"), "w") as z:
            z.writestr("ppt/slides/slide1.xml", "<p:sld></p:sld>")
            z.writestr("ppt/slideMasters/slideMaster1.xml", "<p:sldMaster><a:p><a:r><a:t>Sam's draft</a:t></a:r></a:p></p:sldMaster>")
        out = pack_check.check([self.p("doc.docx"), self.p("deck.pptx")], [], False, ["Sam"])
        self.assertEqual(sorted(f[1].split(": ")[1] for f in out), ["footer", "master 1", "para 1"])

    def test_never_is_whole_word(self):
        docx(self.p("doc.docx"), ["Samantha signs"])
        self.assertEqual(pack_check.check([self.p("doc.docx")], [], False, ["Sam"]), [])

    def test_counts_per_project(self):
        docx(self.p("doc.docx"), ["Two steps in 1A need sign-off."])
        pptx(self.p("deck.pptx"), [["Three steps in 1A"]])
        out = pack_check.check([self.p("doc.docx"), self.p("deck.pptx")], [], False)
        self.assertEqual([(f[0], f[1]) for f in out], [("count", "step in 1A")])

    def test_banned_word_in_footer(self):
        with zipfile.ZipFile(self.p("doc.docx"), "w") as z:
            z.writestr("word/document.xml", "<w:document><w:p><w:r><w:t>Fine.</w:t></w:r></w:p></w:document>")
            z.writestr("word/footer1.xml", "<w:ftr><w:p><w:r><w:t>Our platform</w:t></w:r></w:p></w:ftr>")
        self.assertEqual([f[0] for f in pack_check.check([self.p("doc.docx")], ["platform"], False)], ["banned"])

    def test_rates_only_when_asked(self):
        docx(self.p("doc.docx"), ["Build at $150/h", "Two weeks after approval", "Day rates apply", "About 40 hours of work"])
        self.assertEqual(pack_check.check([self.p("doc.docx")], [], False), [])
        self.assertEqual([f[0] for f in pack_check.check([self.p("doc.docx")], [], False, (), True)], ["rate", "rate", "rate"])

    def test_bad_file_name(self):
        path = self.p("Programme 2? Waves.docx")
        docx(path, ["Fine."])
        self.assertEqual([f[0] for f in pack_check.check([path], [], False)], ["filename"])
        ok = self.p("Scope & Definition \u2013 v2.docx")
        docx(ok, ["Fine."])
        self.assertEqual(pack_check.check([ok], [], False), [])

    def test_exit_codes(self):
        docx(self.p("doc.docx"), ["Fine."])
        self.assertEqual(subprocess.run([sys.executable, SCRIPT, self.p("doc.docx")], capture_output=True).returncode, 0)
        docx(self.p("bad.docx"), ["Use the platform"])
        self.assertEqual(subprocess.run([sys.executable, SCRIPT, self.p("bad.docx"), "--banned", "platform"], capture_output=True).returncode, 1)
        self.assertEqual(subprocess.run([sys.executable, SCRIPT, self.p("nope.docx")], capture_output=True).returncode, 2)


class StatusWords(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_synonym_cell_flagged_only_with_option(self):
        a = os.path.join(self.d, "a.docx")
        docx(a, ["2B.2", "In progress", "Works today", "We are in progress on the build of the search."])
        self.assertEqual([f for f in pack_check.check([a], [], False) if f[0] == "status-word"], [])
        f = [f for f in pack_check.check([a], [], False, status_words=True) if f[0] == "status-word"]
        self.assertEqual(len(f), 1)
        self.assertIn("In progress", f[0][2])

    def test_canonical_words_pass_and_sentences_are_ignored(self):
        a = os.path.join(self.d, "a.docx")
        docx(a, ["Finishing", "For sign-off", "Gathering context", "Changes requested", "The work is done when SBC signs."])
        self.assertEqual([f for f in pack_check.check([a], [], False, status_words=True) if f[0] == "status-word"], [])

    def test_deck_pill_flagged(self):
        a = os.path.join(self.d, "a.pptx")
        pptx(a, [["Blocked"], ["Works today"]])
        f = [f for f in pack_check.check([a], [], False, status_words=True) if f[0] == "status-word"]
        self.assertEqual([x[1] for x in f], ["a.pptx: slide 1"])




if __name__ == "__main__":
    unittest.main()
