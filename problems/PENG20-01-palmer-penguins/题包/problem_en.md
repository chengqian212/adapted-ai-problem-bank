## Penguin Body Measurements: A Three-Species Classification Exercise

### Problem Description

Dr. Kristen Gorman and the Palmer Station Long Term Ecological Research program collected and released penguin measurements in Antarctica. This introductory exercise uses those public historical observations to learn species classification. It is intended for commercial courses and historical practice, not selection with secret answers; the original labels are public.

### Dataset

Two of the 344 source observations have all four measurements missing and are excluded. The remaining 342 observations are randomly split, stratified by species, into three disjoint partitions:

| Partition | Target share | Rows | Actual share | File |
|---|---:|---:|---:|---|
| Training | 90% | 308 | 90.0585% | `train/train.csv`, includes species |
| A board | 5% | 17 | 4.9708% | `test/val.csv`, no species |
| B board | 5% | 17 | 4.9708% | `test/test.csv`, no species |

Five percent of 342 is 17.1; largest-remainder rounding gives 308/17/17. A and B contain different records and are scored independently. Neither score is a mirror of the other.

| Field | Meaning | Unit or values |
|---|---|---|
| `sample_id` | ID for aligning predictions; not a feature | String |
| `bill_length_mm` | Bill length | Millimeters |
| `bill_depth_mm` | Bill depth | Millimeters |
| `flipper_length_mm` | Flipper length | Millimeters |
| `body_mass_g` | Body mass | Grams |
| `species` | Training label | `Adelie`, `Chinstrap`, `Gentoo` |

All four input measurements are complete. Island, sex, year and original row numbers are excluded. Bill length and depth describe two bill dimensions; flipper length measures the penguin's modified wing. Individuals within a species can differ in size.

`test/sample_submission_val.csv` and `test/sample_submission_test.csv` each contain 17 example predictions, all set to Adelie. They illustrate format, not correct answers. Find training data under the competition page's Dataset tab; evaluation supplies the test inputs. Sources and original observation citations are included in `provenance/SOURCES.md`.

### Mission

Predict a species for every record on both boards. Learn from the 308 training records. Five-fold stratified cross-validation within training is recommended: train on four folds and validate on the remaining fold, rotating through all five. Fit preprocessing such as standardization only on each fold's training portion.

A provides progress feedback and B provides final evaluation; the event rules determine visibility. The reference solution selects parameters using training-only cross-validation, without A/B labels.

### Submission

Upload `submission.ipynb`. It must create `submission.zip` in the working directory, containing exactly two regular files at its root:

| File | Board | Rows | Exact header |
|---|---|---:|---|
| `submission_val.csv` | A | 17 | `sample_id,species` |
| `submission_test.csv` | B | 17 | `sample_id,species` |

Each file must cover its own board's IDs exactly once; row order is unrestricted. Missing, repeated, extra or cross-board IDs invalidate the submission. Empty labels, probabilities and other species names are invalid. Labels are case-sensitive. CSVs must be UTF-8; the ZIP limit is 128 KiB and each uncompressed CSV limit is 64 KiB. Only stored or deflate compression is accepted; directories, encrypted files and extra members are rejected.

A-board format example, with illustrative labels:

```csv
sample_id,species
val_0001,Adelie
val_0002,Chinstrap
```

B uses `test_` IDs with the same header. See the Baseline tab for data loading and packaging instructions.

### Score

Each board independently uses macro F1 across the three fixed species, between 0 and 1; higher is better and ties remain tied. Scores are not pooled, weighted together or mirrored.

For a species, TP counts correctly predicted members, FP counts other species predicted as this species, and FN counts members predicted as another species:

`F1 = 2 * TP / (2 * TP + FP + FN)`

A zero denominator gives zero. `MacroF1 = (F1_Adelie + F1_Chinstrap + F1_Gentoo) / 3`.

With one observation of each species, always predicting Adelie gives its F1 as 0.5 and the other two as zero, for macro F1 approximately 0.1667. Equal weighting prevents the largest class dominating the metric.

If either board has invalid format or IDs, the entire submission is invalid with a clear reason; no rows are silently repaired or dropped. Each board has only 17 records: one changed prediction alters its diagnostic accuracy by about 5.88 percentage points, while macro F1 depends on affected classes. Small score differences do not establish stable differences in ability.
