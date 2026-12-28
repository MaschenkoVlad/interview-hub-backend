# ADR-BE-005: Immutable content identity, aliases, and revisions

- Status: accepted for B-02's file contract; runtime resolution follows in B-03.
- Date: 2026-12-21

## Context

Learning events will refer to Git-managed question IDs. File paths, role profiles,
and titles can change without changing the question a person studied. Combining
questions must not destroy or silently reinterpret historical learning state.

## Decision

Use globally unique, immutable question IDs independent of paths. Role profiles
reference shared taxonomy instead of duplicating cards. Increment
`content_revision` for substantive changes within the same question; allocate a
new ID for a major change of meaning. Retain retired cards as `archived`.

Store duplicate-merge redirects as explicit `{from_id, to_id}` records in
`content/aliases.yaml`. The list representation lets schemas detect repeated
source IDs instead of silently overwriting a mapping entry. Many old IDs can map
to one survivor; sources must be archived, targets published and canonical.
Disallow chains, self-targets and cycles. Archive without an alias when there is
no equivalent replacement. Never recycle IDs.

Aliases resolve future lookups; they do not rewrite immutable historical events
or automatically combine FSRS states. A future progress migration must explicitly
address conflicting states and preserve events. No SQL migrations are needed now.

## Consequences

Moves and edits preserve history; archived files retain an audit trail. Additional
editorial care is required to distinguish a duplicate merge from a new concept.
B-02 validates record shapes and local uniqueness. B-03 must validate cross-file
identity/reference invariants; later review/statistics tasks apply them to state.
See [the content format](../content-format.md) for exact rules.
