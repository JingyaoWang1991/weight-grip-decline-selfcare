# Weight and grip strength decline, self-rated health, and self-care difficulty or death in older adults

Analysis code, aggregate result tables and figure source data for a three-cohort longitudinal
study of community-dwelling adults aged 60 years or older in China (CHARLS), the United States
(HRS) and England (ELSA).

The study asks what a fall in weight means for an older patient who still feels well and can
manage basic self-care. Using two physical examinations per participant, we classified weight
change (>=5%) and grip change (>=3 kg), and related the resulting change groups to self-care
difficulty or death at the next survey wave.

This repository contains **no participant-level data**. See [Data availability](#data-availability).

## Contents

| Path | What it holds |
|---|---|
| `code/analysis/` | Analysis modules: one-year mortality ascertainment, design/covariance inference, fixed-capacity joint bootstrap |
| `code/figures/` | Figure build scripts (`build_figures.py`, `style.json`) |
| `code/documents/` | Scripts that assemble the submission documents (Word tables, supporting PDF) |
| `code/references/` | Reference library build and public-metadata verification |
| `results/figure_source_data/` | One CSV per figure panel set: every plotted number |
| `results/figure_inputs/` | Aggregate analysis outputs the figure scripts read |
| `figures/` | Vector PDF renderings of the four main and nine supplementary figures |
| `docs/protocol/` | Analysis plans fixed before the corresponding analyses |
| `docs/journal/` | Target-journal requirements assessment and compliance status |
| `docs/qa/` | Machine-readable QA records and reproduction manifests |
| `docs/audits/` | Readiness and review audits |

Aggregate result tables produced by each module sit next to the code that emits them, so a module
directory can be read on its own.

## Reproducing the figures

All thirteen figures rebuild from data in this repository alone — no restricted data are needed:

```bash
python -m pip install -r requirements.txt
cd code/figures
python build_figures.py                  # all figures
python build_figures.py --only 2,3,4     # selected panels
```

Outputs are written to `code/figures/publication/` (600-dpi RGB LZW TIFF and vector PDF),
`code/figures/preview/` (PNG) and `results/figure_source_data/` (the CSV behind every plotted
number). Figure styling is controlled by `style.json`.

Verified: running the script reproduces all 17 files in `results/figure_source_data/`
byte-for-byte. Figure 1 counts participant states directly when the cohort state files are
present; in this repository those files are restricted, so the script reads the published counts
from `results/figure_source_data/Figure1_strict_ascertainment.csv` and `SHARE_country_audit.csv`
instead, which correspond to exactly the same numbers.

Reference environment for the published figures: Python 3.12.14, Matplotlib 3.11.2, NumPy 2.5.4,
pandas 3.1.0, Pillow 13.0.0, Agg backend — see `docs/qa/FIGURE_SOFTWARE_ENVIRONMENT.json`.

## Reproducing the analysis

The model-fitting modules (`code/analysis/*`) read harmonised cohort extracts that are **not**
distributed here. They are provided so that every reported estimate can be traced to the code and
parameter settings that produced it, and so that a holder of the source data can rerun them.

- `code/analysis/one_year_mortality/` — ascertainment audit, HRS Kaplan–Meier estimate and
  complete-denominator identification bounds. Methods and results notes are in
  `ONE_YEAR_METHODS_EN.txt` and `ONE_YEAR_RESULTS_EN.txt`.
- `code/analysis/design_inference/` — all reported contrasts with household and available
  sampling-unit covariance. See `DESIGN_METHODS_EN.txt`.
- `code/analysis/joint_bootstrap/` — shared-person full-procedure bootstrap, 1,000 resamples,
  200-versus-1,000 comparison and Monte Carlo tail diagnostics. See `BOOTSTRAP_METHODS_EN.txt`.

Each module carries a `release_allowlist.json` recording exactly which files were cleared for
release; `private/` directories and binary individual-data files are excluded by those allowlists.
The aggregate outputs of these modules — every number behind the figures — are published under
`results/figure_inputs/`.

## Data availability

Individual-level data belong to the original cohort studies and cannot be redistributed here.
They are available to researchers from the official distributors under each source's access
agreement:

- CHARLS, China — <https://charls.pku.edu.cn>
- HRS, United States — <https://hrs.isr.umich.edu>
- ELSA, England — <https://www.elsa-project.ac.uk>
- SHARE, Europe (supporting cohort) — <https://share-eric.eu>
- KLoSA, South Korea (supporting cohort) — <https://survey.keis.or.kr>

Everything in this repository — code, aggregate result tables and figure source data — is released
so that every number in the article can be inspected and every figure rebuilt without those files.

## Licence

Code: MIT (`LICENSE`). Aggregate tables and figure source data: CC BY 4.0.

## Citation

`CITATION.cff` is provided for reference-manager import. Please cite the article once published;
until then cite this repository.

## Contact

Jie Li (corresponding author) — jieli1@stu.edu.cn
Jingyao Wang — <https://orcid.org/0000-0003-1932-1931>
