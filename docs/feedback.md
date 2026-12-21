# Feedback

**Bottom line:** we want to hear what worked, what got in the way, and what you expected that did not happen.
Every channel below is read by the maintainer. Nothing is collected automatically: aidlc has no telemetry.

| You want to | Use | Notes |
|---|---|---|
| say how it went, in general | [Discussions → Feedback](https://github.com/Kishoraditya/aidlc/discussions) | paste `./aidlc feedback` output if you like |
| report a result from a test scenario | [Test report issue](https://github.com/Kishoraditya/aidlc/issues/new/choose) | scenarios in the [testing task list](contributing/testing-tasks.md) |
| report a bug | [Bug report issue](https://github.com/Kishoraditya/aidlc/issues/new/choose) | attach `./aidlc issue-report` output |
| ask for a feature | [Feature request issue](https://github.com/Kishoraditya/aidlc/issues/new/choose) | say the problem first, then the idea |
| report a security problem | private vulnerability report | see [SECURITY.md](../SECURITY.md); not a public issue |
| tell us a source in COMPARISON.md is wrong | an issue with the corrected source | we update the row and the date |

## What helps most

1. **A test report for scenarios S1 to S5** on your platform. Windows and macOS reports are the most needed.
2. **Your `./aidlc feedback` summary after two weeks**, with the three questions at the end answered.
3. **One sentence on what you expected**, when something surprised you.

## What `./aidlc feedback` contains

Counts and medians only: the kit version, Python and OS, which agent CLIs are on your `PATH`, the autonomy preset,
the number of tasks by risk class, median lead time, review wait and fix rounds, evaluation verdict counts and the
drift counts. No task titles, file paths, code, names or keys. It is written to `.aidlc.local/feedback-<date>.md`;
nothing is sent.

## Response times

- Issues and pull requests: a first reply within 3 days.
- Security reports: an acknowledgement within 3 days, a fix plan within 14 days (see SECURITY.md).
