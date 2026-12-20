# Pack brief

Copy this file to a working location and fill it from evidence first, then from questions. One line per field, in this exact form:

`- **field** [status]: value`

Status is `known` (a source says so, name it), `inferred` (you guessed from context), `confirmed` (the person answered), or `unknown`. The gate in `scripts/brief_check.py` passes only when every required field is `known` or `confirmed` and holds a concrete value.

## Reader and decision

- **audience** [unknown]: who reads it at the client, their role, how technical they are, how long they will give it
- **decision** [unknown]: the one thing the client must decide or sign, and by when
- **conductor-goal** [unknown]: what the person running this wants from the client in their own words, then restated as something checkable
- **tone** [unknown]: relationship and voice, with one example sentence the person likes

## Content

- **projects** [unknown]: each project with its code, status in the shared vocabulary, and the evidence for that status
- **done-when** [unknown]: for each step, a check the client can run, with a number, a named test set or an observable result
- **client-supplies** [unknown]: every input only the client can give, how it is shared, and the date it blocks
- **exclusions** [unknown]: what is not included, and what the client is most likely to assume is
- **dependencies** [unknown]: what must be true before each delivery date, including other people's decisions
- **risks** [unknown]: the two or three things most likely to make the client say no or the date slip
- **dates** [unknown]: every milestone with a real date or a rule such as "one week after approval"
- **costs** [unknown]: who pays for usage, credits or licences, and what the client has been told

## Delivery

- **length** [unknown]: a page or slide count for each output
- **style** [unknown]: template file or house style, fonts and colours, footer text, words that are banned or required
- **never-send** [unknown]: names, figures or internal notes that must not appear in client-facing files
- **release-gate** [unknown]: who reviews first, who decides when it goes, and what is waiting on whom
- **handoff** [unknown]: who attaches, shares and sends, and what you must not do for them
