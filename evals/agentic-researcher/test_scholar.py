"""Tests for skills/agentic-researcher/scripts/scholar.py.

Run from the repository root:
    python3 -m unittest discover -s evals/agentic-researcher

These tests never touch the network. scholar.fetch is replaced by a FakeWeb that returns canned
(status, body) replies chosen by a substring of the URL, and MIN_INTERVAL is emptied so nothing sleeps.
Exit codes: 0 verified or exists, 1 usage or network problem, 5 a citation is mismatch, retracted or not_found.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "agentic-researcher" / "scripts" / "scholar.py"

_spec = importlib.util.spec_from_file_location("agentic_scholar", SCRIPT)
scholar = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(scholar)

CROSSREF_NATURE = {"message": {
    "title": ["Deep learning"],
    "published": {"date-parts": [[2015, 5, 28]]},
    "author": [{"family": "LeCun"}, {"family": "Bengio"}, {"family": "Hinton"}],
    "container-title": ["Nature"],
    "type": "journal-article",
    "DOI": "10.1038/nature14539",
}}

OPENALEX_CLEAN = (200, json.dumps({"is_retracted": False}))
OPENALEX_RETRACTED = (200, json.dumps({"is_retracted": True}))

ATOM_VASWANI = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>ArXiv Query</title>
  <entry>
    <id>http://arxiv.org/abs/1706.03762v7</id>
    <published>2017-06-12T17:57:34Z</published>
    <title>Attention Is All You Need</title>
    <author><name>Ashish Vaswani</name></author>
    <author><name>Noam Shazeer</name></author>
  </entry>
</feed>
"""

ATOM_ERROR = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>ArXiv Query</title>
  <entry>
    <id>http://arxiv.org/api/errors#incorrect_id</id>
    <title>Error</title>
    <summary>incorrect id format for 9999.99999</summary>
  </entry>
</feed>
"""

OPENALEX_TITLE_HITS = {"results": [
    {"title": "Attention is all you need for cats", "publication_year": 2019, "doi": None,
     "id": "https://openalex.org/W1", "is_retracted": False, "cited_by_count": 900, "authorships": []},
    {"title": "Attention Is All You Need", "publication_year": 2017,
     "doi": "https://doi.org/10.48550/arXiv.1706.03762", "id": "https://openalex.org/W2",
     "is_retracted": False, "cited_by_count": 100,
     "authorships": [{"author": {"display_name": "Ashish Vaswani"}}]},
]}

# Routes are checked in order, so the more specific title search comes before the generic OpenAlex route.
CROSSREF_OK = ("api.crossref.org/works/10.1038", (200, json.dumps(CROSSREF_NATURE)))
ARXIV_OK = ("export.arxiv.org/api/query?id_list", (200, ATOM_VASWANI))


def run(*args: str):
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = scholar.main(list(args))
        except SystemExit as exc:  # argparse exits with 2 on bad usage
            code = int(exc.code or 0)
    return code, out.getvalue(), err.getvalue()


class FakeWeb:
    """Replaces scholar.fetch. Each route is (URL substring, reply); a reply is (status, body) or an
    exception instance to raise. Every requested URL is recorded; an unmatched URL fails the test."""

    def __init__(self, routes):
        self.routes = list(routes)
        self.calls: list[str] = []

    def __call__(self, url, retries=3):
        self.calls.append(url)
        for needle, reply in self.routes:
            if needle in url:
                if isinstance(reply, BaseException):
                    raise reply
                return reply
        raise AssertionError(f"test made an unexpected request: {url}")

    def requested(self, needle: str) -> list[str]:
        return [u for u in self.calls if needle in u]


class ScholarTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="agentic-scholar-"))
        self._saved_fetch = scholar.fetch
        self._saved_interval = scholar.MIN_INTERVAL
        scholar.MIN_INTERVAL = {}

    def tearDown(self) -> None:
        scholar.fetch = self._saved_fetch
        scholar.MIN_INTERVAL = self._saved_interval
        shutil.rmtree(self.tmp, ignore_errors=True)

    def use(self, *routes) -> FakeWeb:
        web = FakeWeb(routes)
        scholar.fetch = web
        return web


class DoiVerification(ScholarTestCase):
    def test_matching_title_is_verified_and_exits_0(self) -> None:
        self.use(CROSSREF_OK, ("api.openalex.org", OPENALEX_CLEAN))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual((data["bad"], data["errors"]), (0, 0))
        result = data["results"][0]
        self.assertEqual(result["verdict"], "verified")
        self.assertEqual(result["title"], "Deep learning")
        self.assertEqual(result["title_match"], 1.0)
        self.assertEqual(result["year"], 2015)
        self.assertEqual(result["authors"], ["LeCun", "Bengio", "Hinton"])
        self.assertIs(result["retracted"], False)

    def test_different_title_is_a_mismatch_and_exits_5(self) -> None:
        self.use(CROSSREF_OK, ("api.openalex.org", OPENALEX_CLEAN))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Quantum cookery for beginners")
        self.assertEqual(code, 5)
        data = json.loads(out)
        self.assertEqual(data["results"][0]["verdict"], "mismatch")
        self.assertLess(data["results"][0]["title_match"], 0.85)
        self.assertEqual(data["bad"], 1)

    def test_crossref_404_is_not_found_and_exits_5(self) -> None:
        self.use(("api.crossref.org", (404, "")))
        code, out, _ = run("verify", "--doi", "10.9999/does-not-exist", "--title", "Anything")
        self.assertEqual(code, 5)
        self.assertEqual(json.loads(out)["results"][0]["verdict"], "not_found")

    def test_openalex_retraction_flag_gives_retracted_and_exits_5(self) -> None:
        self.use(CROSSREF_OK, ("api.openalex.org", OPENALEX_RETRACTED))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning")
        self.assertEqual(code, 5)
        result = json.loads(out)["results"][0]
        self.assertEqual(result["verdict"], "retracted")
        self.assertIs(result["retracted"], True)

    def test_failed_retraction_check_fails_closed_to_exists(self) -> None:
        self.use(CROSSREF_OK, ("api.openalex.org", (503, "")))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning")
        self.assertEqual(code, 0)
        result = json.loads(out)["results"][0]
        self.assertEqual(result["verdict"], "exists")
        self.assertEqual(result["retraction_check"], "unavailable")

    def test_no_retraction_check_skips_the_openalex_call(self) -> None:
        web = self.use(CROSSREF_OK, ("api.openalex.org", OPENALEX_RETRACTED))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning",
                           "--no-retraction-check")
        self.assertEqual(code, 0)
        self.assertEqual(web.requested("api.openalex.org"), [])
        self.assertEqual(json.loads(out)["results"][0]["verdict"], "verified")

    def test_doi_prefix_forms_are_normalised(self) -> None:
        for given in ("https://doi.org/10.1038/nature14539", "http://dx.doi.org/10.1038/nature14539",
                      "doi:10.1038/nature14539"):
            with self.subTest(given=given):
                web = self.use(CROSSREF_OK, ("api.openalex.org", OPENALEX_CLEAN))
                code, out, _ = run("verify", "--doi", given, "--title", "Deep learning")
                self.assertEqual(code, 0)
                self.assertEqual(len(web.requested("api.crossref.org/works/10.1038/nature14539")), 1)
                self.assertEqual(json.loads(out)["results"][0]["id"], "10.1038/nature14539")

    def test_network_failure_is_exit_1(self) -> None:
        self.use(("api.crossref.org", scholar.NetError("api.crossref.org: timed out")))
        code, _, err = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning")
        self.assertEqual(code, 1)
        self.assertIn("network", err)

    def test_verify_without_identifiers_is_a_usage_error(self) -> None:
        web = self.use()
        code, _, err = run("verify")
        self.assertEqual(code, 1)
        self.assertIn("give --doi, --arxiv or --title", err)
        self.assertEqual(web.calls, [], "no request may be made without an identifier")


class ArxivVerification(ScholarTestCase):
    def test_arxiv_feed_with_matching_title_is_verified(self) -> None:
        web = self.use(ARXIV_OK)
        code, out, _ = run("verify", "--arxiv", "arXiv:1706.03762", "--title", "Attention is all you need")
        self.assertEqual(code, 0)
        self.assertEqual(len(web.requested("id_list=1706.03762")), 1, "the arXiv prefix must be stripped")
        result = json.loads(out)["results"][0]
        self.assertEqual(result["verdict"], "verified")
        self.assertEqual(result["title"], "Attention Is All You Need")
        self.assertEqual(result["year"], 2017)
        self.assertEqual(result["authors"], ["Ashish Vaswani", "Noam Shazeer"])
        self.assertEqual(result["url"], "http://arxiv.org/abs/1706.03762v7")

    def test_arxiv_error_entry_is_not_found(self) -> None:
        self.use(("export.arxiv.org", (200, ATOM_ERROR)))
        code, out, _ = run("verify", "--arxiv", "9999.99999", "--title", "Anything")
        self.assertEqual(code, 5)
        self.assertEqual(json.loads(out)["results"][0]["verdict"], "not_found")


class TitleVerification(ScholarTestCase):
    def test_title_search_picks_the_best_match(self) -> None:
        self.use(("title.search", (200, json.dumps(OPENALEX_TITLE_HITS))))
        code, out, _ = run("verify", "--title", "Attention is all you need", "--year", "2017")
        self.assertEqual(code, 0)
        result = json.loads(out)["results"][0]
        self.assertEqual(result["verdict"], "verified")
        self.assertEqual(result["best"]["openalex"], "https://openalex.org/W2")
        self.assertEqual(result["best"]["year"], 2017)
        self.assertEqual(result["title_match"], 1.0)

    def test_year_off_by_more_than_one_is_a_mismatch(self) -> None:
        self.use(("title.search", (200, json.dumps(OPENALEX_TITLE_HITS))))
        code, out, _ = run("verify", "--title", "Attention is all you need", "--year", "2010")
        self.assertEqual(code, 5)
        self.assertEqual(json.loads(out)["results"][0]["verdict"], "mismatch")

    def test_year_off_by_one_is_still_verified(self) -> None:
        self.use(("title.search", (200, json.dumps(OPENALEX_TITLE_HITS))))
        code, out, _ = run("verify", "--title", "Attention is all you need", "--year", "2018")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["results"][0]["verdict"], "verified")


class Batch(ScholarTestCase):
    def test_batch_reads_mixed_jsonl_items(self) -> None:
        path = self.tmp / "refs.jsonl"
        path.write_text(
            json.dumps({"doi": "10.1038/nature14539", "title": "Deep learning"}) + "\n"
            + "\n"  # blank lines are skipped
            + json.dumps({"arxiv": "1706.03762", "title": "Attention Is All You Need"}) + "\n"
            + json.dumps({"title": "A paper that does not exist zzqx", "year": 2020}) + "\n",
            encoding="utf-8")
        self.use(("title.search", (200, json.dumps({"results": []}))), CROSSREF_OK, ARXIV_OK,
                 ("api.openalex.org", OPENALEX_CLEAN))
        code, out, _ = run("batch", str(path))
        self.assertEqual(code, 5, "one citation is not_found")
        data = json.loads(out)
        self.assertEqual([r["verdict"] for r in data["results"]], ["verified", "verified", "not_found"])
        self.assertEqual((data["bad"], data["errors"]), (1, 0))

    def test_batch_rejects_a_line_that_is_not_json(self) -> None:
        path = self.tmp / "refs.jsonl"
        path.write_text('{"doi": "10.1038/nature14539"}\n{not json\n', encoding="utf-8")
        self.use()
        code, _, err = run("batch", str(path))
        self.assertEqual(code, 1)
        self.assertIn("line 2 is not JSON", err)


class Search(ScholarTestCase):
    def test_crossref_search_parses_items(self) -> None:
        items = {"message": {"items": [{
            "title": ["Deep learning"], "issued": {"date-parts": [[2015, 5, 28]]},
            "DOI": "10.1038/nature14539", "container-title": ["Nature"],
        }]}}
        web = self.use(("api.crossref.org/works?query.bibliographic", (200, json.dumps(items))))
        code, out, _ = run("search", "deep learning", "--source", "crossref", "--limit", "5")
        self.assertEqual(code, 0)
        self.assertIn("rows=5", web.requested("crossref")[0])
        data = json.loads(out)
        self.assertEqual(data["source"], "crossref")
        self.assertEqual(data["results"], [{"title": "Deep learning", "year": 2015,
                                            "doi": "10.1038/nature14539", "venue": "Nature"}])

    def test_arxiv_search_parses_entries(self) -> None:
        self.use(("export.arxiv.org/api/query?search_query", (200, ATOM_VASWANI)))
        code, out, _ = run("search", "attention", "--source", "arxiv")
        self.assertEqual(code, 0)
        titles = [r["title"] for r in json.loads(out)["results"]]
        self.assertEqual(titles, ["Attention Is All You Need"])

    def test_search_limit_out_of_range_is_a_usage_error(self) -> None:
        self.use()
        self.assertEqual(run("search", "x", "--limit", "0")[0], 1)



def crossref_with_notice(notice_type: str) -> tuple:
    body = json.loads(json.dumps(CROSSREF_NATURE))
    body["message"]["update-to"] = [{"DOI": "10.1038/nature14539", "type": notice_type, "source": "publisher"}]
    return ("api.crossref.org/works/10.1038", (200, json.dumps(body)))


class CrossrefNotices(ScholarTestCase):
    """A Crossref retraction, withdrawal or removal notice is decisive, even when OpenAlex cannot be reached."""

    def test_crossref_retraction_notice_counts_when_openalex_is_down(self) -> None:
        self.use(crossref_with_notice("retraction"), ("api.openalex.org", (503, "")))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning")
        self.assertEqual(code, 5)
        result = json.loads(out)["results"][0]
        self.assertEqual(result["verdict"], "retracted")
        self.assertEqual(result["retraction_source"], "crossref-notice")
        self.assertIs(result["retracted"], True)

    def test_crossref_withdrawal_notice_counts_with_retraction_check_off(self) -> None:
        self.use(crossref_with_notice("withdrawal"))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning",
                           "--no-retraction-check")
        self.assertEqual(code, 5)
        self.assertEqual(json.loads(out)["results"][0]["verdict"], "retracted")

    def test_expression_of_concern_is_a_note_not_a_retraction(self) -> None:
        self.use(crossref_with_notice("expression_of_concern"), ("api.openalex.org", OPENALEX_CLEAN))
        code, out, _ = run("verify", "--doi", "10.1038/nature14539", "--title", "Deep learning")
        self.assertEqual(code, 0)
        result = json.loads(out)["results"][0]
        self.assertEqual(result["verdict"], "verified")
        self.assertIs(result["retracted"], False)
        self.assertIn("expression of concern", result["note"])


if __name__ == "__main__":
    unittest.main()
