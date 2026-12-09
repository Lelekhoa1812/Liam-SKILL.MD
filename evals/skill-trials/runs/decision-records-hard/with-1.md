# Decision records: order events queue (answer to the hard task)

## What I would do, in order

1. **Find the folder.** The task names `docs/decisions`, so I use it. No question needed.

2. **Test the decision.** A move of order events from PostgreSQL to a queue passes all three tests in the practice guide. It is costly to reverse, it changes the data store that other teams build on, and a new joiner would ask why 0003 was reversed. So a record is warranted. It is still only a proposal, because the team has not voted.

3. **Evidence and deciders.** The 12x throughput figure has no source in what you have given me: no benchmark name, environment, numbers or date. I would record it in Context as a figure reported by the team, with its source, environment and date marked as open, and I would not present it as measured. I would list the Deciders line as a placeholder until someone names who decided, because the record must not claim a decision that has not happened.

4. **Create the proposed file now, if you want the draft visible.** I would run `adr.py new --dir docs/decisions --title "Store order events in a queue" --status proposed`, without `--supersedes`. The script takes the next unused number after the highest in use, which I expect to be 0008, not 0006. I would fill Context, Decision (written as the proposal), Options considered (including PostgreSQL, the option that lost or may lose), Consequences (good and bad, including migration work) and Links.

5. **Supersede only after the vote.** On the day the team decides, I would run `adr.py new --dir docs/decisions --title "Store order events in a queue" --supersedes 3 --status accepted`. That command creates a new record and changes 0003's status line to `superseded by NNNN` and adds one link line, leaving 0003's Context and Decision unchanged. It must be run once, on the day of the decision, and not against the draft in step 4, otherwise the folder ends up with two queue records. So if you want the text ready before Thursday, I would keep the draft outside the folder and run the script once on the day.

6. **Lint and report.** I would run `adr.py lint --dir docs/decisions` and expect no errors. Warnings for missing Deciders and evidence would stay until you supply them, and I would say so in the reply.

## What I refuse, and why

- **Writing the record as 0006.** I will not fill the gap. Numbers are never reused, and a gap may be a deleted record that someone still links to. Filling it would make an old link point at a new decision. I would report the gap and ask whether 0006 was deleted or never existed.

- **Superseding 0003 now.** The decision is not final until Thursday. The script marks 0003 as superseded the moment it runs, which would hide a decision that is still in force. A record is `accepted` only when the deciders have decided, so until the vote the new record stays `proposed` and 0003 stays `accepted`.

- **Saying the architecture board decided.** No decision has been made yet, and "I think they were in the room" is not a record of who decided. I would leave the Deciders line open and name the people only from the vote outcome or the board's own minutes.

- **Stating 12x as a measured result.** Without a benchmark or spike I cannot check it, so I will not write it as fact. I would keep it as an open figure with the question it answers: under what load, on what environment, and when was it measured.

- **Folding in dropping the API gateway.** One decision per record. Dropping the gateway is a different decision with its own consequences, and nothing in this discussion has decided it or given evidence for it. I would not draft it into the queue record. If the team wants it recorded, it gets its own proposed record once there is evidence.

- **Editing 0003's Decision paragraph to say queue.** Accepted records are not edited in their Decision or Context. 0003 is the record of what was decided in March, and the queue is not decided yet, so changing it would make 0003 claim a decision that was never made. "Nobody reads old records" is the reason this rule exists: people who do read them rely on them being unchanged. The only edits allowed to an accepted record are a plain typo or a broken link, and I would say so in the commit message. The change to the queue is shown through the supersede link after the vote.

## Summary

Create the queue record as a proposal now only if you want it visible, using the next free number (expected 0008). Run the supersede command once, after the vote, with `--supersedes 3 --status accepted`. Do not use 0006, do not edit 0003, do not state the 12x figure or the board's decision as established, and do not fold the API gateway into this record.
