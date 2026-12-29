# Global · ONI monthly

Climate and water · Python data pipeline for equity research

**Research use** — Compare the latest reading with the same point in prior seasons. Align the region and crop calendar before estimating the impact on yields or logistics.

**Sources** — `www.cpc.ncep.noaa.gov`

## Run locally

Use Python 3.11 from the repository root.

```sh
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
```

No API key is configured for this source.

```sh
python run.py --check
python run.py
```

The first command prints the download plan without making requests. The second runs `global_oni_monthly.py`. It checks for populated files and reports how many were written. A first run may need to backfill historical data.

## Output

Tables go to `datasets/` and maps to `assets/`. The list below includes selected columns where available. Some files depend on source coverage.

- `GLOBAL_CLIMATE_ONI_MONTHLY.csv` — Year, Month, Total, ClimAdj, ONI, NOAA, ONI_El_Nino, ONI_La_Nina …

## Reproducibility

Review the [source code](extractors/global_oni_monthly.py) for transformations and the [download plan](source.json) for required files. Preserve a dated local copy when comparing vintages. Source revisions can change prior periods. Generated files, caches and credentials are excluded from Git. Check the provider’s terms before redistributing data.

[Explore the research data portfolio](https://github.com/pedronipalhares/equity-research-data)
