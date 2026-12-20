# Pack brief

Copy this file into the pack's working folder (next to the outputs, or a scratch folder if the person prefers) and fill it from evidence first, then from questions. One line per field, in this exact form:

`- **field** [status]: value`

Status is `known` (a source says so: end the value with `(source: <file, slide or message>)`), `inferred` (you guessed from context, including anything from the local overlay's programme facts; its house rules are `known (source: overlay house rules)`), `confirmed` (the person answered), `na` (does not apply in this mode: say why; never for the fields listed in brief-probe.md section 5; costs and dates the client already signed may be `known (source: signed file)`), `excluded` (costs, tone or risks only: the person declined at the lock; it stays out of the pack and is named in the hand-over), or `unknown`. The gate in `scripts/brief_check.py` passes when every required field is `known` or `confirmed` (or `na` or `excluded`, as above), holds a concrete value, and no decision below is still open. "TBC", "TBD" and "to confirm" count as open. Never invent content to fill a field: ask, or mark it `na` or `excluded` where allowed.

## Pack

- **client** [unknown]: the client organisation and programme; the local overlay's programme facts apply only when this matches them
- **mode** [unknown]: new, refresh, restyle, returned or follow-up (see SKILL.md)
- **outputs** [unknown]: which files this round produces or changes: document, doc copy (and whether it is where the client answers or a review copy), which decks, cover email (and whether a front summary is wanted, shown in full at the lock), and their file names

## Reader and decision

- **audience** [unknown]: who reads it at the client, their role, how technical they are, how long they will give it
- **decision** [unknown]: the one thing the client must decide or sign, and by when (a date or a rule)
- **signers** [unknown]: who signs for the client and for the supplier: names where known; a role alone only when that party fills in the name at signing
- **conductor-goal** [unknown]: what the person running this wants from the client in their own words, then restated as something checkable
- **tone** [unknown]: relationship and voice, with one quoted example sentence the person likes

## Content

- **projects** [unknown]: each project with its code, status in the shared vocabulary, and the evidence for that status (a demo, a run, a person who confirmed it)
- **done-when** [unknown]: for each step, a check the client can run, with a number, a named test set or an observable result
- **client-supplies** [unknown]: every input only the client can give, how it is shared, and the date it blocks
- **exclusions** [unknown]: what is not included, and what the client is most likely to assume is
- **dependencies** [unknown]: what must be true before each delivery date, including other people's decisions
- **risks** [unknown]: the two or three things most likely to make the client say no or the date slip
- **dates** [unknown]: every milestone with a real future date or a rule such as "one week after approval"; or "no calendar dates" if the person chose that (milestones only: version and signature dates stay (label a signed past date `(signed)`: the gate treats `(signed)` and `(history)` alike)); a past date kept on purpose is followed by "(history)"
- **costs** [unknown]: who pays for usage, credits or licences, what the client has been told, and what the client may see (a total, a monthly estimate, nothing); must be `confirmed` by the person

## Delivery

- **length** [unknown]: a page or slide count for each output
- **style** [unknown]: template or reference file, fonts and colours, footer text, `banned: <words>` (or `banned: none`) for the house word list, and `required: <words>` (or `required: none`) for words the house never drops
- **never-send** [unknown]: the literal terms that must not appear in client-facing files (each internal person's name, other clients' names, internal product code names), then the categories (hours, rates, internal notes); the literal terms feed `pack_check.py --never`
- **release-gate** [unknown]: who reviews first, who decides when it goes, and what is waiting on whom
- **handoff** [unknown]: who attaches, shares and sends, and what you must not do for them
- **version** [unknown]: v1 first issue, or v2 and what changed since the version the client saw
- **seen** [unknown]: for each file you will edit or replace, whether the client has seen it (sent or shown) and whether it is signed (a filled signature table); `no earlier file, first issue` in a new pack with nothing earlier. A seen or signed file is not edited in place unless the person asks in their own words (revisions.md section 1)

## Decisions

One line per decision, added as the rounds go. Status is `open` (not yet asked or answered), `skipped` (the person skipped it: ask again once), `confirmed` (the person answered during grilling; a line that changes what the client is told stays `proposed`), `proposed` (you drafted it or read it from free text; the lock question confirms it), `locked`, `superseded` (end the value with `(by Dn)`, the line that replaced it) or `dropped`. A locked decision names the outputs it changes and the date it was locked. A refresh, restyle, returned or follow-up brief always has at least one decision (in a restyle, the restyle choices themselves).

`- **D1** [locked]: <question> -> <answer, in the person's words if they typed them> (files: doc, doc copy, deck, email) (2026-12-20)`
