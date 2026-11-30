"""
Streamlit app: how many years of salary to buy a home, told as a story.

Run from the project folder, after building the dataset:

    python scripts/build_dataset.py     # once
    streamlit run app.py

Four pages: the story, "where can I afford a home?", "my comune", and the method.
Every number in a sentence is computed from the data (nothing is typed by hand), and
every calculation and chart is imported from the ``affordability`` package.
"""

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from affordability import cleaning, inequality, io_geo, io_processed, metrics, plots, stats
from affordability.config import (BIG_CITIES, FLAT_SIZE_M2, INCOME_YEARS, LOAN_TO_VALUE,
                                  MILAN_CODE, MORTGAGE_LIMIT_PCT, MORTGAGE_YEARS)
from affordability.errors import DataLoadError

st.set_page_config(page_title="Housing affordability in Italy", layout="wide")
START, END = INCOME_YEARS[0], INCOME_YEARS[-1]
PERSONA = "Giulia"      # the person who walks through the story (an average Milan employee)


# ---------------------------------------------------------------------------
# Data (read once, cached)
# ---------------------------------------------------------------------------
@st.cache_data
def load_data():
    """Load the five processed tables."""
    return (io_processed.load_panel(), io_processed.load_changes(),
            io_processed.load_zones(), io_processed.load_income_mix(),
            io_processed.load_rates())


@st.cache_data
def load_shapes():
    """Load the comuni boundaries (only when a map is asked for)."""
    return io_geo.load_boundaries()


def show_map(values, column, label, vmax=None, key="map"):
    """Draw a map of the comuni behind a checkbox (loading the boundaries is slow)."""
    if not st.checkbox("Show the map (loads the boundaries, a few seconds)", key=key):
        return
    try:
        shapes = load_shapes()
    except DataLoadError as err:
        st.error(f"{err}")
        return
    fig, ax = plt.subplots(figsize=(8, 10))
    plots.plot_map(ax, shapes, values, column, vmax=vmax, legend_label=label)
    st.pyplot(fig)


def figure(width=10, height=5):
    """A new figure and axes of a common size."""
    return plt.subplots(figsize=(width, height))


def pct(value, sign=True):
    """Format a percentage for a sentence: +42% or 42%."""
    return f"{value:+.0f}%" if sign else f"{value:.0f}%"


try:
    panel_raw, changes_raw, zones, income_mix, rates = load_data()
except DataLoadError as err:
    st.error(f"{err}")
    st.stop()

# ---------------------------------------------------------------------------
# Sidebar (all pages)
# ---------------------------------------------------------------------------
st.sidebar.header("Choices")
year = st.sidebar.radio("Year", INCOME_YEARS, index=len(INCOME_YEARS) - 1, horizontal=True)
size = st.sidebar.slider("Size of the flat (m²)", 40, 120, FLAT_SIZE_M2, step=5)
min_taxpayers = st.sidebar.slider("Only comuni with at least ... taxpayers", 0, 20_000, 1_000,
                                  step=500)
areas = sorted(panel_raw["macro_area"].dropna().unique())
chosen_areas = st.sidebar.multiselect("Macro-areas", areas, default=areas)
st.sidebar.caption("**Years of wage** = price of the flat ÷ average yearly gross wage of "
                   "the employees who live in the comune.")

# Everything that depends on the flat size is recomputed with the package functions
panel = panel_raw.assign(
    years_wage=metrics.years_of_pay(panel_raw["buy_m2"], panel_raw["mean_wage"], size),
    years_income=metrics.years_of_pay(panel_raw["buy_m2"], panel_raw["mean_income"], size),
    mortgage_share_pct=metrics.mortgage_share(panel_raw["buy_m2"], panel_raw["rate_pct"],
                                              panel_raw["mean_wage"], size_m2=size),
    rent_share_pct=metrics.rent_share(panel_raw["rent_m2"], panel_raw["mean_wage"], size),
)
# A label that tells apart comuni with the same name: "Castro (LE)" and "Castro (BG)"
panel["label"] = panel["comune"].str.title() + " (" + panel["province"].fillna("?") + ")"
labels = panel.sort_values("year").groupby("istat_code")["label"].last().sort_values()

selected = panel[(panel["taxpayers"] >= min_taxpayers) & panel["macro_area"].isin(chosen_areas)]
this_year = selected[selected["year"] == year]
changes = changes_raw[changes_raw["macro_area"].isin(chosen_areas)
                      & (changes_raw["taxpayers"] >= min_taxpayers)]
moved = changes[~changes["not_updated"].astype(bool)]     # OMI updated the quotation

if this_year.empty:
    st.warning("No comuni match your choices: select at least one macro-area.")
    st.stop()

rate_now = float(this_year["rate_pct"].median())


def persona(text):
    """A box with the story of the persona: the same person in every chapter."""
    st.info(f"**{PERSONA}.** {text}")


def city_row(code, when):
    """The panel row of one comune in one year (all comuni, ignoring the filters)."""
    rows = panel[(panel["istat_code"] == code) & (panel["year"] == when)]
    return rows.iloc[0] if len(rows) else None


# ---------------------------------------------------------------------------
# Page 1: the story
# ---------------------------------------------------------------------------
def page_story():
    """Hook, how to read the numbers, four chapters and a closing."""
    head = metrics.headline_numbers(selected, changes, min_taxpayers)
    years = head["years_wage"]
    cities = pd.DataFrame({
        name: {"before": getattr(city_row(code, START), "years_wage", None),
               "after": getattr(city_row(code, END), "years_wage", None)}
        for code, name in BIG_CITIES.items()
    }).T.dropna().astype(float)
    harder = cities[cities["after"] > cities["before"]].index.tolist()

    easier = years.get(END, 0) < years.get(START, 0)
    exception = " and ".join(harder) if harder else "no big city"
    st.title("How many years of salary to buy a home?")
    st.markdown(f"#### Did homes in Italy become harder to buy between {START} and {END}? "
                f"{'Mostly no' if easier else 'Yes'}, except in {exception}.")
    m_start, m_end = city_row(MILAN_CODE, START), city_row(MILAN_CODE, END)

    # --- The guess: the audience answers before seeing any number ----------------
    if m_end is not None:
        st.markdown(f"**Before we start: how many years of an average employee's salary "
                    f"does a {size} m² flat in Milan cost?**")
        guess = st.slider("Your guess (years)", 1, 30, 10, key="guess")
        if st.button("Reveal", key="reveal"):
            st.session_state["revealed"] = True
        if st.session_state.get("revealed"):
            actual = m_end["years_wage"]
            miss = abs(guess - actual)
            st.success(f"**{actual:.1f} years** of gross wage, spending nothing on anything "
                       f"else. You guessed {guess}: "
                       + ("very close!" if miss < 1 else f"off by {miss:.0f} years."))
        persona(f"30, an employee who lives in Milan and earns the city's average wage: "
                f"{m_end['mean_wage'] / 1000:,.0f}k € gross a year in {END}. "
                f"We follow {PERSONA} through the story.")

    # --- Section 0: know the data -------------------------------------------------
    st.header("How to read the numbers")
    left, right = st.columns(2)
    with left:
        st.subheader("The price: OMI zones")
        st.write("The Agenzia delle Entrate (OMI) splits every comune into zones, from the "
                 "centre to rural areas, and quotes a min–max price in €/m² for each. We keep "
                 "ordinary homes in normal condition. A comune's price is the **median of "
                 "its zones**, so one luxury street does not move it.")
        city_codes = [c for c in BIG_CITIES if c in set(zones["istat_code"])]
        if city_codes:
            code = st.selectbox("See the zones of a city", city_codes,
                                format_func=lambda c: BIG_CITIES[c], key="profile_city")
            city_zones = zones[(zones["istat_code"] == code) & (zones["year"] == year)]
            row = city_row(code, year)
            if len(city_zones) and row is not None:
                st.caption(f"{BIG_CITIES[code]} {year}: comune median "
                           f"{row['buy_m2']:,.0f} €/m², one dot per zone.")
                fig, ax = figure(7, 4)
                plots.plot_comune_profile(ax, city_zones)
                st.pyplot(fig)
        per_comune = zones[zones["year"] == year].groupby("istat_code")["fascia"].agg(set)
        has = pd.Series({plots.FASCIA_LABELS[f]: per_comune.apply(lambda s, f=f: f in s).mean()
                         for f in plots.FASCIA_LABELS})
        only_one = (per_comune.apply(len) == 1).mean()
        fig, ax = figure(7, 2.6)
        plots.plot_share_bars(ax, has, xlabel="Share of comuni with this type of zone")
        st.pyplot(fig)
        st.caption(f"{only_one:.0%} of comuni have a single type of zone: most villages are "
                   "quoted as one area. That is why we compare a comune with itself over time.")
    with right:
        st.subheader("The income: MEF tax returns")
        st.write("The Ministry of Economy (MEF) publishes the IRPEF tax returns of every "
                 "comune. We use the **average gross wage of employees**: the people who "
                 "would need a mortgage. Most self-employed people on the *forfettario* "
                 "flat tax are outside IRPEF, so their income is missing.")
        fig, (ax_people, ax_euros) = plt.subplots(1, 2, figsize=(10, 4.5))
        plots.plot_income_mix(ax_people, income_mix, START, END, column="pct_taxpayers")
        order = [tick.get_text() for tick in ax_people.get_yticklabels()]
        plots.plot_income_mix(ax_euros, income_mix, START, END, column="pct_income",
                              order=order)
        fig.tight_layout()
        st.pyplot(fig)
        mix = income_mix.pivot_table(index="income_type", columns="year", values="pct_taxpayers")
        if {"Employees", "Self-employed"} <= set(mix.index):
            fell = mix.loc["Self-employed", END] < mix.loc["Self-employed", START]
            st.caption(f"Employees went from {mix.loc['Employees', START]:.0f}% to "
                       f"{mix.loc['Employees', END]:.0f}% of taxpayers; the self-employed "
                       f"from {mix.loc['Self-employed', START]:.1f}% to "
                       f"{mix.loc['Self-employed', END]:.1f}%"
                       + (", because many moved to the flat tax, not because they stopped "
                          "working." if fell else "."))
    st.markdown(f"### Years of wage = price of a {size} m² flat ÷ average yearly employee wage")

    # --- Chapter 1: the surprise --------------------------------------------------
    st.header("1. The surprise: Italy got more affordable" if easier
              else "1. Italy got less affordable")
    st.subheader(f"The typical person needed {years.get(START, float('nan')):.1f} years of "
                 f"wage in {START} and {years.get(END, float('nan')):.1f} in {END}.")
    col1, col2, col3 = st.columns(3)
    col1.metric("Years of wage, typical person", f"{years.get(END, float('nan')):.1f}",
                f"{years.get(END, 0) - years.get(START, 0):+.1f} since {START}",
                delta_color="inverse")
    col2.metric("Price change vs wage change", f"{pct(head['price_change'])} vs "
                f"{pct(head['wage_change'])}")
    col3.metric("Price change after inflation", pct(head["real_price_change"]))
    ring = changes["km_from_milan"] < 30
    fig, ax = figure(10, 6)
    plots.plot_change_vs_change(ax, changes, highlight=ring,
                                highlight_label="within 30 km of Milan", labels=BIG_CITIES)
    st.pyplot(fig)
    outran = changes["price_outran_wage"].astype(bool)
    near_milan = ring[outran].mean() if outran.any() else 0
    st.caption(f"One dot per comune, same OMI zones in both years. Prices grew faster than "
               f"wages in {head['share_comuni_outran']:.0%} of comuni, home to "
               f"{head['share_people_outran']:.0%} of taxpayers; {near_milan:.0%} of those "
               "comuni are within 30 km of Milan.")
    if m_start is not None and m_end is not None:
        verb = "rose" if m_end["years_wage"] > m_start["years_wage"] else "fell"
        persona(f"That is the national picture. In Milan, where {PERSONA} lives, a {size} m² "
                f"flat {verb} from {m_start['years_wage']:.1f} to {m_end['years_wage']:.1f} "
                "years of wage.")

    # --- Chapter 2: the exception -------------------------------------------------
    st.header("2. The exception, and it is spreading")
    milan = changes_raw[changes_raw["istat_code"] == MILAN_CODE]
    if len(harder) == 1 and not milan.empty and harder[0] == BIG_CITIES[MILAN_CODE]:
        m = milan.iloc[0]
        st.subheader(f"Milan is the only big city that got harder: prices "
                     f"{pct(m['buy_change_pct'])}, wages {pct(m['wage_change_pct'])}.")
    else:
        st.subheader(f"Big cities that got harder: {exception}.")
    fig, ax = figure(9, 4.5)
    plots.plot_city_dumbbell(ax, cities, "before", "after", labels=(str(START), str(END)))
    ax.set_xlabel(f"Years of wage for {size} m²")
    st.pyplot(fig)

    # Milan is not short of money (histogram from notebook 01)
    milan_year = city_row(MILAN_CODE, year)
    if milan_year is not None:
        typical = this_year["mean_income"].median()
        st.subheader(f"And Milan is rich: an average income of "
                     f"{milan_year['mean_income'] / 1000:,.1f}k €, against "
                     f"{typical / 1000:,.1f}k € in the typical comune.")
        fig, ax = figure(10, 4)
        plots.plot_histogram(ax, this_year["mean_income"] / 1000,
                             marker=(milan_year["mean_income"] / 1000, "Milan"),
                             xlabel=f"Average taxable income per taxpayer, {year} "
                                    "(thousand €)", bins=60)
        st.pyplot(fig)
        above = (this_year["mean_income"] > milan_year["mean_income"]).sum()
        st.caption(f"{above} of {len(this_year):,} comuni have a higher average income."
                   + (" High incomes did not keep Milan affordable."
                      if BIG_CITIES[MILAN_CODE] in harder else ""))

    # Rates: the cheap-money window (from notebook 03)
    low = rates.loc[rates["rate_pct"].idxmin()]
    yearly_rate = rates.groupby(rates["date"].dt.year)["rate_pct"].mean()
    if END in yearly_rate.index:
        st.subheader(f"Money was cheapest in {low['date']:%B %Y} ({low['rate_pct']:.2f}%); "
                     f"in {END} mortgages cost {yearly_rate[END]:.2f}% on average.")
    fig, ax = figure(10, 4)
    plots.plot_rate_history(ax, rates, [START, END])
    st.pyplot(fig)
    if m_end is not None:
        at_low = metrics.mortgage_share(m_end["buy_m2"], low["rate_pct"], m_end["mean_wage"],
                                        size_m2=size)
        persona(f"At {END} prices, the same loan at the lowest rate would take {at_low:.0f}% "
                f"of {PERSONA}'s wage; at {END} rates it takes "
                f"{m_end['mortgage_share_pct']:.0f}%. Buyers in {END} pay high prices "
                "and high rates.")

    if m_start is not None and m_end is not None:
        steps = metrics.mortgage_steps(m_start, m_end, size)
        st.subheader(f"In Milan the mortgage went from {steps['start']:.0f}% to "
                     f"{steps['+ wage']:.0f}% of the wage; the new prices alone would have "
                     f"taken it to {steps['+ price']:.0f}%.")
        fig, ax = figure(8, 4)
        plots.plot_mortgage_steps(ax, steps, MORTGAGE_LIMIT_PCT)
        st.pyplot(fig)
        st.caption("Each bar adds one change of the second year, in this order: price, "
                   "then rate, then wage. Another order gives slightly different steps.")

    # Inside Milan: centre vs periphery (from notebook 02)
    milan_zones = zones[(zones["istat_code"] == MILAN_CODE) & (zones["year"] == END)]
    premium = cleaning.centre_premium(zones, END)
    milan_premium = premium[premium["istat_code"] == MILAN_CODE]
    if m_end is not None and len(milan_zones) and len(milan_premium):
        by_fascia = milan_zones.groupby("fascia")["buy_mid"].median()
        years_by = metrics.years_of_pay(by_fascia, m_end["mean_wage"], size)
        years_by = years_by.reindex([f for f in plots.FASCIA_LABELS if f in years_by.index])
        years_by.index = years_by.index.map(plots.FASCIA_LABELS)
        ratio = milan_premium["premium"].iloc[0]
        bigger = int((premium["premium"] > ratio).sum())
        st.subheader(f"Inside Milan the centre costs {ratio:.1f}× the periphery.")
        fig, ax = figure(8, 3)
        plots.plot_ranking(ax, years_by, fmt="{:.0f} years",
                           xlabel=f"Years of {PERSONA}'s wage for {size} m² ({END})")
        st.pyplot(fig)
        st.caption(f"{'Only ' if bigger < 0.05 * len(premium) else ''}{bigger} of "
                   f"{len(premium):,} comuni with both a centre and a "
                   "periphery have a bigger gap. One price per zone type: the median of its "
                   "OMI zones.")
        persona(f"The centre is out of reach: {years_by.iloc[0]:.0f} years. Even the edge of "
                f"the city costs {years_by.iloc[-1]:.0f}. So {PERSONA} looks at the towns "
                "around Milan, and so do many others.")

    bands = changes_raw.assign(band=metrics.distance_band(changes_raw["km_from_milan"]))
    bands = bands[~bands["not_updated"].astype(bool)]
    by_band = bands.groupby("band", observed=True).agg(
        price=("buy_change_pct", "median"), rent=("rent_change_pct", "median"),
        comuni=("istat_code", "count"))
    if len(by_band) > 1:
        near = by_band.iloc[1:3]["rent"].median()
        st.subheader(f"Rents changed by {pct(by_band['rent'].iloc[0])} in Milan, "
                     f"{pct(near)} within 30 km and {pct(by_band['rent'].iloc[-1])} "
                     "beyond 100 km.")
        fig, ax = figure(10, 4.5)
        plots.plot_paired_bars(ax, by_band, "price", "rent", ("price", "rent"))
        ax.set_ylabel(f"Median change {START} → {END} (%)")
        ax.set_xlabel("Distance from Milan  (number of comuni: "
                      + ", ".join(str(n) for n in by_band["comuni"]) + ")")
        st.pyplot(fig)
        st.caption("This fits people being pushed out of Milan, but it is a hypothesis: "
                   "the data do not follow people who move.")

    if m_end is not None:
        typical_gini = this_year["gini"].median()
        low_years = m_end["buy_m2"] * size / 26_000
        st.subheader(f"And that is for the average earner. Milan's Gini is "
                     f"{m_end['gini']:.2f} (typical comune {typical_gini:.2f}): "
                     f"{m_end['share_below_26k']:.0%} of its taxpayers declare under 26,000 €, "
                     f"and for them {size} m² costs about {low_years:.0f} years of income.")
        left, right = st.columns([3, 2])
        with left:
            fig, ax = figure(8, 5)
            plots.plot_compare_bars(ax, inequality.brackets_from_panel(m_end.to_frame().T),
                                    inequality.brackets_from_panel(this_year), "Milan",
                                    xlabel="% of taxpayers", horizontal=False)
            ax.set_xlabel("Total income bracket (€ per year)")
            st.pyplot(fig)
        with right:
            fig, ax = figure(5, 5)
            plots.plot_lorenz(ax, {"Milan": inequality.lorenz_from_panel(m_end.to_frame().T),
                                   "Italy": inequality.lorenz_from_panel(this_year)})
            st.pyplot(fig)
        milan_b = inequality.brackets_from_panel(m_end.to_frame().T)
        italy_b = inequality.brackets_from_panel(this_year)
        top = list(inequality.INCOME_BRACKETS)[-3:]            # above 55,000 €
        st.caption(f"Above 55,000 €: {milan_b[top].sum():.0f}% of Milan's taxpayers, "
                   f"{italy_b[top].sum():.0f}% in Italy. Under 26,000 €: "
                   f"{m_end['share_below_26k']:.0%} in Milan. The Lorenz curve sums the "
                   "brackets up in one number, the Gini.")

    # --- Chapter 3: two kinds of unaffordable -------------------------------------
    st.header("3. Two kinds of unaffordable")
    top10 = this_year.nlargest(10, "years_wage").set_index("label")["years_wage"]
    milan_now = city_row(MILAN_CODE, year)
    big_labels = [labels.get(code) for code in BIG_CITIES]
    no_city = not any(label in big_labels for label in top10.index)
    st.subheader(("The least affordable places are not big cities" if no_city
                  else "The least affordable places")
                 + f": in {top10.index[0]}, {size} m² costs {top10.iloc[0]:.0f} years of a "
                 "local wage.")
    fig, ax = figure(9, 4.5)
    plots.plot_ranking(ax, top10, fmt="{:.0f}",
                       xlabel=f"Years of the local average wage for {size} m² ({year})",
                       reference=None if milan_now is None
                       else (milan_now["years_wage"], "Milan"),
                       highlight=big_labels)
    st.pyplot(fig)
    st.caption(f"Only comuni with at least {min_taxpayers:,} taxpayers: move the slider in the "
               "sidebar to 0 to see the tiny resorts too.")
    fit = stats.elasticity(this_year["mean_wage"], this_year["buy_m2"])
    st.subheader(f"Richer places are not cheaper: prices rise {fit['slope']:.2f}% for "
                 "every 1% of wage.")
    top = this_year.nlargest(3, "years_wage")["comune"].tolist()
    fig, ax = figure(10, 6)
    plots.plot_wage_price(ax, this_year, label_cities=list(plots.BIG_CITIES) + top,
                          title=f"{year}: red = more than 10 years of wage")
    st.pyplot(fig)
    naples = city_row("063049", year)
    if naples is not None and milan_now is not None:
        saves = naples["years_wage"] < 0.8 * milan_now["years_wage"]
        persona(f"Moving south {'would help' if saves else 'would not save'} {PERSONA}: "
                f"in Naples a local wage needs "
                f"{naples['years_wage']:.1f} years for {size} m², in Milan "
                f"{milan_now['years_wage']:.1f}."
                + ("" if saves else " Cheaper homes come with lower wages."))
    st.caption(f"Job magnets like Milan price out their own workers. Tourist and ski towns "
               f"({', '.join(name.title() for name in top)}) are priced for buyers from "
               f"elsewhere: local wages explain little of prices (R² {fit['r2']:.2f}).")

    # --- Chapter 4: renters -------------------------------------------------------
    st.header("4. Renters don't get the good news")
    rho = stats.spearman(moved["buy_change_pct"], moved["rent_change_pct"])
    if len(moved) >= 5:
        groups = stats.quintile_medians(moved, "buy_change_pct",
                                        ["buy_change_pct", "rent_change_pct"])
        low, high = groups.iloc[0], groups.iloc[-1]
        if low["rent_change_pct"] > low["buy_change_pct"] and \
                high["rent_change_pct"] > high["buy_change_pct"]:
            st.subheader("Where prices fell, rents fell less; where prices rose, rents "
                         "rose more.")
        else:
            st.subheader(f"Rents moved with prices: {pct(low['rent_change_pct'])} where "
                         f"prices fell most, {pct(high['rent_change_pct'])} where they rose "
                         "most.")
        fig, ax = figure(10, 4.5)
        plots.plot_quintile_bars(ax, groups)
        ax.set_xlabel("Comuni in five equal groups by their price change")
        st.pyplot(fig)
    examples = []
    for code in [MILAN_CODE, "063049"]:
        before, after = city_row(code, START), city_row(code, END)
        if before is not None and after is not None:
            examples.append(f"in {BIG_CITIES[code]} from {before['rent_share_pct']:.0f}% to "
                            f"{after['rent_share_pct']:.0f}%")
    st.caption(f"Spearman rho between price and rent changes: {rho['rho']:+.2f}. "
               f"Rent for {size} m² as a share of the average wage went "
               + "; ".join(examples) + ". The decade helped people who could buy, "
               "not people who rent.")
    if m_start is not None and m_end is not None:
        persona(f"If {PERSONA} rents instead, {size} m² in Milan takes "
                f"{m_end['rent_share_pct']:.0f}% of the wage, against "
                f"{m_start['rent_share_pct']:.0f}% in {START}, and nothing goes toward "
                "a down payment.")

    # --- Closing -------------------------------------------------------------------
    if m_end is not None:
        need = metrics.salary_needed(m_end["buy_m2"], m_end["rate_pct"], size_m2=size)
        down = metrics.down_payment(m_end["buy_m2"], size)
        st.header("And you?")
        st.subheader(f"To buy {size} m² in Milan at {END} rates you need about "
                     f"{need / 1000:,.0f}k € gross a year, plus a {down / 1000:,.0f}k € "
                     "down payment.")
        gap = need - m_end["mean_wage"]
        persona(f"With {m_end['mean_wage'] / 1000:,.0f}k € a year: "
                + ("enough for the bank, if the savings are there."
                   if gap <= 0 else f"{gap / 1000:,.0f}k € a year short."))
    st.page_link(SALARY_PAGE, label="What about your salary? →")


# ---------------------------------------------------------------------------
# Page 2: where can I afford a home?
# ---------------------------------------------------------------------------
def page_salary():
    """Enter a salary: where could a bank lend enough, and what would it cost?"""
    st.title("Where can I afford a home?")
    col1, col2, col3 = st.columns(3)
    salary = col1.number_input("Your gross salary (€ per year)", 10_000, 200_000, 30_000,
                               step=1_000)
    rate = col2.slider("Mortgage rate (% per year)", 0.5, 8.0, rate_now, step=0.1)
    limit = col3.slider("Highest payment / monthly salary (%)", 20, 50, MORTGAGE_LIMIT_PCT)
    st.caption("Wages are gross; banks look at net income, so a real bank would be stricter "
               "than this page. Notary fees and taxes (about 10%) come on top of the "
               "down payment.")

    mine = this_year.assign(
        your_years=metrics.years_of_pay(this_year["buy_m2"], salary, size),
        your_share_pct=metrics.mortgage_share(this_year["buy_m2"], rate, salary, size_m2=size),
    )
    affordable = mine[mine["your_share_pct"] <= limit]
    codes = labels.index.tolist()
    code = st.selectbox("Compare with a comune", codes, format_func=labels.get,
                        index=codes.index(MILAN_CODE) if MILAN_CODE in codes else 0)
    row = city_row(code, year)

    col1, col2, col3 = st.columns(3)
    col1.metric("Comuni within your budget", f"{len(affordable) / len(mine):.0%}",
                f"{len(affordable)} of {len(mine)}", delta_color="off")
    col2.metric("People living in those comuni",
                f"{affordable['taxpayers'].sum() / mine['taxpayers'].sum():.0%}")
    if row is not None:
        need = metrics.salary_needed(row["buy_m2"], rate, limit, size_m2=size)
        col3.metric(f"Salary needed in {labels[code]}", f"{need:,.0f} €",
                    f"average employee earns {row['mean_wage']:,.0f} €", delta_color="off")
        payment = metrics.mortgage_payment(row["buy_m2"] * size * LOAN_TO_VALUE, rate)
        rent = row["rent_m2"] * size
        down = metrics.down_payment(row["buy_m2"], size)
        st.write(f"In {labels[code]}, for {size} m²: **mortgage {payment:,.0f} € a month** "
                 f"vs **rent {rent:,.0f} € a month**. Down payment **{down:,.0f} €**, that is "
                 f"{metrics.down_payment_years(row['buy_m2'], row['mean_wage'], size):.1f} "
                 "years of the average wage there.")
    st.write("The largest comuni within your budget")
    st.dataframe(affordable.nlargest(25, "taxpayers")[
        ["label", "region", "buy_m2", "your_years", "your_share_pct"]].round(1),
        hide_index=True)
    show_map(mine, "your_share_pct", f"Payment as % of your salary ({year})", vmax=60,
             key="map_salary")


# ---------------------------------------------------------------------------
# Page 3: my comune
# ---------------------------------------------------------------------------
def page_comune():
    """A report card for one comune, written as sentences."""
    st.title("My comune")
    codes = labels.index.tolist()
    code = st.selectbox("Comune", codes, format_func=labels.get,
                        index=codes.index(MILAN_CODE) if MILAN_CODE in codes else 0)
    row = city_row(code, year)
    if row is None:
        st.info(f"No price or income for {labels[code]} in {year}.")
        return

    italy = metrics.weighted_median(this_year["years_wage"], this_year["taxpayers"])
    rank = (this_year["years_wage"] < row["years_wage"]).mean()
    change = changes_raw[changes_raw["istat_code"] == code]
    text = (f"In **{labels[code]}** an average employee needs **{row['years_wage']:.1f} "
            f"years** of gross wage for {size} m² (Italy: {italy:.1f}), more than in "
            f"**{rank:.0%}** of comuni. ")
    if not change.empty and pd.notna(change.iloc[0]["wage_change_pct"]):
        c = change.iloc[0]
        verdict = "got harder" if c["buy_change_pct"] > c["wage_change_pct"] else "got easier"
        text += (f"Since {START} prices changed by **{pct(c['buy_change_pct'])}** and wages "
                 f"by **{pct(c['wage_change_pct'])}**, so it **{verdict}**. ")
    text += (f"A mortgage takes **{row['mortgage_share_pct']:.0f}%** of the wage. Renting "
             f"the same flat costs **{row['rent_m2'] * size:,.0f} €** a month.")
    st.info(text)

    share = row["mortgage_share_pct"]
    light = "🟢 under 25%" if share < 25 else "🟡 25–35%" if share <= 35 else "🔴 over 35%"
    st.write(f"Mortgage payment / wage: {light}.")
    premium = centre_ratio(code)
    if premium is not None:
        st.write(f"Living in the centre here costs **{premium:.2f}×** the periphery.")
    st.write(f"Income inequality (Gini): **{row['gini']:.2f}**, typical comune "
             f"{this_year['gini'].median():.2f}.")

    who_lives_here(code, row)

    st.subheader("Mortgage calculator")
    rate = st.slider("Mortgage rate (% per year)", 0.5, 8.0, float(row["rate_pct"]), step=0.1)
    loan = row["buy_m2"] * size * LOAN_TO_VALUE
    st.write(f"Loan of {loan:,.0f} € ({LOAN_TO_VALUE:.0%} of the price) over "
             f"{MORTGAGE_YEARS} years: **{metrics.mortgage_payment(loan, rate):,.0f} € a "
             f"month**, **{metrics.mortgage_share(row['buy_m2'], rate, row['mean_wage'], size_m2=size):.0f}%** "
             "of the average gross monthly wage.")
    with st.expander(f"The numbers, {START} and {END}"):
        rows = panel[panel["istat_code"] == code].set_index("year")
        st.dataframe(rows[["buy_m2", "rent_m2", "mean_wage", "years_wage", "rate_pct",
                           "mortgage_share_pct", "rent_share_pct", "gini"]].round(2))


def who_lives_here(code, row):
    """The notebook 01 charts for one comune: income types, brackets, its place in Italy."""
    st.subheader("Who lives here")
    if "freq_type_Employees" not in panel.columns:
        st.warning("These charts need the income-type columns: run "
                   "'python scripts/build_dataset.py' again, then restart the app.")
        return
    name = labels[code]
    local_types = inequality.types_from_panel(row.to_frame().T)
    italy_types = inequality.types_from_panel(this_year)
    fig, (ax_share, ax_avg) = plt.subplots(1, 2, figsize=(12, 4.5))
    plots.plot_compare_bars(ax_share, local_types["pct_taxpayers"],
                            italy_types["pct_taxpayers"], name,
                            xlabel="% of taxpayers with this income")
    ax_share.set_title("Who earns what", loc="left")
    plots.plot_compare_bars(ax_avg, local_types["avg_income"] / 1000,
                            italy_types["avg_income"] / 1000, name,
                            xlabel="Average income per person who has it (thousand €)")
    ax_avg.set_title("How much they earn", loc="left")
    ax_avg.get_legend().remove()                      # one legend is enough
    fig.tight_layout()
    st.pyplot(fig)
    st.caption("One person can have more than one type (a wage and a flat), so the shares "
               "do not add up to 100%. Owners of buildings are mostly homeowners.")

    fig, ax = figure(10, 4)
    plots.plot_compare_bars(ax, inequality.brackets_from_panel(row.to_frame().T),
                            inequality.brackets_from_panel(this_year), name,
                            xlabel="% of taxpayers", horizontal=False)
    ax.set_xlabel(f"Total income bracket (€ per year), {year}")
    st.pyplot(fig)

    left, right = st.columns(2)
    with left:
        fig, ax = figure(6, 4.5)
        plots.plot_histogram(ax, this_year["gini"], marker=(row["gini"], name),
                             xlabel="Gini coefficient (0 = everybody earns the same)")
        st.pyplot(fig)
    with right:
        fig, ax = figure(6, 4.5)
        plots.plot_gini_vs_income(ax, this_year, highlight=(code, name))
        st.pyplot(fig)
    richer = (this_year["mean_income"] > row["mean_income"]).mean()
    more_unequal = (this_year["gini"] > row["gini"]).mean()
    st.caption(f"{richer:.1%} of comuni have a higher average income and {more_unequal:.1%} "
               f"are more unequal. Comuni with at least {min_taxpayers:,} taxpayers, {year}.")


def centre_ratio(code):
    """Centre (B) / periphery (D) median price of one comune in the chosen year, or None."""
    table = cleaning.centre_premium(zones[zones["istat_code"] == code], year)
    return float(table["premium"].iloc[0]) if len(table) else None


# ---------------------------------------------------------------------------
# Page 4: method and caveats
# ---------------------------------------------------------------------------
def page_method():
    """The checks behind the story: sources, choices, limitations."""
    st.title("Method & caveats")
    st.markdown(f"**Sources.** OMI quotations (Agenzia delle Entrate), second half of {START} "
                f"and {END}; MEF IRPEF returns, tax years {START} and {END}; ISTAT list of "
                "comuni and boundaries (2025); ECB mortgage rate and HICP inflation.")

    # Same-zone comparison, computed
    zone_sets = zones.groupby(["istat_code", "year"])["zone"].agg(frozenset).unstack()
    both = zone_sets.dropna()
    redrawn = (both[START] != both[END]).mean() if len(both) else float("nan")
    turin = "001272"
    sentence = ""
    t_before, t_after = city_row(turin, START), city_row(turin, END)
    t_change = changes_raw[changes_raw["istat_code"] == turin]
    if t_before is not None and t_after is not None and not t_change.empty:
        all_zones = (t_after["buy_m2"] / t_before["buy_m2"] - 1) * 100
        sentence = (f" Turin went from {int(t_before['n_zones'])} to {int(t_after['n_zones'])} "
                    f"zones: {all_zones:+.1f}% with all zones, "
                    f"{t_change.iloc[0]['buy_change_pct']:+.1f}% with the same zones.")
    st.markdown(f"**Same-zone comparison.** OMI redraws its zones ({redrawn:.0%} of comuni "
                f"changed their zone list), so a change compares each zone with itself."
                + sentence)

    # Simpson's paradox, computed
    by_fascia = zones[zones["year"] == year].groupby("fascia")["buy_mid"].median()
    if {"B", "C"} <= set(by_fascia.index) and by_fascia["B"] < by_fascia["C"]:
        st.markdown(f"**Simpson's paradox.** Across Italy the centre looks cheaper than the "
                    f"semi-centre ({by_fascia['B']:,.0f} vs {by_fascia['C']:,.0f} €/m²), "
                    "because most villages have only a centre zone; inside each city the "
                    "centre is the most expensive. That is why prices are compared within "
                    "comuni.")

    mix = income_mix.pivot_table(index="income_type", columns="year", values="pct_taxpayers")
    if "Owners of buildings" in mix.index:
        st.markdown(f"**Owners of buildings.** {mix.loc['Owners of buildings', END]:.0f}% of "
                    "taxpayers declare income from buildings: mostly the cadastral income of "
                    "homes they own, not landlords.")

    # Worker gap (research question 3)
    gap = this_year["worker_gap"].median()
    rows = []
    for name, column in {"pensioners": "share_pensioners",
                         "owners of buildings (mostly homeowners)": "share_property_income",
                         "earning more than 75,000 €": "share_high_income"}.items():
        result = stats.spearman(this_year[column], this_year["worker_gap"])
        rows.append({"share of taxpayers who are": name, "Spearman rho": round(result["rho"], 2),
                     "p-value": f"{result['p_value']:.1e}"})
    if abs(gap - 1) < 0.02:
        verdict = "employees are about as well off as the average taxpayer"
    elif gap < 1:
        verdict = "employees are better off than the average taxpayer"
    else:
        verdict = "employees are worse off than the average taxpayer"
    st.markdown(f"**Is housing more or less affordable for employees?** Worker gap = years "
                f"of wage ÷ years of average income. Median {gap:.2f}: {verdict}. "
                "Linked to the local economy:")
    st.dataframe(pd.DataFrame(rows), hide_index=True)

    test = stats.group_difference(this_year, "years_wage", "macro_area")
    st.markdown(f"**Macro-areas.** Kruskal-Wallis test on years of wage: H = {test['h']:.0f}, "
                f"p-value = {test['p_value']:.1e}.")
    fig, ax = figure(10, 3)
    plots.plot_area_distribution(ax, this_year, xlabel=f"Years of wage for {size} m² ({year})")
    st.pyplot(fig)

    st.markdown("**Limitations.** OMI quotes react slowly and are not sale prices; many "
                "small comuni were not re-quoted at all (left out of the changes). Wages are "
                "gross and per earner, not per household. Only two years: a before/after "
                "comparison, not a trend. Comuni merged after 2014 changed code and are not "
                "compared. Correlations are not causes.")


SALARY_PAGE = st.Page(page_salary, title="Where can I afford a home?")
pages = st.navigation([
    st.Page(page_story, title="The story", default=True),
    SALARY_PAGE,
    st.Page(page_comune, title="My comune"),
    st.Page(page_method, title="Method & caveats"),
])
pages.run()
