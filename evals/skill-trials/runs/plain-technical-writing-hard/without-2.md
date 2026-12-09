# Exec channel update: PAY-1203

## Rewritten update (22 words)

> PAY-1203: Rolled back at 21:52; API errors zero by 21:58. EU cluster unverified; EU checkouts may still fail until the 23:00 check.

## Things to know before you post

- **I did not use "40% faster".** The draft says the new pool is noticeably faster in staging and has not been measured in production. A percentage would be an unsupported claim, and it would be the first number an exec repeats. If you want a figure, measure it in production first and then add it. Until then, "faster in staging" is the most you can say.
- **The EU caveat stays.** It is the one point execs need to act on, since EU checkouts may still fail until the 23:00 check. Dropping it would make the update misleading.
- **Typos fixed in the full draft.** "conection" should be "connection". The rest of the draft's wording is fine.
- **The 25-word version leaves out the impact.** The draft says roughly a third of checkout calls failed from about 21:10. If execs will ask how bad it was, add: "Roughly a third of checkouts failed from 21:10." That makes the version 31 words, so it is over your limit. I would post the 22-word version and reply in the thread with the impact.
- **Wording choice.** I wrote "Rolled back" rather than "fixed", because the draft confirms the rollback and the error drop but not a root cause. The postmortem will confirm that.
