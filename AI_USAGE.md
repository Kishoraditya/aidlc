# AI usage policy

**Bottom line:** aidlc is MIT-licensed, and this policy doesn't change the licence. It sets out how we ask AI agents
and the people who run them to behave when they contribute to or use this repository. The licence grants the
rights; this file states our expectations, and maintainers enforce them for contributions.

## Contributing with AI

AI-assisted contributions are welcome on these terms:

1. **Disclose it.** Tick the "AI assistance" box in the pull request template, name the agent and model family, and
   add an `Assisted-by:` trailer to each commit.
2. **A human answers for it.** The person who opens the pull request has read the change and answers review
   questions. Pull requests opened by an unattended agent with no responsible human may be closed.
3. **Follow [AGENTS.md](AGENTS.md).** Small tasks, tests first, no weakened controls.
4. **No bulk or unsolicited changes.** Don't open many automated pull requests or issues at once. Ask in
   Discussions first.

## Agents that read or use this repository

We ask that agents and automated tools that read this repository:

- respect `AGENTS.md` when they act on it;
- don't present aidlc's code or docs as their own work, and keep the licence notice, as MIT requires;
- ask before running large-scale automated actions against the project (mass issues, pull requests or comments):
  open a Discussion in the "Feedback" category with what you plan to do.

These requests are not licence conditions. Anyone may use, copy, modify and distribute aidlc under the
[MIT licence](LICENSE).

## Why not put this in the licence?

Adding conditions to MIT, such as "AI agents must ask permission", would make it a custom licence. It would no
longer be an OSI-approved open-source licence, companies' legal teams would have to review it, and many package
registries and tools would treat aidlc as proprietary. A public repository also can't technically stop anyone, human
or machine, from reading it. So the licence stays standard MIT, and this policy covers what we can actually enforce:
contributions.
