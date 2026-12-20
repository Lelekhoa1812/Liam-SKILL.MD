import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "brief_check.py")
TEMPLATE = os.path.join(HERE, "..", "assets", "brief-template.md")

FULL = {
    "audience": "client managing director, non-technical, five minutes",
    "decision": "sign off projects A and B by 20 March",
    "conductor-goal": "client signs 2 of 3 projects, 3rd gets a workshop",
    "tone": "warm and direct, for example: 'here is what you get'",
    "projects": "1A works today (demoed to the client 3 March), 1B Finishing with 1B.2 and 1B.3 open, 1C gathering context",
    "done-when": "each step passes on the client's 30-row test list",
    "client-supplies": "provider key and test list, shared securely, blocks 12 March",
    "exclusions": "outreach sequences, assumed by the client in the last call",
    "dependencies": "access in place before delivery",
    "risks": "access delay, the client expects outreach",
    "dates": "delivery 1 week after approval",
    "costs": "usage on the client's own account",
    "length": "6 pages and 5 slides",
    "style": "reference deck theme, footer text, no em dashes, banned: platform, required: none",
    "never-send": "\"Sam Lee\", \"Project Falcon\"; hours, rates and margin figures",
    "release-gate": "reviewer first, then the director",
    "handoff": "the person attaches and sends",
    "signers": "client managing director and the supplier's director, names at signing",
    "version": "v1, first issue",
    "client": "the client's operations team",
    "mode": "new",
    "outputs": "document, deck and cover email; no doc copy",
    "seen": "no earlier file, first issue",
}


def run(text):
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
        fh.write(text)
    try:
        return subprocess.run([sys.executable, SCRIPT, fh.name], capture_output=True, text=True)
    finally:
        os.unlink(fh.name)


def brief(overrides=None, status="confirmed"):
    data = dict(FULL)
    data.update(overrides or {})
    return "\n".join("- **%s** [%s]: %s" % (k, status, v) for k, v in data.items())


class BriefCheck(unittest.TestCase):
    def test_help(self):
        r = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

    def test_template_is_not_ready(self):
        r = subprocess.run([sys.executable, SCRIPT, TEMPLATE], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("NOT READY", r.stdout)

    def test_full_brief_is_ready(self):
        r = run(brief())
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_inferred_blocks(self):
        text = brief().replace("[confirmed]: client managing", "[inferred]: client managing")
        r = run(text)
        self.assertEqual(r.returncode, 1)
        self.assertIn("audience", r.stdout)

    def test_missing_field_blocks(self):
        text = "\n".join(l for l in brief().splitlines() if "**costs**" not in l)
        r = run(text)
        self.assertEqual(r.returncode, 1)
        self.assertIn("costs", r.stdout)

    def test_subjective_length_blocks(self):
        r = run(brief({"length": "short and professional"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("subjective", r.stdout)

    def test_measured_subjective_passes(self):
        r = run(brief({"length": "short: 5 pages"}))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_missing_file(self):
        r = subprocess.run([sys.executable, SCRIPT, "/nonexistent/brief.md"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class Gates(unittest.TestCase):
    def test_pending_words_block(self):
        r = run(brief({"dates": "TBC"}))
        self.assertEqual(r.returncode, 1)
        self.assertIn("pending", r.stdout)

    def test_decision_without_date_or_rule_blocks(self):
        r = run(brief({"decision": "sign off the scope"}))
        self.assertIn("no-measure", r.stdout)
        self.assertEqual(run(brief({"decision": "sign off 1A and 1B within 2 weeks of receipt"})).returncode, 0)

    def test_no_dates_is_an_explicit_choice(self):
        self.assertEqual(run(brief({"dates": "no calendar dates; rules only"})).returncode, 0)

    def test_known_needs_a_source(self):
        text = brief().replace("- **audience** [confirmed]", "- **audience** [known]")
        self.assertIn("unsourced", run(text).stdout)
        text = brief({"audience": "managing director (source: call notes 3 March)"}).replace("- **audience** [confirmed]", "- **audience** [known]")
        self.assertEqual(run(text).returncode, 0)

    def test_signers_and_version_required(self):
        text = "\n".join(l for l in brief().splitlines() if "**signers**" not in l)
        self.assertIn("signers", run(text).stdout)

    def test_decision_ledger(self):
        base = brief()
        self.assertEqual(run(base + "\n- **D1** [locked]: q -> yes two steps to finish (files: doc, deck) (2026-12-20)").returncode, 0)
        r = run(base + "\n- **D1** [skipped]: which reviewer")
        self.assertEqual(r.returncode, 1)
        self.assertIn("D1", r.stdout)
        self.assertIn("no-files", run(base + "\n- **D2** [locked]: q -> yes drop the cut-offs (2026-12-20)").stdout)
        self.assertIn("no-date", run(base + "\n- **D2** [locked]: q -> yes drop the cut-offs (files: doc)").stdout)
        self.assertEqual(run(base + "\n- **D3** [superseded]: three steps (by D4)").returncode, 0)


class RoundTwoGates(unittest.TestCase):
    def test_na_allowed_outside_core_fields(self):
        text = brief().replace("- **done-when** [confirmed]: each step passes on the client's 30-row test list", "- **done-when** [na]: deck-only restyle")
        self.assertEqual(run(text).returncode, 0, run(text).stdout)
        text = brief().replace("- **audience** [confirmed]", "- **audience** [na]")
        self.assertIn("audience", run(text).stdout)

    def test_overlay_fact_must_be_confirmed(self):
        text = brief({"projects": "1A works today (source: overlay section B)"}).replace("- **projects** [confirmed]", "- **projects** [known]")
        self.assertIn("overlay", run(text).stdout)

    def test_past_dates_block_with_today(self):
        b = brief({"dates": "workshop 16 Dec 2026, delivery 1 week after approval"})
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
            fh.write(b)
        try:
            r = subprocess.run([sys.executable, SCRIPT, fh.name, "--today", "2026-12-20"], capture_output=True, text=True)
            self.assertIn("past", r.stdout)
            r = subprocess.run([sys.executable, SCRIPT, fh.name, "--today", "2026-12-01"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
        finally:
            os.unlink(fh.name)

    def test_refresh_needs_decisions(self):
        r = run(brief({"mode": "refresh"}))
        self.assertIn("ledger", r.stdout)
        self.assertEqual(run(brief({"mode": "refresh"}) + "\n- **D1** [locked]: q -> yes keep two steps (files: doc) (20 Dec 2026)").returncode, 0)

    def test_overlay_house_rules_pass_and_placeholders_block(self):
        text = brief({"style": "Montserrat, footer text, banned: platform, required: none (source: overlay house rules)"}).replace("- **style** [confirmed]", "- **style** [known]")
        self.assertEqual(run(text).returncode, 0, run(text).stdout)
        self.assertIn("placeholder", run(brief({"client": "<client>"})).stdout)

    def test_status_claims_need_evidence(self):
        self.assertIn("no-open-steps", run(brief({"projects": "1A Finishing, 1B gathering context"})).stdout)
        self.assertIn("no-evidence", run(brief({"projects": "1A works today, 1B gathering context"})).stdout)
        self.assertIn("no-evidence", run(brief({"projects": "1A works today (runs nightly, used by staff)"})).stdout)
        self.assertIn("no-evidence", run(brief({"projects": "1A for sign-off, 1B gathering context"})).stdout)

    def test_costs_must_be_confirmed_by_the_person(self):
        text = brief({"costs": "usage on the client's account (source: last pack)"}).replace("- **costs** [confirmed]", "- **costs** [known]")
        self.assertIn("not-confirmed", run(text).stdout)

    def test_excluded_field_and_history_marks(self):
        text = brief().replace("- **costs** [confirmed]: usage on the client's own account", "- **costs** [excluded]: person declined, left out of the pack")
        self.assertEqual(run(text).returncode, 0, run(text).stdout)
        skipped = brief().replace("- **costs** [confirmed]: usage on the client's own account", "- **costs** [excluded]: skipped at lock, left out of the pack")
        self.assertIn("excluded", run(skipped).stdout)
        b = brief({"dates": "kick-off 3 Nov 2026 (history); review 10 Dec 2026"})
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
            fh.write(b)
        try:
            r = subprocess.run([sys.executable, SCRIPT, fh.name, "--today", "2026-12-20"], capture_output=True, text=True)
            self.assertIn("2026-12-10", r.stdout)
            self.assertNotIn("2026-11-03", r.stdout)
        finally:
            os.unlink(fh.name)

    def test_unconfirmed_address_and_changes_requested(self):
        self.assertIn("pending", run(brief({"release-gate": "reviewer first, address not yet confirmed"})).stdout)
        self.assertIn("no-rows", run(brief({"projects": "1A changes requested, 1B gathering context"})).stdout)

    def test_mode_with_colon_and_yearless_dates(self):
        self.assertEqual(run(brief({"mode": "returned: client rejected project 2"}) + "\n- **D1** [locked]: q -> yes x (files: doc) (2026-12-20)").returncode, 0)
        b = brief({"dates": "sign 15 January, then 1 week after approval"})
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
            fh.write(b)
        try:
            r = subprocess.run([sys.executable, SCRIPT, fh.name, "--today", "2026-12-20"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = subprocess.run([sys.executable, SCRIPT, fh.name, "--today", "2026-12-20"], capture_output=True, text=True)
        finally:
            os.unlink(fh.name)

    def test_dropped_needs_a_reason(self):
        base = "\n- **D1** [dropped]: weekly exports question"
        self.assertIn("no-reason", run(brief() + base).stdout)
        self.assertEqual(run(brief() + base + " (skipped at lock)").returncode, 0)

    def test_yearless_recent_date_is_past(self):
        b = brief({"dates": "wave 1 4 Dec"})
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as fh:
            fh.write(b)
        try:
            r = subprocess.run([sys.executable, SCRIPT, fh.name, "--today", "2026-12-20"], capture_output=True, text=True)
            self.assertIn("past", r.stdout)
        finally:
            os.unlink(fh.name)

    def test_follow_up_mode_and_run_log_evidence(self):
        text = brief({"mode": "follow-up: make 2C red", "projects": "1A works today (run log, 3 March), 1B gathering context"}) + "\n- **D1** [locked]: q -> yes x (files: deck) (2026-12-20)"
        r = run(text)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("decision", run(brief({"mode": "follow-up"})).stdout)

    def test_costs_cannot_be_na(self):
        text = brief().replace("- **costs** [confirmed]: usage on the client's own account", "- **costs** [na]: deck-only restyle")
        self.assertIn("costs", run(text).stdout)

    def test_never_send_needs_literal_terms(self):
        self.assertIn("no-terms", run(brief({"never-send": "internal names and hour estimates"})).stdout)
        self.assertEqual(run(brief({"never-send": "none: the client has seen every name"})).returncode, 0)

    def test_signers_cannot_be_excluded(self):
        text = brief().replace("- **signers** [confirmed]: client managing director and the supplier's director, names at signing", "- **signers** [excluded]: skipped at lock")
        self.assertIn("signers", run(text).stdout)

    def test_an_id_is_not_a_measure(self):
        self.assertIn("decision", run(brief({"decision": "sign off A4 and 1B.2"})).stdout)

    def test_number_words_are_a_measure(self):
        self.assertEqual(run(brief({"length": "five pages and three slides"})).returncode, 0)

    def test_tone_needs_an_example(self):
        self.assertIn("no-example", run(brief({"tone": "warm and direct"})).stdout)
        self.assertIn("no-example", run(brief({"tone": "warm, in the client's own words"})).stdout)

    def test_done_when_observable_words_pass(self):
        self.assertEqual(run(brief({"done-when": "none of your test list appears in the output"})).returncode, 0)
        self.assertIn("done-when", run(brief({"done-when": "the client is happy with the output"})).stdout)

    def test_unknown_mode(self):
        self.assertIn("unknown-mode", run(brief({"mode": "rewrite"})).stdout)


class RoundTenGates(unittest.TestCase):
    def test_locked_line_must_record_the_answer(self):
        base = brief({"mode": "refresh"})
        self.assertIn("no-answer", run(base + "\n- **D1** [locked]: keep two steps (files: doc) (2026-12-20)").stdout)
        self.assertEqual(run(base + "\n- **D1** [locked]: steps -> keep two (files: doc) (2026-12-20)").returncode, 0)

    def test_style_must_state_banned_words_or_none(self):
        self.assertIn("no-banned", run(brief({"style": "reference deck theme, footer text"})).stdout)
        self.assertEqual(run(brief({"style": "reference deck theme, banned: none, required: none"})).returncode, 0)

    def test_bare_after_is_not_a_date_rule(self):
        self.assertIn("no-measure", run(brief({"dates": "after the council budget meeting"})).stdout)
        self.assertEqual(run(brief({"dates": "delivery 1 week after approval"})).returncode, 0)
        self.assertEqual(run(brief({"dates": "two weeks after access is in place"})).returncode, 0)


class RoundElevenGates(unittest.TestCase):
    def test_delegated_answers_are_not_decisions(self):
        self.assertIn("non-answer", run(brief({"signers": "ask Dave, or the CIO, whoever"})).stdout)
        self.assertIn("non-answer", run(brief({"costs": "whatever you think"})).stdout)

    def test_client_to_name_at_signing_passes(self):
        self.assertEqual(run(brief({"signers": "client to name at signing; supplier director Jo Smith"})).returncode, 0)

    def test_banned_none_needs_a_confirmed_style(self):
        text = brief({"style": "reference deck theme, banned: none, required: none (source: reference deck)"}).replace("- **style** [confirmed]", "- **style** [known]")
        self.assertIn("banned-none", run(text).stdout)

    def test_one_letter_locked_answer_fails(self):
        base = brief({"mode": "refresh"})
        self.assertIn("no-answer", run(base + "\n- **D1** [locked]: steps -> a (files: doc) (2026-12-20)").stdout)


class RoundTwelveGates(unittest.TestCase):
    def test_version_label_is_not_a_date_measure(self):
        self.assertIn("no-measure", run(brief({"dates": "as per v1"})).stdout)

    def test_dump_prints_text(self):
        import subprocess, tempfile, os
        d = tempfile.mkdtemp(); f = os.path.join(d, "a.md")
        with open(f, "w") as fh:
            fh.write("hello pack")
        out = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "pack_check.py"), "--dump", f], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertIn("hello pack", out.stdout)


class RoundThirteenGates(unittest.TestCase):
    def test_signed_file_counts_as_evidence_in_a_restyle(self):
        ok = brief({"projects": "1A works today (as signed in the signed file), 1B gathering context"})
        self.assertEqual(run(ok).returncode, 0, run(ok).stdout)


class RoundFourteenGates(unittest.TestCase):
    def test_keep_the_dates_is_a_date_answer(self):
        self.assertEqual(run(brief({"dates": "keep the signed dates"})).returncode, 0)

    def test_excluded_costs_need_a_skip_or_decline(self):
        text = brief().replace("- **costs** [confirmed]: usage on the client's own account", "- **costs** [excluded]: left out")
        self.assertIn("excluded", run(text).stdout)

    def test_compare_lists_differences_and_ignores(self):
        d = tempfile.mkdtemp(); a = os.path.join(d, "a.md"); b = os.path.join(d, "b.md")
        with open(a, "w") as fh:
            fh.write("Same line\nOld wording\n")
        with open(b, "w") as fh:
            fh.write("Same line\nNew wording\nSummary added\n")
        script = os.path.join(os.path.dirname(__file__), "pack_check.py")
        out = subprocess.run([sys.executable, script, "--compare", a, b], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1)
        self.assertIn("- Old wording", out.stdout)
        self.assertIn("+ New wording", out.stdout)
        out = subprocess.run([sys.executable, script, "--compare", a, a], capture_output=True, text=True)
        self.assertIn("SAME TEXT", out.stdout)

    def test_email_txt_skips_id_missing(self):
        d = tempfile.mkdtemp(); doc = os.path.join(d, "doc.md"); em = os.path.join(d, "email.txt")
        with open(doc, "w") as fh:
            fh.write("1A.1 First step\n1A.2 Second step\n")
        with open(em, "w") as fh:
            fh.write("Hi, one line per project.\n")
        script = os.path.join(os.path.dirname(__file__), "pack_check.py")
        out = subprocess.run([sys.executable, script, doc, em], capture_output=True, text=True)
        self.assertNotIn("id-missing", out.stdout)


class RoundFifteenGates(unittest.TestCase):
    def test_role_only_signers_block(self):
        self.assertIn("role-only", run(brief({"signers": "the CFO"})).stdout)

    def test_dates_must_be_confirmed(self):
        text = brief().replace("- **dates** [confirmed]", "- **dates** [known]").replace("delivery 1 week after approval", "delivery 1 week after approval (source: last pack draft)")
        self.assertIn("unconfirmed-dates", run(text).stdout)

    def test_pptx_comments_are_searched(self):
        import zipfile
        d = tempfile.mkdtemp(); f = os.path.join(d, "deck.pptx")
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("ppt/slides/slide1.xml", "<p:sld><a:p><a:t>Hello</a:t></a:p></p:sld>")
            z.writestr("ppt/comments/comment1.xml", "<p:cmLst><p:cm authorId=\"0\"><p:text>ask Sam Lee</p:text></p:cm></p:cmLst>")
        script = os.path.join(os.path.dirname(__file__), "pack_check.py")
        out = subprocess.run([sys.executable, script, f, "--never", "Sam Lee"], capture_output=True, text=True)
        self.assertIn("Sam Lee", out.stdout)


class RoundSixteenGates(unittest.TestCase):
    def test_signed_date_source_is_accepted(self):
        text = brief().replace("- **dates** [confirmed]", "- **dates** [known]").replace("delivery 1 week after approval", "delivery 1 week after approval (source: signed v1)")
        self.assertNotIn("unconfirmed-dates", run(text).stdout)

    def test_project_without_status_word_blocks(self):
        self.assertIn("no-status", run(brief({"projects": "1A, 1B, 1C"})).stdout)

    def test_no_signature_is_a_signer_answer(self):
        self.assertNotIn("role-only", run(brief({"signers": "no signature, information deck"})).stdout)

    def test_restyle_decision_without_resign_has_a_measure(self):
        self.assertNotIn("no-measure", run(brief({"decision": "restyle only; no re-sign, signed v1 governs"})).stdout)

    def test_short_ignore_text_warns(self):
        import zipfile
        d = tempfile.mkdtemp(); f = os.path.join(d, "a.pptx")
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("ppt/slides/slide1.xml", "<p:sld><a:p><a:t>Hello there</a:t></a:p></p:sld>")
        script = os.path.join(os.path.dirname(__file__), "pack_check.py")
        out = subprocess.run([sys.executable, script, "--compare", f, f, "--ignore", "the"], capture_output=True, text=True)
        self.assertIn("short", out.stderr)


class RoundSeventeenGates(unittest.TestCase):
    def test_signed_costs_source_is_accepted(self):
        text = brief().replace("- **costs** [confirmed]", "- **costs** [known]")
        text = text.replace(brief().split("- **costs** [confirmed]: ")[1].splitlines()[0], "no cost lines (source: signed file)")
        self.assertNotIn("not-confirmed", run(text).stdout)

    def test_decision_may_say_no_calendar_date(self):
        self.assertNotIn("no-measure", run(brief({"decision": "approve the scope; no calendar date"})).stdout)


class RoundEighteenGates(unittest.TestCase):
    def test_one_letter_word_answer_locks(self):
        text = brief() + "\n- **D1** [locked]: q -> A single deck (files: deck) (2026-12-20)"
        self.assertEqual(run(text).returncode, 0)

    def test_title_only_signers_block(self):
        self.assertIn("role-only", run(brief({"signers": "Chief Financial Officer"})).stdout)

    def test_digits_in_source_are_not_a_measure(self):
        self.assertIn("no-measure", run(brief({"decision": "approve the scope (source: v2 call 12 Nov)"})).stdout)

    def test_unsigned_v1_date_source_does_not_pass(self):
        text = brief().replace("- **dates** [confirmed]", "- **dates** [known]").replace("delivery 1 week after approval", "delivery 1 week after approval (source: v1)")
        self.assertIn("unconfirmed-dates", run(text).stdout)

    def test_required_word_missing_is_flagged(self):
        d = tempfile.mkdtemp(); f = os.path.join(d, "a.txt")
        open(f, "w").write("hello")
        script = os.path.join(os.path.dirname(__file__), "pack_check.py")
        out = subprocess.run([sys.executable, script, f, "--required", "P-Female"], capture_output=True, text=True)
        self.assertIn("required", out.stdout)


class RoundNineteenGates(unittest.TestCase):
    def test_fine_is_not_a_locked_answer(self):
        text = brief() + "\n- **D1** [locked]: which reviewer -> fine (files: email) (2026-12-20)"
        self.assertIn("non-answer", run(text).stdout)

    def test_send_it_needs_a_recipient(self):
        text = brief() + "\n- **D1** [locked]: send now? -> just send it (files: email) (2026-12-20)"
        self.assertIn("send-no-recipient", run(text).stdout)

    def test_unknown_cost_line_blocks(self):
        self.assertIn("pending", run(brief({"costs": "1A: 3 credits; 1C: unknown"})).stdout)

    def test_added_project_needs_its_own_date(self):
        text = brief({"projects": "1A Works today (demo seen 2026-12-01); 1C Finishing, added in v2 (1C.1 open, 1C.2 open, none seen)", "dates": "keep the dates"})
        self.assertIn("added-dates", run(text).stdout)

    def test_confirmed_decision_waits_for_lock(self):
        text = brief() + "\n- **D1** [confirmed]: which reviewer -> Sam (files: email) (2026-12-20)"
        self.assertIn("settled in the lock call", run(text).stdout)


class RoundTwentyGates(unittest.TestCase):
    def test_style_needs_a_required_part(self):
        self.assertIn("no-required", run(brief({"style": "reference deck theme, banned: none"})).stdout)


class RoundTwentyOneChecks(unittest.TestCase):
    def test_word_comment_author_is_searched(self):
        import zipfile
        d = tempfile.mkdtemp(); f = os.path.join(d, "a.docx")
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("word/document.xml", "<w:document><w:p><w:t>Hello</w:t></w:p></w:document>")
            z.writestr("word/comments.xml", '<w:comments><w:comment w:author="Sam Lee"><w:p><w:t>ok</w:t></w:p></w:comment></w:comments>')
        script = os.path.join(os.path.dirname(__file__), "pack_check.py")
        out = subprocess.run([sys.executable, script, f, "--never", "Sam Lee"], capture_output=True, text=True)
        self.assertIn("Sam Lee", out.stdout)


class RoundTwentyOneGates(unittest.TestCase):
    def test_fine_is_not_a_locked_answer(self):
        text = brief().replace("- **audience** [confirmed]", "- **audience** [confirmed]") 
        self.assertIn("non-answer", run(brief({"audience": "fine"})).stdout)


class RoundTwentyTwoGates(unittest.TestCase):
    def test_seen_field_is_required(self):
        text = brief().replace("- **seen** [confirmed]", "- **seen** [unknown]")
        self.assertIn("seen", run(text).stdout)
        self.assertEqual(run(brief()).returncode, 0)


if __name__ == "__main__":
    unittest.main()
