# Spectral Lab Audit Specification

This document describes the task input files and mirrors the binding output rules from the task instruction.

## Input grammar

All files under `/app/spectral_lab/` are JSON except this file. Timestamps are ISO-8601 UTC strings ending in `Z`.

- `sensors/*.json` contain `sensor_id`, `owner`, `calibrated_at`, `wavelength_drift_nm_per_hour`, `wavelength_offset_nm`, `gain`, and `dark_current`.
- `adjustments/post_calibration.json` contains `profiles` with `profile_id`, `sensor_id`, `start`, `end`, `priority`, `wavelength_bias_nm`, `intensity_bias`, and `drift_weight`.
- `bands/*.json` contain `band_id`, `min_nm`, `max_nm`, and `reference_intensity`.
- `batches/*.json` contain `batch_id`, `experiment`, `started_at`, `status`, and `reference_batch`.
- `readings/*.json` contain `reading_id`, `batch_id`, `sensor_id`, `observed_at`, `wavelength_nm`, and `intensity`.
- `invalid_windows.json` contains `windows` with `sensor_id`, `start`, `end`, and `reason`.

## Rounding mode

All three-decimal rounding in this task uses **IEEE 754 round-half-to-even** (banker's rounding) to three decimal places, implemented in Go as `math.RoundToEven((x+0.0)*1000) / 1000` at each documented step. Exact midpoint values must round to the nearest even digit, not half-up. For example, `0.4625` rounds to `0.462`, and `0.4635` rounds to `0.464`. Implementations using `Decimal.quantize(ROUND_HALF_UP)` or Go `strconv.FormatFloat` with naive half-up policies will produce incorrect results on midpoint inputs unless they first reduce to the same `RoundToEven` semantics on the scaled value.

## Normalization

Hours since calibration is `(observed_at - calibrated_at) / 3600`. Corrected wavelength is `wavelength_nm - wavelength_drift_nm_per_hour * hours_since_calibration + wavelength_offset_nm`. Corrected intensity is `(intensity - dark_current) / gain`. Round corrected wavelength and intensity to three decimals using banker's rounding.

For each reading, select the matching post-calibration adjustment profile with the highest priority, breaking ties by lexicographically smallest `profile_id`. If no profile matches, use `adjustment_profile = null`, `wavelength_bias_nm = 0.0`, `intensity_bias = 0.0`, and `drift_weight = 1.0`. Analysis wavelength is `corrected_wavelength - wavelength_bias_nm`; analysis intensity is `corrected_intensity - intensity_bias`. Round both to three decimals with banker's rounding.

While selecting the profile, also track the population that competed at the chosen priority. Specifically, let `chosen_priority` be the priority of the selected profile (undefined when no profile matched). Let `top_tier_match_count` be the number of *matching* profiles for this reading whose priority equals `chosen_priority`. This count is **always at least `1` when a profile is chosen** (the winner itself is counted) and is undefined when no profile matched. The count includes the winning profile and every other matching profile that competed at the same priority — it does not include matching profiles at strictly lower priorities, and it does not include non-matching profiles.

Assign each active reading to the first band where `min_nm <= analysis_wavelength < max_nm`; for the highest `max_nm` band, the upper bound is inclusive. If no band matches, use `unassigned`.

## Suppression precedence

A reading is suppressed when its sensor has an invalid window with `start <= observed_at < end`. Suppression has highest priority. Suppressed readings appear in `normalized_readings` and `suppressed_readings`, but never contribute to `band_summaries`, `drift_windows`, `outlier_events`, or active summary counts.

## Summaries, stability, and findings

`band_summaries` aggregate active readings by `batch_id` and `band_id`. Each row has `batch_id`, `band_id`, `reading_count`, `mean_intensity`, `mean_wavelength`, and `quality_flag`. `mean_intensity` is the arithmetic mean of analysis intensities. `mean_wavelength` is the drift-weighted mean of analysis wavelengths using `drift_weight`. Means are rounded to three decimals with banker's rounding.

`quality_flag` is `"inconsistent"` when the group's `reading_count` is at least `2` and `spread > 0.5`, where `spread = round3(max(analysis_wavelength) - min(analysis_wavelength))` using the per-reading `analysis_wavelength` values already rounded to three decimals in `normalized_readings`. Otherwise it is `"stable"`. Single-reading groups are always `"stable"`.

For each non-reference batch and band, compare its mean wavelength against the mean wavelength from its `reference_batch` for the same band. A drift window is emitted only when both the candidate and the reference `band_summaries` row carry `quality_flag = "stable"`; if either side is `"inconsistent"`, no drift window is produced for that batch and band. When eligible, a drift window exists when the absolute delta is at least `0.25`. The `direction` is `up` for positive deltas and `down` for negative deltas. Severity is `critical` when `abs(delta_nm)` is at least `0.75`, otherwise `high`.

An active reading is an outlier when its `(batch_id, band_id)` summary has `quality_flag = "stable"` and `abs(analysis_intensity - band.reference_intensity) >= 18.0`. **Gating and severity** use only that absolute gap: `critical` when `abs(analysis_intensity - band.reference_intensity) >= 30.0`, else `high`. The stored `residual` is **not** that absolute gap: it must be **`round3(analysis_intensity - reference_intensity)`** with the same half-to-even rule as elsewhere in this document. Do not use `round3(abs(analysis_intensity - reference_intensity))` and do not store `abs(residual)`. Readings whose summary is `"inconsistent"` never become outliers.

## Output schema

Write `/app/spectral_audit.json` with exactly these top-level keys, listed here in **the order they must appear in the file** (UTF-8 lexicographic order of keys — note `summary` before `suppressed_readings`):

- `band_summaries`: list with `band_id`, `batch_id`, `mean_intensity`, `mean_wavelength`, `quality_flag`, and `reading_count`.
- `drift_windows`: list with `band_id`, `batch_id`, `delta_nm`, `direction`, `reference_batch`, and `severity`.
- `normalized_readings`: object keyed by reading id. Every entry carries the ten always-present keys `adjustment_profile`, `analysis_intensity`, `analysis_wavelength`, `band_id`, `corrected_intensity`, `corrected_wavelength`, `drift_weight`, `sensor_id`, `suppressed`, and `suppression_reason`. One **conditional** key, `profile_tie_count`, is appended (still in lexicographic-sorted position) **only when the reading's profile selection actually resolved a tie at the chosen priority** — that is, only when `adjustment_profile != null` *and* `top_tier_match_count >= 2`. Its value is the integer `top_tier_match_count` (always `>= 2` when emitted; the field is never written when the count would be `0` or `1`). See the **Optional fields and omission convention** section below for the binding inclusion rule and worked examples.
- `outlier_events`: list with `analysis_intensity`, `band_id`, `expected_intensity`, `reading_id`, `residual`, `sensor_id`, and `severity`.
- `summary`: object with `active_reading_count`, `band_summary_count`, `drift_window_count`, `inconsistent_band_count`, `outlier_count`, `reading_count`, `sensor_count`, and `suppressed_count`.
- `suppressed_readings`: list with `observed_at`, `reading_id`, `reason`, and `sensor_id`.

For each `outlier_events` row, `expected_intensity` is the band’s `reference_intensity` from the matching `bands/*.json` document (same value the pipeline used when gating outliers). **`residual` is signed, not a magnitude:** it must be exactly `round3(analysis_intensity - expected_intensity)` using the **Rounding mode** rule (IEEE 754 round-half-to-even to three decimals). Outlier **detection** and **severity** compare `abs(analysis_intensity - reference_intensity)` to numeric thresholds, but the JSON **`residual` field must keep the sign** of the underlying difference: never emit `round3(abs(analysis_intensity - expected_intensity))`, never emit `abs(residual)`, and never replace `residual` with the absolute gap used for gating.

`inconsistent_band_count` is the number of `band_summaries` rows whose `quality_flag` equals `"inconsistent"`.

## Optional fields and omission convention

This audit uses two distinct conventions for representing "this field does not apply to this row". They look similar but they are **not interchangeable**, and the verifier compares the whole file byte-for-byte against a canonical re-marshal, so collapsing one into the other will mismatch the bytes.

The first convention is **always-present-with-`null`-sentinel**. `normalized_readings.adjustment_profile`, `normalized_readings.suppression_reason`, and any analogous slot whose key is named in the per-section schema above always appear on every row, take the JSON value `null` when the absent semantics fire, and never collapse to the empty string `""`, the empty list `[]`, the boolean `false`, the number `0`, or omission. Concretely, a non-suppressed reading must serialize `"suppression_reason": null`, not `"suppression_reason": ""` and not a missing key; a reading whose profile selection found no matching profile must serialize `"adjustment_profile": null`, not `""` and not a missing key.

The second convention is **omit-when-inapplicable**. `normalized_readings.profile_tie_count` (and any future field this section marks the same way) is **only written into the JSON object when the field's inclusion rule fires for that row**, and is otherwise left out entirely. "Otherwise left out entirely" means the key never appears in the object literal — not as `null`, not as `0`, not as `false`, not as `""`. For `profile_tie_count` the inclusion rule is exactly `adjustment_profile != null && top_tier_match_count >= 2`; rows where no profile matched (`adjustment_profile == null`) and rows where exactly one profile won at the chosen priority (`top_tier_match_count == 1`) must omit the key, and the byte-for-byte canonical encoding then does not contain `"profile_tie_count":` for those rows. The same omit rule applies regardless of `suppressed`: a suppressed reading whose profile selection happened to involve a tie still emits `profile_tie_count` (because profile selection is unaffected by suppression), and a non-suppressed reading whose profile selection was unique still omits it.

The two conventions interact: a row where no profile matched serializes both `"adjustment_profile": null` (present with sentinel) and *no* `profile_tie_count` key at all (omitted), in the same row literal. Implementations that emit `"profile_tie_count": null` for the no-match case, or `"profile_tie_count": 1` for unique-winner rows, or `"suppression_reason": ""` for non-suppressed rows, will fail the canonical-bytes comparison even though the underlying numeric values look right.

## Sorting and encoding

`band_summaries` sort by `batch_id`, then `band_id`. `drift_windows` sort by `batch_id`, then `band_id`. `outlier_events` sort by `severity_rank`, then `reading_id`, where critical ranks before high; do not emit `severity_rank`. `suppressed_readings` sort by `observed_at`, then `reading_id`. All object keys must be sorted in **lexicographic UTF-8 ascending order at every object depth** (not struct field order in Go). Serialize with 2-space indentation and no trailing newline.

JSON numbers use standard library encoding (Go `encoding/json`): apply `round3` to computed values, then emit them as normal JSON floats without forced decimal places (for example `78`, not `78.000`). Verifiers compare the full report **byte-for-byte** to canonical output.
