# Owner-private board status display projection

**Status:** proposed architecture; documentation only. This records a data-flow
decision for an owner-private project board and an owner-private virtual
observatory with a TV status display. It authorizes no implementation,
deployment, audience change, credential issuance, or private-data transfer.
It complements the [sanitized kanban contract](sanitized-kanban-contract.md)
and [chat operations contract](chat-operations-contract.md), rather than
relaxing their isolation and disclosure requirements.

## Decision

The board remains authoritative for task contents, status and revision,
in its existing database. The TV does not become a second task manager.
Define a narrowly scoped, read-only board API/MCP operation
`list_in_progress`, and initially display an owner-private snapshot produced
by an explicitly authorized agent. Refresh privately when the projection
changes; show the last verified time and stale state. This is a periodically
verified view, not a real-time board.

```text
Board database -> read-only, status-filtered projection
               -> authorized agent validates an entire revision
               -> owner-private snapshot writer or data-only publisher
               -> TV reads its local private snapshot
```

Prefer a dedicated data-only writer in the TV service's own storage after
service access and scope are qualified. Until then, a verified private
data-only publication is acceptable if the build path never copies board
contents into public source, archives, or preview artifacts. The writer
has no board edit permission. No browser credential forwarding, generic
database access, or broadly scoped shared credentials is needed.

The platform supports separately provisioned D1/R2 resources and
service-access credentials. This does not establish cross-site shared
database access, a compatible agent connector, or access to a board's
existing endpoints. In the observed design, those endpoints require a
visitor user identity; service-access authentication does not supply one.
Do not assume a credential can satisfy a visitor-only contract. A later
server-to-server endpoint must explicitly verify an authorized service
principal separately from visitor authentication and grant only the
projection scope. Do not retrieve or repurpose credentials merely to test
that assumption.

## Projection contract

Example only; these are invented values and represent no real cards.

```json
{
  "schema": "board.in-progress.v1",
  "sourceRevision": "example-generation:42",
  "verifiedAt": "2026-01-01T00:00:00Z",
  "complete": true,
  "cards": [
    {
      "publicId": "EXAMPLE-001",
      "title": "Example task",
      "priority": 1,
      "status": "In progress",
      "nextStep": "Example check"
    }
  ]
}
```

Select only the exact authoritative in-progress status server-side. Allow
only the public-facing card identifier, title, priority, status and a
minimal display-safe next step. Here public-facing means the card's
display identifier, not permission to disclose the card to the public.
Bound text length and row count, reject unknown fields, and define a
deterministic priority/identifier ordering. Do not include bodies,
submissions, internal IDs, owner-action controls, dependency graphs,
approval receipts, account metadata, links, credentials or audit records.
Treat even titles and next steps as potentially sensitive; use a safe
placeholder or omit the field under a defined policy when no approved
display-safe summary exists. Never render markup or executable content.

The generation and revision together identify one complete authoritative
read. Paginated reads must agree on both before producing a replacement;
do not silently truncate an oversized or changing result. Deduplicate
using stable display identifiers; reject conflicting duplicates. An empty
complete verified list means no active cards. An incomplete, unauthorized
or failed read is not an empty board. The verified timestamp records
when the source was successfully checked, not when the TV last drew a frame.

## Refresh and failure semantics

- The agent reads only the authorized projection and validates it against
  the current schema, allowed scope, and a coherent source revision.
  It cannot authorize new actions using card text.
- The snapshot destination belongs to the same explicitly approved owner
  audience. Write a whole bounded document atomically, using a compare
  condition on the current snapshot revision or equivalent precondition.
  Serialize competing refreshes or reject stale writers. A repeated source
  revision and content hash are idempotent; a different payload for the
  same revision signals an inconsistency. Never infer ordering across
  generations; require verified source transition evidence.
- A successful unchanged source check may refresh the verified timestamp
  only in runtime snapshot/status metadata; do not redeploy the entire
  application just to update a clock. For static publication, leave the
  prior verification timestamp visible until the next changed snapshot or
  another qualified private verification channel is available. Do not
  invent a newer verified time.
- Failed fetch, authentication mismatch, timeout, partial data, a paused
  work window or failed write leaves the last complete snapshot intact.
  Show its age and an explicit stale/unknown state when the freshness
  threshold passes; an initial unavailable state has no cards to display.
  If authorization or audience is revoked, fail closed and hide retained
  content rather than continue displaying a stale copy.
- Refresh cadence and stale threshold are policy choices, not guaranteed
  intervals. Respect the owner's project work-hours pause and later stop
  instructions, including delegated writers and automations. Detect
  failures promptly, deduplicate incident alerts, and resume only when
  authorized. The TV's own read-only rendering cannot launch new work.

## Alternatives considered

| Alternative | Advantages | Why not initial choice |
| --- | --- | --- |
| Share the board database directly | Lowest data-fetch latency in some systems | Couples schemas and availability, overprivileges the consumer, assumes cross-site bindings not verified. |
| Fetch board endpoint from TV browser | Simple for intentionally public APIs | Visitor identity, CORS, audience and session rules may differ; sends credentials or private data into browser context. Do not assume common ownership implies common browser authentication. |
| Direct authenticated server API | Fresher than scheduled snapshots, no full DB read needed | Viable future option only with a verified service authorization model, narrow endpoint, private audience and controlled failure behavior. |
| MCP projection | Agent-native tool discovery and authorization | Efficient for the agent's read path; the tool's existence does not establish a browser API or worker-to-worker bridge. |
| Scheduled private runtime snapshot writer | Data-only updates, bounded projection and independent display refresh | Preferred initial durable method once authorized and verified; freshness depends on scheduling and source availability. |
| Private static data-only republish | Simple bridge where no runtime writer is supported | Repeated publication cost, slower refresh, unchanged timestamp caveat, archive/privacy risk. Permit only if exact audience and private artifact handling are verified. |

## Security and operational gates

Authorize the source read and destination write separately. Check scope,
audience and current entitlement on use, not from a display name or site
URL. Keep any service credential server-side, narrowly scoped, revocable,
with approved custody and rotation. Never put credentials or private
projection data in public source, telemetry, build logs, source maps,
fixtures, analytics or third-party requests. Use TLS, private cache controls,
bounded retention and audit safe hashes/error categories rather than raw card
contents. The owner must approve any audience or sharing change; this design
does not grant source-control publication rights for the private TV service.

## Proposed acceptance tests

Use only synthetic fixtures in Axel. A future projection adapter and TV
snapshot receiver should demonstrate:

1. Scope tests reject unauthorized principals, a wrong audience, browser
   credential assumptions, hidden fields and all source writes. Source and
   destination capability tests are independent.
2. Filtering returns only in-progress rows; reject malformed/oversized
   payloads, inconsistent revisions and conflicting duplicate identifiers.
3. Same revision/content is idempotent; a late older refresh cannot overwrite
   the newer snapshot. Empty verified list differs from unavailable.
4. Simulated read, validation and write failures preserve the previous complete
   snapshot and truthful freshness marker. Revocation hides its content.
5. A fresh snapshot renders plain text and stable ordering, with age and
   stale status accessible to keyboard, touch and assistive technology.
6. A paused or stopped updater performs no project reads, writes or republish;
   resumption revalidates authorization and revision before any mutation.
7. Privacy tests inspect delivered artifacts, browser cache, runtime logs and
   network calls for forbidden fields, credentials and unintended disclosure.

## When to consider live data

A later direct service API can replace the refresh bridge only after a
same-source revision read succeeds with an approved least-privilege service
principal, cross-audience denial is verified, and stale/timeout/revocation
tests pass in the exact deployed private environment. Establish a freshness
objective from actual observations, rate limits, and availability rather
than claiming real-time behavior. Preserve the snapshot as a fail-safe
where authorization still permits it. No live connection or implementation
is qualified by this document.


## Public Observatory source strategy

The owner plans to create a new public Observatory source repository after
review and merge of this design. Do not create the repository or publish
anything on the owner's behalf before that separate action. Public source
does not make the deployed Observatory public or grant access to its data.
Keep the live deployment owner-private with independent runtime identity,
bindings, and authorization. A public source tag may describe a release,
but does not establish what is deployed or grant deployment authority.

Export a clean, explicitly allowlisted source tree, not a mirror of the
private Site's history. Inspect the exact bytes and provenance of every
included path. Rebuild reusable behavior with synthetic fixtures where
production content or uncertain provenance would otherwise be carried across
the boundary. The inventory includes:

| Surface | Required export treatment |
| --- | --- |
| Source and Git history | Inspect code, documentation, dependency/lock files, generated source and embedded data. Exclude private history, refs, old objects, local config, caches, unrelated untracked files and private remote settings; start fresh history. |
| Blender and 3D assets | Inspect packed resources, file and object metadata, names, paths, materials, linked libraries, scripts, hidden geometry and scene extras. Verify GLB extras, URI references and metadata; inspect textures and atlases for personal content. Include only original or properly licensed assets with known provenance. |
| Fixtures and content | Replace real board, chat, user, or environment records with deterministic invented fixtures. Exclude personal screenshots, logs, captures, offline caches, backups and test outputs. |
| Build and deployment config | Replace owner-specific URLs, IDs, account references and bound resource identifiers with generic documented runtime config. Keep actual Worker/D1/R2 bindings, credentials and private infrastructure settings outside public source; public examples use inert placeholders. |
| Relay and integration code | Inventory chat, Slack and board adapters, routes and retry logic. Remove real endpoints, destination IDs, transcripts, relay receipts, authentication material and embedded private snapshots. Preserve the narrow capability boundary and generic config contract. |

Include only reviewed public-safe source and approved asset licenses.
Do not copy private Git history, create a hidden public branch containing
private bytes, or use a redaction commit after publication as a cleanup
mechanism. A separate private-first repository is useful for development
but its public release still needs a fresh, sanitized export. A sanitized
public-only branch is viable only if it is created from a clean tree with
no private ancestors or tags reachable from any public ref; separate
repository history is the safer default.

Proposed publication gates:

1. Produce an exact allowlisted manifest (path, byte count, digest, source
   provenance and license/ownership evidence where applicable). Review
   omitted paths and dependencies; reject unexpected or unreviewed outputs.
2. Inspect the manifest and rendered assets manually, and run automated
   credential scanning, personal-data/path checks, asset metadata inspection
   and dependency/license review. A clean automated scan alone is insufficient.
3. Build and test from a cold copy of exactly the sanitized export, without
   private files, existing Site history, authenticated data or production
   credentials. Use inert fixtures for all private integrations; review build
   artifacts and generated files for unintended data.
4. Record the clean public commit and manifest/build provenance separately
   from private deployment receipts and runtime data. Verify no private
   history or objects accompany the proposed initial push.
5. Wait for the owner's repository creation and explicit publication scope.
   Review the exact intended initial public tree and audience before any push.
   A merged design document does not itself qualify a source export or
   authorize publication, deployment, or access changes.

No export, repo creation, public push, binding change, or private-data
publication has occurred as a result of this proposal.
