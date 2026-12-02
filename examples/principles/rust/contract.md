---
scopes:
  - all/dev/lang/rust
  - all/dev/lang/python
id: rust.cross-language-contract
level: must
---

[MUST] A wire format shared with another language is defined once, in a file both
sides read.

Two parsers drifting apart is the failure this rule exists to prevent. The
binding is generated from the definition, or the definition is a documented
constant both sides cite by name — never a struct in one language that the
other re-encodes by hand.

This rule declares two scopes because it constrains neither language alone:
it governs their boundary, and applies whenever either side is being edited.
