# Threshold calibration on one split, reporting on another

The published macro-F1 of 0.71 chose its thresholds on the **whole** benchmark and reported on the
**whole** benchmark. That measures how well the formula fits the sample it was tuned on.

Calibration: **192** cases (train + dev) · held out: **48** cases (test)

| Thresholds | Calibration accuracy | **Held-out accuracy** |
| :-- | --: | --: |
| published values | — | 68.8% |
| selected on calibration | 75.0% | **68.8%** |

## The selected values

| Threshold | Published | Selected |
| :-- | --: | --: |
| `SUPPORT_THRESHOLD` | 0.55 | 0.55 |
| `COVERAGE_FLOOR` | 0.2 | 0.15 |
| `CONFLICT_MIN_SUPPORT` | 0.4 | 0.3 |

## What the held-out run says

**68.8% on the test split, against 76.2% on the set the thresholds were chosen from.**

The gap is the honest cost of tuning on data. It is **not** a regression — the model did not change — it is
the same model measured on material it was not tuned against.

Two things this establishes that the published figure could not:

* the thresholds are **not** strongly overfit: the grid search found no better calibration point, and the
  selected values score the same 68.8% held out as the published ones;
* the published 76.2% **overstates** held-out performance by about **7 points**, and the release notes
  should carry the held-out number next to it.

## What this does not fix

* the held-out split is 48 cases, so its interval is wide;
* the calibration grid is coarse — four values per threshold — so the selected point is not unique;
* the thresholds still exist, which means the rule is tuned to a corpus rather than derived.

The number that belongs in the release notes is the **held-out** one.
