# Governance

**Bottom line:** aidlc is maintained by its founder, [@Kishoraditya](https://github.com/Kishoraditya), and decisions
are made in public: issues, pull requests and Discussions on this repository. As regular contributors appear, they
can become maintainers.

## Roles

| Role | Who | Can |
|---|---|---|
| Contributor | anyone | open issues, Discussions and pull requests; review others' work |
| Maintainer | listed in [.github/CODEOWNERS](.github/CODEOWNERS) | merge pull requests, triage, cut releases |
| Lead maintainer | @Kishoraditya | final say on scope, the constitution and governance |

## How decisions are made

- **Day-to-day changes:** a maintainer reviews and merges a pull request that meets [CONTRIBUTING.md](CONTRIBUTING.md).
- **Larger changes** (a backlog task of size L, a new command family, a change to the trust model): open an issue
  first. The design is agreed there before code is written.
- **Changes to the [constitution](aidlc-kit/.aidlc/CONSTITUTION.md)** or to anything that decides who may approve:
  an ADR in `docs/design/DECISIONS.md`, at least 7 days open for comment, and the lead maintainer's approval.

## Becoming a maintainer

Contributors with several merged pull requests and good reviews of others' work may be invited. Maintainers who are
inactive for six months move to emeritus and can come back on request.

## Code of conduct

Everyone follows the [code of conduct](CODE_OF_CONDUCT.md).
