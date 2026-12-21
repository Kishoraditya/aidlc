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
4. Labels: `good first issue`, `help wanted`, `test-report`, `bug`, `enhancement`, `docs`, `adapter`, `backlog`.
5. Branch protection on `main`: pull request required, one review. Require the `ci` check only once the automatic
   CI triggers are back on ([CI](ci.md)); while CI runs by hand, a required check blocks every merge.
6. Code-of-conduct contact in `CODE_OF_CONDUCT.md` (until then reports go through GitHub, as that file says).
7. Run the full CI matrix by hand once (standard runners are free on public repositories).
8. Tag the release ([releasing](releasing.md)).
