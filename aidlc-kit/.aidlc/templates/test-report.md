# Test Report: TASK-0000

**Commit:** `<sha>` · **Date:** YYYY-MM-DD · **Agent:** <name> · **Result:** ✅ PASS / ❌ FAIL

## 1. Scenarios → acceptance criteria
| AC | Scenario | Type (happy/edge/failure/abuse) | Test | Result |
|----|----------|------|------|--------|
| AC-1 | … | happy | `tests/…::test_…` | ✅ |

## 2. Correctness
```
$ make test
<paste summary line(s): N passed, 0 failed, M skipped (reason)>
```

## 3. Static checks
| Check | Command | Result |
|---|---|---|
| Lint | `make lint` | ✅ |
| Types | `make typecheck` | ✅ |

## 4. Security
| Check | Result |
|---|---|
| Secret scan (gitleaks) | ✅ 0 findings |
| SAST | ✅ 0 high/critical |
| Dependency audit | ✅ |
| AuthZ tests (if applicable) | n/a |

## 5. Sanity (real behaviour)
<curl output / CLI run / screenshot path showing the feature working>

## 6. Coverage
Changed lines: __% · Overall: __% (Δ __)

## 7. Not tested / known gaps (be honest)
- …
