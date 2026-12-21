# Releasing (maintainers)

**Bottom line:** bump `VERSION`, move `[Unreleased]` in the CHANGELOG under the new version with a date, regenerate
the manifest and the feature summaries, make CI green on all platforms, then push a tag `vX.Y.Z`. The release
workflow runs the self-test, checks the tag matches `VERSION`, builds the zip, checksums and file list, and opens a
**draft** release for you to read and publish.

## Checklist

1. `aidlc-kit/.aidlc/VERSION` → `X.Y.Z`.
2. `aidlc-kit/CHANGELOG.md`: `## [X.Y.Z] - YYYY-MM-DD`, with Added / Fixed / Not verified here.
3. In `aidlc-kit/`:
   ```bash
   ./aidlc self-test && ./aidlc bench && ./aidlc features --update-tracker
   ./aidlc kit manifest && ./aidlc kit verify-source .
   ./aidlc try --json
   ```
4. Regenerate the root `FEATURES.md` summary: `python3 scripts/gen_features_summary.py` (it reads the tracker tables
   in `aidlc-kit/FEATURES.md`; edit the "What makes aidlc different" table in the script by hand).
5. Run the `ci` workflow with the full matrix (Actions → ci → Run workflow) and the `agent-flags` workflow. All
   workflows are manual for now ([CI](ci.md)).
6. Update the README status box and "What is tested" table with what CI and test reports proved.
7. `git tag vX.Y.Z && git push origin vX.Y.Z`, then run the `release` workflow by hand on that tag (or turn its tag
   trigger back on, see [CI](ci.md)); check the draft release (zip, `SHA256SUMS`, file list), then publish.
8. Optional, recommended: sign the manifest (`ssh-keygen -Y sign`, see process 35) and attach the signature.

## Versioning

SemVer. A change to the state schema bumps the minor version and ships a migration (`./aidlc migrate`). Removing a
command or changing a gate's default is a major change.
