## Penguin Body Measurements: A Three-Species Classification Exercise

### Problem Description

Researchers measure penguin bills, flippers, and body mass to compare body size across species. Palmer Penguins observations were collected and made available by Dr. Kristen Gorman and the Palmer Station Long Term Ecological Research program in Antarctica.

This exercise uses public historical data to teach classification. It is intended for course practice rather than selection using secret answers. The original labels are public. The learning goals are to train models, compare validation results, and investigate errors.

### Dataset

The source contains 344 observations. Two observations have all four body measurements missing and are excluded. The remaining 342 records are randomly split, stratified by species, into 273 training records and 69 test records. There is one test set, without separate A/B partitions.

| File | Rows | Contents |
|---|---:|---|
| `train/train.csv` | 273 | ID, four measurements, and species label |
| `test/test.csv` | 69 | ID and four measurements |
| `test/sample_submission.csv` | 69 | Format example with all predictions set to Adelie; not ground truth |

| Field | Meaning | Unit or values |
|---|---|---|
| `sample_id` | ID used to align predictions | String; not a measurement feature |
| `bill_length_mm` | Bill length | Millimeters |
| `bill_depth_mm` | Bill depth | Millimeters |
| `flipper_length_mm` | Flipper length | Millimeters |
| `body_mass_g` | Body mass | Grams |
| `species` | Species; provided for training only | `Adelie`, `Chinstrap`, `Gentoo` |

Bill length and depth describe two dimensions of the bill; flipper length measures the penguin's modified wing. Individuals of the same species can differ in size, so a single measurement need not determine species. All four input measurements are complete. Island, sex, year, and original row numbers are excluded.

Find training resources under the competition page's Dataset tab. Test inputs are supplied during evaluation without labels. Data sources and original observation citations appear in `provenance/SOURCES.md`.

### Mission

Predict one of the three species for every test record. Labels are case-sensitive and must match the training labels exactly.

Use only training labels to fit models and select parameters. Five-fold stratified cross-validation within the training set is recommended: divide training records into five approximately class-balanced folds, train on four and validate on the remaining one, rotating through all five folds. Fit preprocessing steps such as standardization separately on each fold's training portion.

### Submission

Submit `submission.ipynb`. When executed, it must create `submission.zip` in its working directory. See the competition page's Baseline tab for the runnable example and data-loading instructions.

The ZIP root must contain exactly one regular file, `submission.csv`, without directories or additional members. The UTF-8 CSV header and column order must be:

```csv
sample_id,species
test_0001,Adelie
test_0002,Chinstrap
```

These rows illustrate format, not correct answers. Include all 69 test IDs exactly once; row order is unrestricted. Missing, additional, or duplicate IDs invalidate the submission. Empty labels, probabilities, and unknown species are invalid. The ZIP limit is 128 KiB and the uncompressed CSV limit is 64 KiB. Only stored or deflate compression is accepted; encrypted or non-regular members are rejected.

### Score

The sole ranking metric is macro F1 across the three fixed species, between 0 and 1; higher is better. Compute F1 independently for each species, then take their equal-weight mean.

For a given species, TP counts correctly predicted members; FP counts other species incorrectly predicted as this species; FN counts members incorrectly predicted as other species.

`F1 = 2 * TP / (2 * TP + FP + FN)`

A zero denominator gives F1 of 0. The final score is:

`MacroF1 = (F1_Adelie + F1_Chinstrap + F1_Gentoo) / 3`

For example, with one record of each species, predicting Adelie for all three gives Adelie F1 of 0.5 and F1 of 0 for each other species: macro F1 is approximately 0.1667. Equal class weighting discourages always predicting the most frequent species.

Invalid format or IDs produce an invalid submission with a clear reason; no rows or labels are repaired automatically. Ties remain tied. All 69 test records produce a single score. The test set is small, so small differences do not imply stable differences in ability.
