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
5. Check that the full `ci` matrix is green on `main` (it runs on every push to main), and run the `agent-flags`
   workflow by hand if its weekly run is old ([CI](ci.md)).
6. Update the README status box and "What is tested" table with what CI and test reports proved.
   If the `aidlc try` output changed, record the demo again (below).
7. `git tag vX.Y.Z && git push origin vX.Y.Z`: the `release` workflow builds a draft release for the tag; check it
   (zip, `SHA256SUMS`, file list), then publish.
8. Optional, recommended: sign the manifest (`ssh-keygen -Y sign`, see process 35) and attach the signature.

## Versioning

SemVer. A change to the state schema bumps the minor version and ships a migration (`./aidlc migrate`). Removing a
command or changing a gate's default is a major change.

## Recording the demo

The README shows `docs/assets/demo/aidlc-try.svg`, an animated recording of `./aidlc try --pause`
(`aidlc-try-refused.svg` is the short clip: the scope veto and the refused agent approval). The `.cast` files next to
them are the raw [asciinema](https://asciinema.org) recordings. Record again when the `try` output changes.

On Linux or macOS (or WSL on Windows), from `aidlc-kit/`:

```bash
pip install asciinema                      # 2.x
asciinema rec --cols 120 --rows 36 -i 4 -t "aidlc try --pause" -c "./aidlc try --pause" aidlc-try.cast
#   press Enter after each step, once you have read it
npx svg-term-cli --in aidlc-try.cast --out aidlc-try.svg --window --width 120 --height 36 --padding 12
```

On Windows without WSL, run `.\aidlc.cmd try --pause` in Windows Terminal at about 120 × 36 characters and record the
window with any screen recorder (Xbox Game Bar's Win+Alt+R, ShareX or OBS). Keep the window free of anything personal:
the sample repository lives in a temporary folder, but your prompt and terminal title show.
