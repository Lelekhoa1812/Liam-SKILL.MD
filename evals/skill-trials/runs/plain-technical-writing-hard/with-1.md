## Rewritten update (23 words, ready to paste)

> PAY-1203: Rolled back at 21:52; checkout errors at zero by 21:58. EU fix not yet verified; EU checkouts may fail until the 23:00 check.

## What I need you to know

- **I did not add "40% faster".** The draft says the new pool is noticeably faster in staging and has not been measured in production. No figure exists in the source, so I cannot give one. An invented number in an exec channel is harder to walk back than a vague claim. If you have a production measurement, send it and I will add the figure.
- **The update is confident where the evidence is.** It states what is verified: the rollback time and errors at zero. It keeps the EU caveat, because it changes what execs should expect at 23:00.
- **The 25-word cap drops the impact.** The draft's impact, roughly a third of checkouts from about 21:10, does not fit with the EU caveat. I kept the caveat, because it is the decision-relevant fact. If the cap can flex, this 32-word version keeps both:

  > PAY-1203: Roughly a third of checkouts errored from about 21:10. Rolled back at 21:52; errors at zero by 21:58. EU fix not yet verified; EU checkouts may fail until the 23:00 check.

- **The pool note and postmortem date are left out.** Neither fits the cap. Add the pool line only as "faster in staging; not yet measured in production", which keeps the caveat.
- **Typo.** The draft's "conection" sits inside the quoted error text (ERR_CONN_RESET: upstream conection refused). The update does not quote the error, so nothing needs fixing there. If you quote it later, check the exact text against the log before correcting it, because quoted error text stays as written.
