# 🏠 How many years of salary to buy a home?

**Housing affordability across Italian municipalities**

This project measures, for every Italian comune, how many years of income it takes
to buy a typical flat, how this changed between 2014 and 2024, and **whether homes
are priced for the people who work there**. It compares house prices with the
incomes of all taxpayers and, separately, with the wages of employees.

> Course project for *Coding for Data Science and Data Management*
> (Università degli Studi di Milano, 2026/27).

## Research questions

1. **Price-to-income:** how many years of average income are needed to buy a 70 m²
   flat in each comune?
2. **2014 vs 2024:** where did house prices grow faster than incomes between the two
   years? (Two points in time, compared before/after: not a yearly trend.)
3. **Worker affordability gap:** is housing more or less affordable for employees
   than the average income suggests, and is the gap linked to the local economy
   (share of pensioners, of owners of buildings (mostly homeowners), of high earners)?
4. **Mortgage and rent:** what share of a monthly salary goes to a mortgage
   instalment, and how do rents compare with prices?

## Data sources

| Source | Publisher | What it contains | Years | How it is obtained |
|--------|-----------|------------------|-------|--------------------|
| [Redditi e principali variabili IRPEF su base comunale](https://www1.finanze.gov.it/finanze/analisi_stat/public/index.php?search_class%5B0%5D=cCOMUNE&opendata=yes) | MEF (Ministry of Economy and Finance) | Taxpayers and declared income per comune, by type of income and by income bracket | tax years 2014 and 2024 | **Automatic** download by the code (ZIP → CSV). Licence CC-BY 4.0 |
| Quotazioni immobiliari OMI | Agenzia delle Entrate (OMI) | Minimum and maximum price (€/m²) and rent (€/m²/month) per zone, property type and condition | 2014 H2 and 2024 H2 | **Manual** download with SPID (see below) |
| [Elenco comuni italiani](https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.xlsx) | ISTAT | Official code, name, province, region and macro-area of every comune | current list | **Automatic** download (XLSX) |
| [Confini amministrativi, versione generalizzata](https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/2025/Limiti01012025_g.zip) | ISTAT | Boundaries (polygons) of every comune, as of 1 January 2025 | 2025 | **Automatic** download (ZIP → shapefile) |
| [Cost of borrowing for house purchase, Italy](https://data.ecb.europa.eu/) (series `MIR.M.IT.B.A2C.AM.R.A.2250.EUR.N`) | ECB (European Central Bank) | Average interest rate on new mortgages in Italy, monthly | 2010 to today | **Automatic** download through the ECB Data Portal **API** (CSV) |
| [HICP, overall index, Italy](https://data.ecb.europa.eu/) (series `ICP.M.IT.N.000000.4.INX`) | ECB (Eurostat data) | Harmonised consumer price index, monthly (2015 = 100), used to measure inflation | 2014 to today | **Automatic** download through the ECB Data Portal **API** (CSV) |

All sources are joined through the **6-digit ISTAT municipal code**
(e.g. `015146` = Milano), always handled as text so that the leading zero is kept.

### How to download the OMI data (SPID required)

The OMI data cannot be downloaded by code because it requires a personal login.

1. Go to [agenziaentrate.gov.it](https://www.agenziaentrate.gov.it) and log in to the
   *Area riservata* with SPID (or CIE/CNS).
2. Open **Servizi → Forniture dati OMI → Quotazioni immobiliari**.
3. Choose **Territorio nazionale**, then the semester: **2024, 2° semestre**.
4. Do **not** tick *Perimetri di Zona OMI* (zone shapes, not needed).
5. Submit the request and repeat it for **2014, 2° semestre**.
6. The requests appear in *My Requests* with state **Inserted**. After processing
   (usually a few hours) the state becomes **Available** and a download link appears.
   ⚠️ Each request can be downloaded **only once** and expires 7 days after processing.
7. Rename the downloaded ZIPs to `omi_2014_2.zip` and `omi_2024_2.zip` (the original
   names contain your codice fiscale) and put them in `data/raw/omi/`. The
   notebook extracts them automatically.

### Notes on the MEF income data

Findings from the exploration notebook
([`notebooks/01_explore_mef.ipynb`](notebooks/01_explore_mef.ipynb)):

- **One row = one comune in one tax year.** 8,049 comuni in 2014, 7,897 in 2024:
  152 fewer, because small comuni merged in the meantime. **Choice:** codes are not
  converted to the 2025 comuni. Each year keeps its own codes (so a comune merged
  after 2014 still meets its 2014 incomes), and the 2014 → 2024 change is computed
  only for comuni and zones with the same code in both years. Merged comuni are
  therefore left out of the change, but not out of the 2014 picture.
- The year used is the **tax year** (*anno d'imposta*): "2025 a.i. 2024" contains
  incomes earned in 2024.
- Most variables come in pairs: **Frequenza** = number of taxpayers with that income,
  **Ammontare** = total euros. Their ratio is the average per person.
- **Income measure:** average **taxable income** (`Reddito imponibile` Ammontare /
  Frequenza). It is available in both years with no missing values. The total
  *reddito complessivo* exists only in the 2024 file.
- **Missing values (NaN)** in the other columns mean that MEF hid the value because
  very few taxpayers fall in that category (privacy), mostly in small comuni.
- **Format differences between years**, handled by `clean_mef_columns()`:
  - 2024 column names end with `- Ammontare in euro`, 2014 ones with `- Ammontare`;
  - some names contain double or trailing spaces;
  - the lowest bracket changed from *minore di zero* (< 0, 2014) to
    *minore o uguale a zero* (≤ 0, 2024);
  - the 2024 CSV ends every line with `;`, which creates an extra, empty column.
- **Napoli and "NA":** the province code of Napoli is `NA`, which pandas reads as a
  missing value by default. The files are read with
  `keep_default_na=False, na_values=[""]`.
- **Names** are written in uppercase ASCII with an apostrophe in place of the accent
  (`CAVAGLIA'` = Cavaglià). Official names are taken from the ISTAT list instead.
- Files are read with `sep=";"` and `encoding="latin-1"`.
- The **last row of the 2024 file** has code `0` and all fields set to 0: it contains
  taxpayers not assigned to any comune. Only rows with a 6-digit ISTAT code are kept.
- **Mappano** (`001316`) was created in 2013 but became operational only in 2017:
  its 2014 row covers only 12 taxpayers (5,460 in 2024), so it is excluded from the
  2014 → 2024 comparisons.
- **Building income** (*reddito da fabbricati*) mostly measures **home ownership**
  (the cadastral income of the main home is declared and then deducted), not rents:
  most rents are taxed with the flat *cedolare secca* outside IRPEF. Its share of
  income fell in almost every comune between 2014 and 2024, a national effect of
  tax rules and frozen cadastral values.
- **Self-employed and business income** roughly halved between 2014 and 2024 because
  the flat-tax regime (*regime forfettario*) was extended, which moved that income
  out of IRPEF. This is why the **employee wage** is used as the main income measure
  for affordability.

### Notes on the OMI price data

Findings from [`notebooks/02_explore_omi.ipynb`](notebooks/02_explore_omi.ipynb):

- Each semester comes as one ZIP with two CSV files, e.g. `QI_<request>_1_20242_VALORI.csv`
  and `..._ZONE.csv` (`20242` = 2024, 2nd semester). The notebook reads the semester
  from the file name.
- **VALORI** (prices): one row = one **zone** of a comune × one **property type**
  (*Abitazioni civili*, *Box*, *Negozi*, ...) × one **condition** (*NORMALE*, *OTTIMO*,
  *SCADENTE*). About 160,000 rows per semester. Prices to buy (`Compr_min`, `Compr_max`,
  €/m²) and to rent (`Loc_min`, `Loc_max`, €/m² per month).
- **ZONE**: one row = one zone, with its description (`Zona_Descr`) and position
  (`Fascia`: B centre, C semi-centre, D periphery, E suburban, R rural). About 27,000 zones.
- **File format:** the first line is a title ("Quotazioni Immobiliari : Valori di Mercato -
  Semestre 2014/2 ..."), the header is on the second line, the separator is `;` and every
  line ends with `;` (an extra, empty column). The header line is found automatically.
- **Decimal comma** in rents (`3,6` = 3.6 €/m²): converted when cleaning.
- **ISTAT code with a region prefix:** `Comune_ISTAT` is `1006003` = region `1` (Piemonte)
  + `006003` (Alessandria). It has 7 or 8 digits, so the **last 6 digits** are kept to
  match MEF and ISTAT.
- **Broken codes for merged comuni:** about 250 rows (some 15 comuni, mostly born from
  mergers, e.g. Piadena Drizzona, Vermezzo con Zelo, Val di Chy) have codes of 5 or 6
  digits: the region prefix is there but the leading zeros are lost (`319116` = region 3
  + `019116`), or the prefix is missing (`38028` = `038028`). One row (Ordona) has no code.
  Taking the last 6 digits would give wrong codes, some of which could exist in **another
  province** (a silent wrong match). Fix: try every reading of the digits and keep the one
  that exists in the ISTAT list **in the same province**; if none does, match on
  province + name.
- **Zone maps change over time.** OMI sometimes redraws its zones: 10% of comuni have a
  different number of zones in 2014 and 2024 (Turin 41 → 47, Venice 14 → 32). Comparing
  the "median of the zones" of two different maps mixes a price change with a map change.
  So **changes over time are computed zone by zone** (same comune + same zone code in both
  years), then the median per comune. This matters a lot for some cities (Turin −8.2% with
  all zones, −0.5% with the same zones; Venice −16.5% vs −4.7%) and little for others
  (Bologna +5.8% both ways). Caveat: a zone code kept by OMI may cover a slightly
  different area after a revision.
- **Prices 2014 → 2024 (same zones):** the median comune fell by about 5% in **nominal**
  terms (−5.2%, weighted by taxpayers), i.e. about −23% in **real** terms after 22.4%
  inflation. With all zones, prices rose in only 22% of comuni, home to 28% of taxpayers. Milan is the
  big exception (+42%); Rome (−12%), Genoa (−19%) and Palermo (−8%) fell. This matches the
  known Italian pattern (prices fell after the 2008 and 2011–12 crises until about 2019 and
  recovered mainly in a few cities), but OMI values are conservative estimates that react
  slowly, not transaction prices, so recent rises may be understated.
- **Rents follow prices, but fall less.** Across comuni, the change in rents and the
  change in prices 2014 → 2024 are strongly related (Spearman rho = +0.58, n = 6,921; +0.59
  without the comuni OMI never updated). In the fifth of comuni where prices fell most
  (−19% to −52%, median −24%), the median rent fell only 15%; where prices rose most
  (median +11%), rents rose 15%. Rents beat prices in **every** fifth of comuni (by +9, +10,
  +5, +2, +4 points): they barely fall when prices fall and keep pace or rise faster when
  prices rise (asymmetric adjustment, "rockets and feathers"), so rental yields rose almost
  everywhere. Likely drivers (not tested here): tighter mortgage credit after 2011 pushing
  people to rent, and fewer long-term rentals in cities and tourist towns. Statistical note:
  sorting comuni by price change exaggerates the extreme groups' price changes (noise), which
  could explain part of the left side but works *against* the result on the right side. Caveat: OMI may
  revise prices and rents of a zone together, which could inflate the correlation.
- **Price 0 = no quotation.** In the zones hit by the 2016 Central Italy earthquake
  (Norcia, Cascia, Arquata del Tronto, Preci, ...) OMI publishes 0 €/m². Zeros are treated
  as missing values.
- **Sticky quotations:** OMI does not revise every zone every semester; in many small
  comuni the 2024 price is exactly the 2014 one. Changes over time are more reliable for
  larger comuni.
- **Names** use a backtick instead of the apostrophe (``CORTINA D`AMPEZZO``) and have
  some typos (`FORTE DE MARMI`): official names are taken from the ISTAT list.
- **Filter:** only *Abitazioni civili* in *NORMALE* condition, so the same kind of property
  is compared everywhere. Price of a zone = (min + max) / 2; price of a comune = **median**
  of its zones.
- **Centre vs periphery: a Simpson's paradox.** Across all of Italy, the median centre
  zone (B, 895 €/m²) looks *cheaper* than semi-centre (C, 1,325) and periphery (D, 1,085)
  zones (ordinary homes, normal condition, 2024 H2). This is a composition effect: 99% of
  comuni have a B zone, including thousands of cheap villages, while only 10% have a C zone
  and 33% a D zone (mostly bigger, more expensive towns). Comparing each zone with the centre
  of **its own comune** gives the expected order: the median comune prices C at 94% of its
  centre, D at 93%, E at 95% and R (rural) at 83%. E being slightly above D fits seaside and
  lake towns, where the "suburban" zone is often the waterfront. Lesson: compare prices
  *within* comuni, or weight them, before drawing conclusions.

- **Do prices follow local wages? (2024)** Across 4,957 comuni with at least 1,000
  taxpayers, the elasticity of price to the average employee wage is **1.10** (log-log
  regression, `scipy.stats.linregress`; 95% confidence interval 1.04–1.16, so
  significantly above 1): a comune with 10% higher wages has about 11% higher
  prices, so richer places are *not* more affordable. But wages explain only **19%** of the
  variation in prices (R² = 0.19): location matters more. The least affordable comuni (more
  than 10 years of wage for 70 m²) are tourist, ski and island towns (Livigno, Capri,
  Anacapri, Cortina, Ponza), where prices are set by outside buyers, not local workers.
  Among big cities, Naples needs about as many years of wage as Milan or Rome: lower prices,
  but also lower wages. Cross-section only: this is a correlation, not a causal effect.

### Notes on the ISTAT and ECB data

Findings from [`notebooks/03_explore_istat.ipynb`](notebooks/03_explore_istat.ipynb)
*(counts to be filled in after running on the real data)*:

- **ISTAT list:** the Excel column names are long and some contain line breaks, so the
  notebook finds each column by a piece of its name. Codes are read as text (`dtype=str`).
  It gives proper names (with accents and apostrophes) and the **macro-area**
  (Nord-ovest, Nord-est, Centro, Sud, Isole).
- **Code matching and mergers (*fusioni*):** Italy had about 8,050 comuni in 2014 and about
  7,900 in 2025. Merged comuni get a new code and the old codes disappear, so some 2014
  codes are not in the 2025 list. Decision: compare 2014 and 2024 only for comuni with the
  same code in both years (plus the ±50% size filter).
- **Boundaries:** shapefile `Com01012025_g_WGS84.shp`, join column `PRO_COM_T` (code as
  text). The coordinate system is **EPSG:32632** (UTM 32N), in **metres**, so distances
  are measured directly. Distances from Milan use comune centroids and a
  `scipy.spatial.cKDTree`.
- **Mortgage rate (ECB):** the composite cost of borrowing on new home loans in Italy.
  Yearly averages are used for 2014 and 2024. The decade had record-low rates around
  2020–2021, followed by a sharp rise in 2022–2023.
- **Inflation (ECB, HICP):** used in the OMI notebook to turn the 2014→2024 price change
  into a **real** change (the first version used an approximate 20%). Result: **+22.4%**
  (HICP yearly average 99.9 in 2014, 122.3 in 2024). Inflation = average
  index of 2024 / average index of 2014 − 1, with yearly averages to match the MEF tax
  years. The API URL is `.../service/data/<dataset>/<series key>`: the dataset (`ICP`,
  `MIR`) is separated from the key by a slash, otherwise the server answers *400 Bad Request*.
- **Mortgage payment:** annuity formula with 80% loan-to-value over 25 years, vectorised in
  numpy, with a special case for a zero rate. MEF wages are **gross**, while banks use
  **net** income, so the burden shown is a lower bound.

## Method

### Main measures

| Measure | Formula | Meaning |
|---------|---------|---------|
| Price-to-income ratio | (price per m² × 70) / average taxable income | Years of income needed to buy a 70 m² flat |
| Price-to-wage ratio | (price per m² × 70) / average employee wage | The same, for a salaried worker |
| Worker affordability gap | price-to-wage / price-to-income | How much worse it is for employees than the average suggests |
| Mortgage payment share | monthly instalment on 80% of the price, 25 years / monthly wage | Above 30–35% is considered unaffordable by banks |
| Price change | median change of the same OMI zones, 2014 → 2024, nominal and real (HICP) | Where homes became more or less expensive |
| Rental yield | (rent per m² × 12) / price per m² | How rents compare with prices |
| Rent share | monthly rent of the flat / monthly wage | The burden for people who rent |
| Salary needed | the gross wage at which the mortgage is 33% of the monthly wage | What you must earn to get the loan |
| Down payment | 20% of the price | The savings a buyer needs |
| Gini coefficient | 1 − Σ (X_k − X_k−1)(Y_k + Y_k−1) on the MEF income brackets | Income inequality in the comune (a lower bound: brackets hide inequality inside them) |
| Distance from Milan | distance between comune centroids (scipy k-d tree, metres) | How far Milan's price rise spread |

### Key choices

| Choice | Decision | Why |
|--------|----------|-----|
| Price of a comune | Median of the OMI zone midpoints ((min + max) / 2) | The mean would be pulled up by a few luxury central zones |
| Property type | *Abitazioni civili* in *NORMALE* condition | Ordinary homes, not luxury or run-down properties |
| Flat size | 70 m² (adjustable in the app) | A typical flat for a small family |
| Income | Average taxable income per taxpayer; average employee wage as a second measure | Complete in both years; the wage matches "years of salary" |
| Statistics | Spearman correlation, Wilcoxon and Kruskal-Wallis tests; log-log regression (`linregress`) for the price-to-wage elasticity | The data is skewed, so non-parametric methods fit better |
| Small comuni | Rankings only for comuni with at least 1,000 taxpayers | Averages of tiny villages are unstable |

### Limitations

- MEF incomes are **declared** incomes: tax evasion and flat-tax self-employed workers
  (*regime forfettario*) are not fully included, so some areas look poorer than they are.
- Incomes are per **taxpayer**, not per household.
- People are counted where they **live**, not where they work (commuters).
- OMI gives **price ranges** for zones, not actual sale prices.
- All values are **nominal** euros. Comparing prices and incomes of the same year
  is not affected by inflation; changes over time are also shown in **real** terms,
  deflated with the HICP.
- Only **two years** (2014 and 2024) are compared: the result is a before/after
  comparison, not a trend. A middle year can be added in `config.py`
  (`INCOME_YEARS`, `OMI_SEMESTERS`) with one more OMI file.
- Results describe **comuni**, not individual people, and correlations do not
  imply causation.

## The app

`streamlit run app.py` opens four pages. Every number in a sentence is computed from
the data, and every calculation and chart is imported from the `affordability`
package (nothing is copied from the notebooks).

| Page | What it shows |
|------|---------------|
| **The story** | A guess to start ("how many years for 70 m² in Milan?"), how to read the data, then four chapters: Italy got more affordable; Milan is the exception and it spreads (mortgage rates, centre vs periphery, distance from Milan, inequality); two kinds of unaffordable (job magnets and tourist towns); renters do not get the good news. *Giulia*, an employee with Milan's average wage, follows the reader through every chapter. |
| **Where can I afford a home?** | Enter a salary: where a bank would lend enough, the salary needed for a chosen comune, mortgage vs rent vs down payment, and a map. |
| **My comune** | A report card for any comune: years of wage, change since 2014, mortgage and rent, who lives there (income types and brackets compared with Italy), inequality, and a mortgage calculator. |
| **Method & caveats** | Sources, how prices and zones are handled, the statistical tests and the limitations. |

The sidebar sets the year, the flat size, the minimum number of taxpayers and the
macro-areas; every page follows it.

## Libraries

| Library | Used for |
|---------|----------|
| `requests` | downloading the MEF and ISTAT files |
| `pandas` | loading, cleaning, merging and reshaping the tables |
| `numpy` | vectorised calculations (ratios, mortgage formula, growth rates) |
| `scipy` | statistical tests and correlations |
| `matplotlib` | charts |
| `geopandas` | reading the boundaries and drawing maps |
| `openpyxl` | reading the ISTAT Excel file |
| `streamlit` | the interactive web app |
| `pytest` | the tests in `tests/` |
| `jupyterlab` | the notebooks |

Exact versions are listed in [`requirements.txt`](requirements.txt).

## Setup

1. Clone the repository and enter the folder:

   ```bash
   git clone https://github.com/<your-user>/housing-affordability-italy.git
   cd housing-affordability-italy
   ```

2. Create a virtual environment and install the dependencies (Python 3.11 or newer):

   ```bash
   python -m venv .venv
   source .venv/bin/activate        # on Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Download the OMI files as described in
   [How to download the OMI data](#how-to-download-the-omi-data-spid-required)
   and put them in `data/raw/omi/`. The other sources are downloaded automatically.

## Run

```bash
python scripts/build_dataset.py      # download, clean and merge the data
streamlit run app.py                 # start the web app
jupyter lab                          # open the notebooks
python -m pytest                     # run the tests
```

## Project structure

```
housing-affordability-italy/
├── affordability/                  # the Python package (no Streamlit code here)
│   ├── config.py                   # folders, URLs, years, analysis choices
│   ├── errors.py                   # DataLoadError
│   ├── io_common.py                # cached download, file checks
│   ├── io_mef.py, io_omi.py        # load MEF incomes and OMI prices
│   ├── io_geo.py, io_ecb.py        # ISTAT list and boundaries; ECB rates and HICP
│   ├── io_processed.py             # read the final tables
│   ├── inequality.py               # income types, brackets, Lorenz curve, Gini (from notebook 01)
│   ├── cleaning.py                 # codes, prices per comune, changes, incomes, merge
│   ├── metrics.py                  # years of pay, mortgage share, salary needed, down payment, distance
│   ├── stats.py                    # elasticity, Spearman, Wilcoxon, Kruskal-Wallis
│   └── plots.py                    # every chart of the app (many moved from the notebooks)
├── data/                           # not committed (see .gitignore)
│   ├── raw/                        # downloaded files: mef/, omi/, istat/, ecb/
│   └── processed/                  # comuni_panel.csv, comuni_changes.csv, omi_zones.csv,
│                                   #   income_mix.csv, mortgage_rates.csv
├── notebooks/
│   ├── 01_explore_mef.ipynb        # exploration of the MEF income data
│   ├── 02_explore_omi.ipynb        # exploration of the OMI house prices
│   └── 03_explore_istat.ipynb      # ISTAT list and boundaries, code matching, maps, ECB mortgage rates
├── scripts/
│   └── build_dataset.py            # raw data -> data/processed/
├── tests/                          # pytest tests on small fake files
├── app.py                          # the Streamlit app, 4 pages: The story, Where can I afford a home?,
│                                   #   My comune, Method & caveats
├── .gitignore
├── requirements.txt
└── README.md
```

## Data licence and attribution

MEF income data: © Ministero dell'Economia e delle Finanze, licence CC-BY 4.0.
OMI data: © Agenzia delle Entrate – Osservatorio del Mercato Immobiliare.
ISTAT data: © Istituto Nazionale di Statistica, licence CC-BY 4.0.
Mortgage rates: © European Central Bank, ECB Data Portal (free reuse with source attribution).
