---
scopes:
  - all/writing/doc
id: doc.rules-not-stories
level: must
---

[MUST] A rules document states the rule and one clause of why.

Rejected alternatives, the evidence that settled them, and the sequence of
decisions belong in working notes. A design document is consulted for the
current rule; narrative archaeology forces the reader to recover it from
history.

[MUST] A reader with no shared history can follow it.

Write for someone who has never seen the project. A sentence that only parses
because the author remembers the meeting is not documentation.

### Onboarding text

[SHOULD] Describe what the project is and how to use it, never what changed.

Describe the system as it stands. A changelog belongs to git, and a reader who
needs the current behaviour should not have to reconstruct it from a diff.
