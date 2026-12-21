# Repository settings and publishing (maintainers)

**Bottom line:** this is the public development repository. Community discussion, issues and pull requests happen
here. Keep secrets, private notes and anything about real client projects out of it: once pushed, a file stays in git
history even after it is deleted.

## Before anything is pushed

```bash
git grep -n -i -E "claude.ai/(chat|artifact)|BEGIN [A-Z ]*PRIVATE KEY" -- . ':!docs/maintainers/publishing.md'
cd aidlc-kit && ./aidlc scan secrets --all && ./aidlc scan pii --all
```

The PII scan reports two expected findings: the placeholder addresses in `aidlc-kit/CODE_OF_CONDUCT.md` and
`aidlc-kit/SECURITY.md`, which are templates that install into other projects.

If something private does get pushed, rotate any secret first, then follow GitHub's guide to removing sensitive data
(`git filter-repo`), force-push, and ask GitHub support to clear cached views.

## Repository settings checklist

1. Description and topics (`ai-agents`, `governance`, `sdlc`, `mcp`, `code-review`, `developer-tools`).
2. Security → private vulnerability reporting on (the code of conduct also uses it for reports).
3. Features → Discussions on, with a "Feedback" category; Issues on.
4. Labels: `good first issue`, `help wanted`, `test-report`, `bug`, `enhancement`, `docs`, `adapter`, `backlog`,
   `dependencies` (Dependabot).
5. Wiki on. It mirrors the docs: save its first page once, then the `wiki` workflow fills it on every docs change.
6. Branch protection on `main`: pull request required, one review; optionally require the `ci` and `codeql` checks
   ([CI](ci.md)).
7. Code-of-conduct contact in `CODE_OF_CONDUCT.md` (set 21 Dec 2026).
8. Check the full CI matrix is green on `main` (standard runners are free on public repositories).
9. Tag the release ([releasing](releasing.md)).
