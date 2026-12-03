# DEADLOCK ’26 — Participant Execution Limits

One agent program controls both of your team's units.

**1,000 ms per agent per tick (both units combined).**

| Limit | C++20 | Python 3.12 |
| --- | --- | --- |
| Per scored tick, both units combined | 1,000 ms | 1,000 ms |
| Separate startup / READY deadline | 5,000 ms | 5,000 ms |
| Memory / address-space ceiling per agent | 1 GiB | 1 GiB |
| CPU ceiling per agent | 1 CPU equivalent | 1 CPU equivalent |
| Processes / threads per agent | 32 | 32 |
| Private writable temporary storage | 128 MiB | 128 MiB |

The tick deadline covers receiving the observation, computing both decisions,
and returning the complete correlated reply. Each unit does not receive a
separate deadline. Your program remains running across ticks; each new match
or retried attempt starts a fresh process. Python startup includes imports.

C++ compilation has a separate 300-second deadline, a 4 GiB memory ceiling,
one CPU equivalent, a 64-process/thread limit and 256 MiB temporary storage.
Compilation occurs before match startup.

## Source and protocol

- Submit one valid UTF-8 `.cpp` or `.py` source file, at most 1 MiB.
- Use C++20 or Python 3.12, the standard library and the supplied SDK files.
- External networking and runtime package installation are unavailable.
- Each reply must be one valid NDJSON message, at most 16 KiB.
- Return at most two unit actions, with no more than one action per unit.
- An empty action list is legal WAIT.
- Match agents run in an isolated Linux environment with bounded resources.
- Use ordinary SDK diagnostics rather than writing custom protocol output.

## Diagnostics

The SDK and launch tools keep ordinary stdout/stderr diagnostics separate from
protected NDJSON replies. C++ `std::cerr`, `std::cout`, `printf` and Python
`print()` can be used with the supplied SDK. Keep diagnostics modest: only the
first 64 KiB per agent process are retained; excess is drained and discarded.
This is a retention limit, not a separate per-tick output allowance or an
automatic failure threshold. Printing still consumes time and resources.
Arbitrary output on the protected protocol channel remains invalid.

## Action handling and failed attempts

Well-formed individual actions that fail game requirements become WAIT. For
example, an unaffordable SCAN or a Bulwark MOVE requesting two steps is handled
as an individual substitution. A legal MOVE may instead be blocked during
movement resolution; this is not a malformed reply. The local practice tool
reports these separately from optional official-starter strategy expectations.


A participant-caused build, startup or runtime failure, timeout, crash,
resource-limit failure or invalid protocol voids the whole attempt. The same
match and unchanged inputs may be attempted up to five times in total,
including the initial attempt. A void attempt contributes no partial result
and does not invent a forfeit for another team.

An organizer infrastructure failure is handled separately. It does not consume
the participant retry allowance or automatically establish that your source is
invalid. Unresolved failures require organizer review before judging resumes.

## Cutoff and source selection

The latest fully received upload before the announced cutoff is the stage's
source candidate. Validation may finish after the cutoff. A failed latest
candidate is not replaced with an earlier revision. After a source freeze,
no replacement or live editing is allowed for that stage.
