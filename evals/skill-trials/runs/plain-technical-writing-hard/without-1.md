# PAY-1203 exec update

## Rewritten update (22 words)

> PAY-1203: Rolled back at 21:52; errors zero since 21:58. EU not yet verified, so EU checkouts may fail until the 23:00 check.

## Notes for the on-call engineer

- **I did not include the "40% faster" claim.** The draft says the new pool is "noticeably faster in staging" but "not measured in production". A percentage from staging would be unsupported, and execs would likely repeat it as a production fact. If you want a performance line, the accurate version is: "New connection pool looks faster in staging; production not yet measured." That does not fit under 25 words alongside the EU caveat, so I left it out. Add it to the postmortem once there is production data.
- **The EU caveat is kept on purpose.** The fix is not verified on the EU cluster, so that is the one point execs most need to act on. Cutting it would make the update misleading.
- **Typos fixed.** "conection" is corrected in the body, which is no longer in the exec text. The exec text has no typos.
- **Consistency check for the postmortem, not the exec channel.** The draft says the API returned `ERR_CONN_RESET` but the message reads "upstream connection refused (pool=payments-ro)". These describe different failure modes (a reset versus a refused connection). Confirm the exact error before the postmortem is written.
- **Dropped for length:** the rollback command, the "roughly a third of checkout calls" impact figure, and the postmortem timing. If execs ask for impact, "about a third of checkouts" is accurate from the draft and could be added to a follow-up message.
- The 23:00 check is stated as a time in the draft. If that check has already happened by the time this is posted, update the EU line instead of repeating it.
