# Design

## Append-only history
Serves CAP-01, CAP-02. Scope items are never edited in place. A correction is a new item that refers to the old one, so the list of changes is complete.

## Stable approver identity
Serves CAP-01. The approver is recorded as a user ID, so a renamed user does not break the history.
