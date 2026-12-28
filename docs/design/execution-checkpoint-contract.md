# Durable execution checkpoint and normal-reattachment canary

Status: bounded evidence design and offline synthetic qualification. There is
no runtime recovery orchestrator, automatic storage, deployment, branch
publication, or retry authority in this change. The pure functions in
`axel/execution_checkpoint.py` validate observations supplied by a trusted
caller; they do not establish their provenance or grant access.

The [December 23 workspace loss](../../outages/2026-12-23-cloud-executor-workspace-loss.md)
and [December 25 continuity regression](../../outages/2026-12-25-cloud-executor-workspace-continuity.md)
show that a successful attachment and a visible remote commit do not establish
that a previous local workspace survived. Subsequent recurrence belongs to its
own incident record, not to this qualification. Preserve each recovery and
approval decision separately.

## Four independent gates

1. **Authorized scope and durable bytes:** record the repository, full logical
   base and candidate refs, exact base/head/tree, index tree, separate cached
   and worktree binary patch digests, explicit validation plan, and reviewed
   input artifact inventory (names, sizes and SHA-256s). A Git bundle retains
   reachable committed objects, not the index, unstaged edits, untracked
   fixtures, LFS bytes, hooks or generated dependencies. Review the selected
   reachable object history and each explicit artifact before capture; never
   archive an entire workspace, credentials, ignored private files, arbitrary
   caches or unrelated repositories. The initial envelope is bounded to 64
   artifacts/64 MiB, SHA-1 Git identities and SHA-256 artifact digests; larger
   candidates or other Git object formats need a separately reviewed transport
   design. Do not split or silently omit prerequisites.
2. **Independent cold reconstruction:** an already authorized recipient in a
   separate empty directory/object cache verifies every exact payload against
   the manifest. Reject unexpected, missing, duplicate, colliding, unsafe or
   changed paths, missing storage or unverifiable recipient scope. Verify the
   archive/version from the authorized durable store independently of the
   origin. Then verify a full bundle against a genuinely cold repository,
   restore the exact checked-out candidate and index/worktree patches with
   explicit allowlisted writes, and restore declared inputs. Check refs,
   reachability, complete Git tree and exact observed patches. A thin bundle
   that happens to verify on its warm author checkout is not a cold restore.
   Never follow symlinks or arbitrary extraction paths. An observed byte match
   is not a verified Git reconstruction. The policy module compares byte
   envelopes; the actual caller must establish receiver identity and perform
   safe Git and filesystem operations under existing authorization.
3. **New validation observation:** the checkpoint may be recoverable while
   tests are pending. Execute the declared pinned command from the independently
   restored candidate, verify observed source and declared input bytes before
   and after, bind exact exit code and result digest to manifest and plan.
   Never inherit a green verdict because of a matching Git tree if a fixture,
   LFS object, unstaged edit or hook mutation differs. Store actual validation
   output separately; the digest is not itself proof of command execution.
   Release/review evidence, remote-base/ref reconciliation, permission and
   working-hours gates remain independently required for any publication; this
   design does not authorize any operation.
4. **Actual normal reattachment:** in an authorized disposable workspace,
   record a cryptographically random nonsensitive marker digest, exact source
   identity, expected opaque environment identity (digest rather than public
   identifier), manifest/version and UTC. On a naturally occurring later
   attachment/reconnect, compare the actual environment, marker and exact
   source and independently read the durable artifact. If marker or data is
   absent, stop advancing local evidence, report one scoped interruption using
   a stable trusted interruption ID across affected tasks, and reconstruct
   separately where authorized. A healthy attach alone is insufficient;
   durable fallback success does not prove the original workspace survived.
   No deliberate workspace wipe, forced disconnect, credential mutation,
   permission bypass or replay of a denied action is permitted. A synthetic
   missing-marker fixture is not a real outage or normal attach receipt.

## Editable assets

For a project that tracks a Blender asset with Git LFS, a Git pointer and
viewable GLB are not the editable source. Declare the exact pointer's
SHA-256 OID and byte size, and actual editable bytes plus any required
relative resources. Verify the pointer against those bytes rather than a
warm LFS cache. Missing .blend or texture bytes must invalidate the asset
checkpoint even if a runtime model renders. The cold recipient should open
the actual editable file using the pinned Blender/exporter with automatic
script execution disabled, validate anchors, dimensions, materials and a
known resource, and export again. Compare GLB bytes only when determinism has
actually been established; otherwise retain semantic comparison results.
The offline tests below use synthetic pointer/resource bytes to exercise the
negative policy; they are not World asset or GitHub LFS transport proof.
A separate actual editable scene round-trip canary can qualify this path
without accessing real user art, credentials or a live GitHub endpoint.

## Qualification and limitations

`tests/test_execution_checkpoint.py` creates disposable synthetic repositories,
with a declared test plan and fixture, and performs actual full-bundle Git
clone and independent clean/dirty index/worktree replay (no alternates).
The dirty case includes separate staged and unstaged bytes for the same
tracked binary asset, checking both actual Git binary patches and the exact
restored index and worktree bytes. Both branch refs are validated using a
conservative ASCII subset of Git branch-name rules; tests compare valid and
invalid examples with Git itself.
The restored test executes; post-test fixture mutation or a tracked hook
mutation invalidates the observed evidence. A thin-bundle warm verification
passes but a genuinely cold verification and clone fail. Other named
negative controls exercise invalid receiver authorization, mismatched payload,
missing declared .blend and relative texture, malformed pointers/identities,
missing or changed marker, different environment, changed source, and
same-interruption deduplication across tasks.

The observations are scoped to the synthetic checkout and actual tested
arguments. They do not prove that the prior workspace was recovered, that
ordinary cloud jobs cannot lose data, that a specific external store has
adequate quota, or that any automation is enabled. A real normal attach
canary and cold durable-store readback have their own operator evidence
receipts, separate from this repository's repeatable tests. Record their
actual outcomes, not intended outcomes, before claiming the remediation
gate is complete.

### Observed disposable-cloud canary (December 28 UTC)

A separate, actual synthetic checkpoint was saved to an authorized durable
store and independently read back into a new empty receiver. The exact ZIP
SHA-256 was
`5bee2732e5ce52e5b9f738a8c6adec943d6f2f8502e310cc3be38e66357cf7b9`
(manifest `67de40090024d69b541a41fe7d1d83e2127e2b4b0403dced3221d07f8c4b712a`).
The receiver had no Git object alternates, restored both staged and unstaged
changes, executed the declared synthetic validation and verified unchanged
source and input bytes afterward. Blender 4.3.2 cold-opened the hydrated
synthetic LFS-pointer-backed cube and a declared relative texture, verified
dimensions, anchor, material and texture, and produced byte-identical GLB
output. Omitting the editable or texture bytes failed the manifest check;
attempting the actual Blender export without the relative texture failed
before output. This is not a remote GitHub LFS upload receipt.

A normal same-cloud online-to-attached selection at 00:54 UTC independently
rechecked the original random nonsensitive marker (created at 00:52 UTC),
source, matching opaque environment digest and durable artifact bytes.
Continuity was therefore observed for that one actual attachment,
without inducing a disconnect, destructive reset or outage. There is no
claim of recovery of an earlier vanished workspace, a platform-wide fix,
or continuity across a future transport interruption. Exact operator
receipts and synthetic artifact bytes remain separately retained in the
authorized store; this public document includes no private storage location,
credentials or real user workspace contents.
