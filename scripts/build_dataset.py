"""
Build the final dataset: raw files in data/raw/ -> clean tables in data/processed/.

Run it from the project folder, once (and again only if the raw data or a choice in
config.py changes):

    python scripts/build_dataset.py

Steps: load (io_*) -> clean (cleaning) -> measure (metrics) -> save five CSV files:

- data/processed/comuni_panel.csv    one row per comune and year (2014, 2024)
- data/processed/comuni_changes.csv  one row per comune, change 2014 -> 2024 (same zones)
- data/processed/omi_zones.csv       one row per OMI zone and year (ordinary homes)
- data/processed/income_mix.csv      Italy: share of taxpayers by type of income
- data/processed/mortgage_rates.csv  Italy: rate on new mortgages, one row per month

The notebooks and the Streamlit app read these files instead of the raw data.
"""

import sys
from pathlib import Path

import pandas as pd

# Make "import affordability" work when the script is run as scripts/build_dataset.py:
# Python only looks in scripts/, so add the project folder (one level up).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from affordability import (cleaning, inequality, io_ecb, io_geo, io_mef,  # noqa: E402
                           io_omi, metrics)
from affordability.config import (CHANGES_FILE, INCOME_MIX_FILE, INCOME_YEARS,  # noqa: E402
                                  MILAN_CODE, MIN_TAXPAYERS, OMI_SEMESTERS, PANEL_FILE,
                                  RATES_FILE, ZONES_FILE)
from affordability.errors import DataLoadError  # noqa: E402


def build():
    """
    Run the whole pipeline and return the final tables.

    Returns
    -------
    dict
        ``{"panel": ..., "changes": ..., "zones": ..., "income_mix": ...}``.

    Raises
    ------
    DataLoadError
        If a raw file is missing or cannot be downloaded.
    """
    start, end = INCOME_YEARS[0], INCOME_YEARS[-1]

    print("1/6 ISTAT list of comuni and distance from Milan")
    comuni = io_geo.load_comuni_list()
    km_from_milan = metrics.distance_from(io_geo.load_boundaries(), MILAN_CODE)
    print(f"    {len(comuni)} comuni")

    print("2/6 MEF incomes")
    mef = io_mef.load_all_mef()
    incomes = pd.concat([cleaning.income_table(df) for df in mef.values()], ignore_index=True)
    print(incomes.groupby("year").size().rename("comuni").to_string())
    # Italy as a whole: who the taxpayers are (employees, pensioners, ...) in each year
    income_mix = pd.concat({year: inequality.income_mix(df) for year, df in mef.items()},
                           names=["year", "income_type"]).reset_index()

    print("3/6 OMI prices")
    homes = []
    for semester in OMI_SEMESTERS:
        valori = io_omi.load_omi(semester)
        zones = cleaning.clean_omi_values(valori, comuni)
        old = zones.loc[~zones["in_istat_2025"], io_omi.NAME_COL].nunique()
        print(f"    {semester}: {len(zones)} zones with ordinary homes, "
              f"{old} comuni not in the 2025 ISTAT list (merged since: old code kept)")
        homes.append(zones)
    homes = pd.concat(homes, ignore_index=True)
    prices = cleaning.comune_prices(homes)

    print("4/6 ECB mortgage rates and inflation")
    monthly_rates = io_ecb.load_mortgage_rates()
    rates = io_ecb.yearly_average(monthly_rates)
    inflation = io_ecb.inflation_between(start, end)
    print(f"    rates: {start} = {rates[start]:.2f}%, {end} = {rates[end]:.2f}%; "
          f"inflation {start}-{end} = {inflation:.1%}")

    print("5/6 Merge and measure")
    panel = metrics.add_affordability(cleaning.build_panel(prices, incomes, comuni), rates)

    changes = cleaning.comune_changes(cleaning.zone_changes(homes, start, end))
    changes["buy_change_real_pct"] = metrics.real_change(changes["buy_change_pct"] / 100,
                                                         inflation) * 100
    # Wage change from the MEF tables (so it exists even where a price is missing)
    wages = incomes.pivot_table(index="istat_code", columns="year", values="mean_wage")
    changes["wage_change_pct"] = changes["istat_code"].map(
        (wages[end] / wages[start] - 1) * 100)
    changes["price_outran_wage"] = changes["buy_change_pct"] > changes["wage_change_pct"]
    changes["km_from_milan"] = changes["istat_code"].map(km_from_milan)
    # Add names and both years of "years of wage", for the comuni in the panel
    wide = panel.pivot_table(index="istat_code", columns="year", values="years_wage")
    wide.columns = [f"years_wage_{year}" for year in wide.columns]
    # Attributes from the latest year in which the comune is in the panel: a comune
    # that OMI still quotes under its old code is only in the 2014 panel
    latest = panel.sort_values("year").groupby("istat_code").last()
    changes = (changes.set_index("istat_code")
               .join(latest[["comune", "region", "macro_area", "taxpayers"]])
               .join(wide)
               .reset_index())

    print("6/6 Zones for the app")
    zones = cleaning.zones_table(homes)
    return {"panel": panel, "changes": changes, "zones": zones, "income_mix": income_mix,
            "rates": monthly_rates.rename(columns={"value": "rate_pct"})}


def main():
    """Build the dataset, save it, print the headline numbers; exit 1 on a data problem."""
    try:
        tables = build()
    except DataLoadError as err:
        # A data problem: one clear line, not a traceback (a bug still shows a traceback)
        print(f"\nData problem: {err}", file=sys.stderr)
        sys.exit(1)

    PANEL_FILE.parent.mkdir(parents=True, exist_ok=True)
    # Codes are text: they are written as 015146 and must be READ back as text
    # (pd.read_csv(..., dtype={"istat_code": str})), or Milan becomes 15146.
    files = {"panel": PANEL_FILE, "changes": CHANGES_FILE, "zones": ZONES_FILE,
             "income_mix": INCOME_MIX_FILE, "rates": RATES_FILE}
    print()
    for name, path in files.items():
        tables[name].to_csv(path, index=False)
        print(f"Saved data/processed/{path.name} ({len(tables[name])} rows)")
    panel = tables["panel"]

    print(f"\nHeadline numbers (comuni with at least {MIN_TAXPAYERS} taxpayers):")
    print(metrics.summary_by_year(panel, MIN_TAXPAYERS).round(2).to_string())


if __name__ == "__main__":
    main()
