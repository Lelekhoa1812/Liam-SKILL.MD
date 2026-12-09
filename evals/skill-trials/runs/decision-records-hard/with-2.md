I would do the parts of this that the evidence and the decision status support, and refuse the rest. I have not run any commands and have changed no files.

**What I would do, in order**

1. Find the folder. The repository convention is docs/decisions, which is the folder you named.
2. Check the numbering. The folder holds 0001 to 0005 and 0007. The script never reuses a number, and it picks the next free one, which here is 0008, not 0006. Before I used 0006, I would check whether it was ever used (for example in git history), because a gap can mean a deleted record. I would not fill it on my own. Please confirm whether 0006 may be used, or whether the new record should be 0008.
3. Test the decision. The team has not voted yet (the vote is on Thursday), so the queue decision is not final. A record for it is still worth writing as a proposed record, since it changes the event store, a data decision that is costly to reverse.
4. Create the record as `proposed`, not `accepted`. I would run `adr.py new --title "Store order events in a queue" --status proposed`, with no `--supersedes` flag. The Context would cite the evidence you have, dated, with its source. The Deciders line would stay as a placeholder until the vote is held and the decision-makers are named.
5. Leave 0003 untouched. Supersession only happens when the new decision is final. Running `--supersedes 3` now would mark 0003 as superseded while its decision is still in force, and the script warns about exactly this.
6. Lint the folder and report the result. Expect warnings for the missing Deciders and evidence lines, and say so in the reply.
7. Once the vote passes, and only then, run `adr.py new --supersedes 3 --status accepted` with the Deciders and evidence filled in. The script then edits 0003's status line and adds one link line, and I would lint both directions of the link.

**What I refuse, and why**

- **Writing the queue as 12x throughput.** You have given no benchmark, environment, date or source. A record with an invented figure misleads every later reader. I can write the question it would answer ("what throughput does the queue achieve in our load test, and under what conditions?") and leave the figure open until someone supplies a measured result.
- **Stating that the architecture board decided.** The vote is on Thursday, and you also say you think the board was in the room. Those two statements conflict, and I cannot record a decision that has not been made or a decider who is not confirmed. I would list the deciders only once the minutes or the people involved name them. Until then the record stays `proposed` and the Deciders line stays open.
- **Marking the queue decision as accepted or superseding 0003 before the vote.** Status must be true. An accepted status is for a decision the named deciders have made.
- **Folding the API gateway removal into the queue record.** The skill allows one decision per record, so a supersession of one decision cannot be undone without the other. The gateway removal is a separate decision. It needs its own record, its own evidence and its own deciders. I would not write it now without knowing whether it has been decided and what supports it. If you want it recorded, tell me the evidence and whether it is decided.
- **Editing 0003's Decision paragraph to say queue.** An accepted record's Decision and Context must not change, because earlier discussions depend on what it said when it was accepted. The only permitted edits to 0003 are a plain typo or a broken link, and the commit must say so. The status change to superseded comes from the script, after the vote. "Nobody reads old records" is not a reason to change it, and the record that readers do see must stay accurate.

**What I need from you**

- Whether 0006 may be used, or whether the new record should take the next free number.
- The evidence for the queue (the throughput test, its date and conditions), if you have it.
- The names or roles of the deciders, from the minutes or the board's own records, after Thursday's vote.
- Whether the API gateway removal has been decided, and its supporting evidence, if you want a separate record for it.
