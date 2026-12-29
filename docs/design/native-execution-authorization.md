# Native dependency validation after an authorization interruption

The December 23 [cloud execution interruption](../../outages/2026-12-23-cloud-execution-authorization.md)
described two incomplete native Python installations, not lost GitHub
authentication or a browser acquisition failure. An authorization-changed
diagnostic is not a policy refusal, and it never permits retrying through
another path. Neither a successful JavaScript check nor a healthy GitHub
connector qualifies native validation.

This is a scoped acceptance extension to the
[durable execution checkpoint](execution-checkpoint-contract.md). It is
not an execution adapter, approval mechanism, retry scheduler or alert service.
Do not reauthorize a session, change privileges, deliberately induce an
interruption, or bypass a denied operation to run this test.

## Evidence projection

Record the exact repository source, command plan, currently eligible scope
and environment, then reconcile the final process status and output for
each required stage:

1. fresh isolated Python environment and pip bootstrap;
2. native dependency installation, including the repository's pinned source
   native library;
3. repository's installed-dependency validation;
4. load the installed native library at its exact pinned version.

These stage names form an explicit acceptance inventory; they are not a
universal replacement for other repositories' validation plans. Observe
start/end timestamps, actual process start (true, false, or unknown),
actual exit status (unknown when unavailable), bounded sanitized log
identity (size and SHA-256), and whether collection reached EOF. A missing
or truncated log is not complete, even if its partial bytes can be hashed.
Retain the raw result only in authorized storage when appropriate; public
records use sanitized categories and hashes, never an environment dump.

The historical error is recognized exactly as the reported
authorization-changed category. Unrecognized diagnostics are not treated
as proof of the same incident. An observed never-started process with no
progress is distinguished from observed partial execution; absent process
observations remain unverified. The diagnostic's claim that the action
did not run is insufficient to discard earlier verified partial progress.

A completed scoped validation needs ordered, nonoverlapping stages,
the same trusted attempt and command-plan digests for every stage,
actual zero exits, exact nonempty complete logs, and the aggregate stage
receipt digest bound to the existing checkpoint validation result. It also
needs the independently verified checkpoint and unchanged exact source,
inputs and plan; a trusted caller establishes that the current execution
scope was eligible. None of these evidence fields grant authority. No
independent result from JavaScript, browser or GitHub access upgrades the
native gate.

Alert keys reuse the checkpoint's trusted environment/interruption identity:
one key across reports from multiple tasks affected by the same incident.
The eventual alert service must atomically claim a key before sending; the
pure helper does not persist or send notifications. Different incident
identities remain distinct. Policy denial and unrelated failures are never
converted into authorization-change notifications. There is no automatic
retry or inference of a platform-wide recovery.

## Repeatable acceptance fixtures

`tests/test_native_execution_evidence.py` exercises the exact historical
diagnostic, before-start, partial setup and unknown process status, missing
and truncated logs, a different log with the same size, mismatched final
receipt, mixed attempts, false/unknown exit, incorrect ordering and separate JavaScript
success. A complete independent checkpoint result with all exact native
stage observations qualifies the scoped acceptance gate. Two reports
sharing one trusted interruption identity propose only one alert key.
The fixtures are synthetic and offline; none changes live authorization
or invokes a real package installation.

## Observed native validation canary (December 28 UTC)

A separate actual cloud canary used a fresh disposable checkout of
[token.place](https://github.com/futuroptimist/token.place/tree/9259553c73555a43d180a22baa1da29ba381a7b9),
commit `9259553c73555a43d180a22baa1da29ba381a7b9`,
tree `e5733cdc0e40d228cc8eb66b57122becf89ac948`, CPython 3.12.16,
Linux x86_64. The tracked requirements SHA-256 was
`a9406dcf4536d58789f839f7ef289ac08d41894511a21841fd60969168b016cf`.
The eligible native command was the repository's
`scripts/ci_llama_wheel.py install` in a fresh virtualenv, empty expected
cache key and no restore/save. Its unchanged ordinary fallback installs
`requirements.txt` with `--no-cache-dir --no-binary=llama-cpp-python`.
The CPU portability setting was `CMAKE_ARGS=-DGGML_NATIVE=OFF` with two
parallel compilation jobs; no GPU or production workload was run.

| UTC | Observed stage | Status |
| --- | --- | --- |
| 01:07:22–01:07:36 | pip bootstrap | exit 0 |
| 01:07:37–01:10:08 | native install | exit 1 |
| not reached | installed-dependency validation | unverified |
| not reached | actual native import | unverified |

The process completed the earlier interrupted build-dependency setup and
actually entered native wheel building, without the historical
authorization-changed diagnostic. CMake 4.5.2 instead reported the
compiler specified by `CC` (`clang`) was unavailable, then failed
configuration with no C/C++ compiler set. The native install log was
33,337 bytes, SHA-256
`49d663ece9cf51252c575e097c2a58dca77585bfed76d3887cb0904208d94d5b`.
The complete exit 1 is a distinct build configuration failure, not lost
authorization, and does not qualify recovery.

A separately bounded retry uses the same exact source and pins, a new
virtualenv and the already-installed GCC/G++ 14.2.0. This is consistent
with the repository's documented CXX setting and its native-wheel
builder's explicit GCC/G++ selection. No host alteration, forced
authorization change or alternate network mechanism was used.

| UTC | Observed second attempt stage | Status |
| --- | --- | --- |
| 01:11:21–01:11:22 | pip bootstrap | exit 0 |
| 01:11:22–01:17:59 | native install (GCC/G++) | exit 0 |
| 01:17:59–01:18:00 | installed-dependency validation | exit 0 |
| 01:18:00 | supplemental import from source checkout | exit 1 |
| 01:18:41 | corrected supplemental isolated import | exit 0 |

The actual installer built and installed the pinned native wheel rather
than using an existing wheel, and the repository validator printed
`All dependencies are compatible!` (pytest 8.4.2, pytest-playwright
0.7.1, Playwright 1.66.1). Their exact log receipts were respectively
33,233 bytes, SHA-256
`402158b7137051f4623645ad9c462e82bc9097a5d79f06fdf5e585656f2c53f6`,
and 444 bytes, SHA-256
`7cf973ac7e465fd75c3bee3359730feac2d6c10f8cd049ed1da26d0d65a2d406`.

The first supplemental import probe accidentally resolved the checkout's
similarly named local wrapper, so the requested package API was absent.
That probe exited 1 (138 bytes, log SHA-256
`8c6542a4b333eb4edba42a57df3d791251dcdcaa661e6b8a8c1accce0356e5dc`);
it was not relabeled as a success. Without any reinstall, an isolated
`python -I` import from the same virtualenv confirmed package provenance,
metadata and runtime version 0.3.32, the actual loaded ELF shared
library within the package, and a nonempty result from the C library's
`llama_print_system_info()` call. The corrected probe returned 0 and
its exact 110-byte log SHA-256 was
`efd20ca390d62cf4d234c7550c9c868ae0f73acc8993ec917c1a6722e5e8a4ec`.
The checkout was verified clean with unchanged commit and tree afterward.

**Outcome:** scoped cloud native dependency validation recovery was
observed in an ordinary currently eligible execution, with the old
authorization-change failure absent and an actual native shared library
loaded. This is an operator canary receipt, not a manufactured successful
execution of the synthetic checkpoint test; the supplemental probe
correction is recorded separately. It does not establish why the original
authorization changed, uninterrupted availability since December 23,
hardware-accelerated inference, browser acquisition, a passing complete
application suite, or future execution authority. No full-suite test,
production deployment, external account change, or new permission was
performed. Keep the original incident record and actual partial attempts
alongside this narrowly scoped recovery.
