"""
The project's charts as functions (matplotlib).

Moved from notebook 02. Each function draws on an ``ax`` it receives and returns it,
without ``plt.show()``. So the same chart works in a notebook (``plt.show()``), in a
saved figure (``fig.savefig``) and in Streamlit (``st.pyplot(fig)``), and two charts
can share one figure (e.g. 2014 above 2024).
"""

import numpy as np
import pandas as pd

from .config import FLAT_SIZE_M2

BLUE = "#2a6fdb"        # the data we focus on
GREY = "#c3c8d0"        # context
RED = "#d1495b"         # unaffordable / falling
LINE = "#888888"        # guide lines
BIG_CITIES = ["MILANO", "ROMA", "NAPOLI", "TORINO", "BOLOGNA"]


def _clean_axes(ax):
    """Remove the top and right borders (less ink, same information)."""
    ax.spines[["top", "right"]].set_visible(False)


def plot_wage_price(ax, data, title=None, threshold_years=10, label_cities=BIG_CITIES,
                    x_lim=None, y_lim=None):
    """
    Price vs wage per comune, log-log, with lines of equal "years of wage".

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    data : pandas.DataFrame
        Columns ``mean_wage``, ``buy_m2``, ``years_wage``, ``comune``.
    title : str, optional
        Panel title.
    threshold_years : float, optional
        Comuni above this many years are drawn in red.
    label_cities : list of str, optional
        OMI names (upper case) to label.
    x_lim, y_lim : tuple, optional
        Axis limits (thousand €; €/m²). Pass the same limits to compare two panels.

    Returns
    -------
    matplotlib.axes.Axes
    """
    data = data.dropna(subset=["mean_wage", "buy_m2"])
    wage = data["mean_wage"] / 1000
    colors = np.where(data["years_wage"] > threshold_years, RED, BLUE)
    ax.scatter(wage, data["buy_m2"], s=8, alpha=0.4, c=colors, linewidths=0)

    x_lim = x_lim or (wage.min() * 0.95, wage.max() * 1.05)
    y_lim = y_lim or (data["buy_m2"].min() * 0.9, data["buy_m2"].max() * 1.1)
    # price = years × wage / size: a straight line on log-log axes
    grid = np.linspace(*x_lim, 50)
    for years in [3, 5, 10, 20]:
        line = years * grid * 1000 / FLAT_SIZE_M2
        ax.plot(grid, line, color=LINE, linewidth=0.8, linestyle="--")
        ax.annotate(f"{years} years", (grid[-1], line[-1]), xytext=(3, 0),
                    textcoords="offset points", fontsize=8, color="#666", va="center")

    for _, row in data[data["comune"].isin(label_cities)].iterrows():
        ax.annotate(row["comune"].title(), (row["mean_wage"] / 1000, row["buy_m2"]),
                    xytext=(4, 4), textcoords="offset points", fontsize=8)

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks([10, 15, 20, 25, 30, 40, 50], ["10", "15", "20", "25", "30", "40", "50"])
    ax.set_yticks([300, 500, 1000, 2000, 5000, 10000],
                  ["300", "500", "1,000", "2,000", "5,000", "10,000"])
    ax.minorticks_off()
    ax.set_xlim(x_lim)                          # after set_xticks, which widens the axis
    ax.set_ylim(y_lim)
    ax.set_xlabel("Average employee wage (thousand € per year, log scale)")
    ax.set_ylabel("Price of ordinary homes (€/m², log scale)")
    if title:
        ax.set_title(title, loc="left", fontsize=11)
    _clean_axes(ax)
    return ax


def plot_change_histogram(ax, change_pct, inflation=None, clip=(-60, 100)):
    """
    Histogram of price changes per comune, with 0 and inflation marked.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    change_pct : pandas.Series
        Change in percent, one value per comune.
    inflation : float, optional
        Inflation over the same period, as a fraction (e.g. 0.224).
    clip : tuple, optional
        Extreme values are put in the first/last bin.

    Returns
    -------
    matplotlib.axes.Axes
    """
    ax.hist(change_pct.dropna().clip(*clip), bins=80, color=BLUE, edgecolor="white")
    ax.axvline(0, color="black", linewidth=1)
    if inflation is not None:
        ax.axvline(inflation * 100, color=RED, linestyle="--",
                   label=f"Inflation (HICP): {inflation:.0%}")
        ax.legend(frameon=False)
    ax.set_xlabel(f"Change in price per m² (%, nominal, clipped at {clip[0]}/+{clip[1]})")
    ax.set_ylabel("Number of comuni")
    _clean_axes(ax)
    return ax


def plot_group_bars(ax, values, fmt="%+.1f%%", xlabel=""):
    """
    Horizontal bars, one per group (e.g. median change per region), value written.

    Red bars are negative, blue positive, grey exactly 0 (labelled, so a 0 is not
    mistaken for a missing group).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    values : pandas.Series
        Index = group names, values = numbers.
    fmt : str, optional
        Format of the labels.
    xlabel : str, optional
        Label of the x axis.

    Returns
    -------
    matplotlib.axes.Axes
    """
    values = values.sort_values()
    colors = [RED if v < 0 else BLUE if v > 0 else GREY for v in values]
    bars = ax.barh(values.index, values.to_numpy(), color=colors)
    ax.bar_label(bars, fmt=fmt, padding=3, fontsize=8)
    ax.margins(x=0.15)
    ax.axvline(0, color="black", linewidth=1)
    ax.set_xlabel(xlabel)
    _clean_axes(ax)
    return ax


def plot_quintile_bars(ax, quintiles, first="buy_change_pct", second="rent_change_pct",
                       labels=("price to buy", "rent")):
    """
    Two bars per group: e.g. median price change and median rent change per fifth.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    quintiles : pandas.DataFrame
        Output of ``stats.quintile_medians`` (index = intervals).
    first, second : str, optional
        The two columns to draw.
    labels : tuple of str, optional
        Legend labels.

    Returns
    -------
    matplotlib.axes.Axes
    """
    x = np.arange(len(quintiles))
    width = 0.38
    bars_1 = ax.bar(x - width / 2, quintiles[first], width, color=GREY, label=labels[0])
    bars_2 = ax.bar(x + width / 2, quintiles[second], width, color=BLUE, label=labels[1])
    ax.bar_label(bars_1, fmt="%+.0f%%", padding=3, fontsize=9)
    ax.bar_label(bars_2, fmt="%+.0f%%", padding=3, fontsize=9)
    ax.axhline(0, color="#444", linewidth=1)
    ax.set_xticks(x, [f"{iv.left:.0f}% to {iv.right:.0f}%" for iv in quintiles.index])
    ax.set_ylabel("Median change (%, nominal)")
    ax.legend(frameon=False)
    ax.margins(y=0.15)
    _clean_axes(ax)
    return ax


def plot_area_distribution(ax, data, column="years_wage", group="macro_area",
                           xlabel="Years of wage for the flat"):
    """
    Box plot of a measure per group (e.g. macro-area), to go with Kruskal-Wallis.

    Each box shows the middle half of the comuni (from the 25th to the 75th
    percentile) with a line at the median; the whiskers reach the last comune within
    1.5 box-lengths; the dots beyond them are outliers. Groups are sorted by median.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    data : pandas.DataFrame
        Has ``column`` and ``group``.
    column : str, optional
        The measure.
    group : str, optional
        The groups, one box each.
    xlabel : str, optional
        Label of the x axis.

    Returns
    -------
    matplotlib.axes.Axes
    """
    data = data.dropna(subset=[column, group])          # boxplot does not skip NaN
    order = data.groupby(group)[column].median().sort_values().index
    values = [data.loc[data[group] == name, column].to_numpy() for name in order]
    ax.boxplot(values, orientation="horizontal", tick_labels=list(order), widths=0.6,
               patch_artist=True,
               boxprops={"facecolor": BLUE, "alpha": 0.35, "edgecolor": BLUE},
               medianprops={"color": BLUE, "linewidth": 2},
               flierprops={"marker": "o", "markersize": 2, "alpha": 0.4,
                           "markeredgecolor": LINE})
    ax.set_xlabel(xlabel)
    _clean_axes(ax)
    return ax


def plot_map(ax, geo, values, column, cmap="RdYlBu_r", vmax=None, legend_label=""):
    """
    Choropleth map of the comuni (comuni without a value in light grey).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    geo : geopandas.GeoDataFrame
        Output of ``io_geo.load_boundaries`` (``istat_code``, ``geometry``).
    values : pandas.DataFrame
        Has ``istat_code`` and ``column``.
    column : str
        The value to colour by, e.g. ``"years_wage"``.
    cmap : str, optional
        Matplotlib colour map.
    vmax : float, optional
        Top of the colour scale (values above get the darkest colour).
    legend_label : str, optional
        Label of the colour bar.

    Returns
    -------
    matplotlib.axes.Axes
    """
    shapes = geo.merge(values[["istat_code", column]], on="istat_code", how="left")
    shapes.plot(column=column, ax=ax, cmap=cmap, vmax=vmax, linewidth=0,
                legend=True, legend_kwds={"label": legend_label, "shrink": 0.6},
                missing_kwds={"color": "#eeeeee"})
    ax.set_axis_off()
    return ax


FASCIA_LABELS = {"B": "Centre", "C": "Semi-centre", "D": "Periphery", "E": "Suburban",
                 "R": "Rural"}


def plot_change_vs_change(ax, changes, highlight=None, highlight_label="", labels=None,
                          clip=(-40, 80)):
    """
    Price change vs wage change per comune, with the line where they are equal.

    Above the line, prices grew faster than wages: homes got harder to buy.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    changes : pandas.DataFrame
        Columns ``wage_change_pct``, ``buy_change_pct``, ``istat_code``.
    highlight : pandas.Series of bool, optional
        Comuni drawn in red (e.g. within 30 km of Milan).
    highlight_label : str, optional
        Legend text for the red dots.
    labels : dict, optional
        ``{istat_code: name}`` of comuni to label.
    clip : tuple, optional
        Extreme values are drawn at the edge.

    Returns
    -------
    matplotlib.axes.Axes
    """
    data = changes.dropna(subset=["wage_change_pct", "buy_change_pct"])
    x = data["wage_change_pct"].clip(*clip)
    y = data["buy_change_pct"].clip(*clip)
    red = highlight.reindex(data.index, fill_value=False) if highlight is not None \
        else np.zeros(len(data), dtype=bool)
    ax.scatter(x[~red], y[~red], s=6, alpha=0.3, color=GREY, linewidths=0,
               label="other comuni")
    if red.any():
        ax.scatter(x[red], y[red], s=14, alpha=0.8, color=RED, linewidths=0,
                   label=highlight_label)
    ax.plot(clip, clip, color="#444", linewidth=1, linestyle="--")
    ax.annotate("prices grew faster than wages: harder", (clip[0] + 2, clip[1] - 6),
                fontsize=9, color="#444")
    ax.annotate("wages grew faster: easier", (clip[1] - 2, clip[0] + 3), fontsize=9,
                color="#444", ha="right")
    for code, name in (labels or {}).items():
        row = data[data["istat_code"] == code]
        if not row.empty:
            px, py = x[row.index[0]], y[row.index[0]]
            ax.scatter(px, py, s=30, color="black", zorder=3)
            ax.annotate(name, (px, py), xytext=(4, 4), textcoords="offset points", fontsize=8)
    ax.axhline(0, color=LINE, linewidth=0.8)
    ax.axvline(0, color=LINE, linewidth=0.8)
    ax.set_xlabel("Change in the average employee wage, 2014 → 2024 (%)")
    ax.set_ylabel("Change in the house price, same zones (%)")
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 0.88), markerscale=2)
    _clean_axes(ax)
    return ax


def plot_city_dumbbell(ax, table, before, after, labels=("2014", "2024")):
    """
    One row per city: a dot for each year joined by an arrow (got better or worse).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    table : pandas.DataFrame
        Index = city names; columns ``before`` and ``after``.
    before, after : str
        The two columns.
    labels : tuple of str, optional
        Legend labels of the two dots.

    Returns
    -------
    matplotlib.axes.Axes
    """
    table = table.sort_values(after)
    y = np.arange(len(table))
    for i, (start, end) in enumerate(zip(table[before], table[after])):
        color = RED if end > start else BLUE
        ax.annotate("", xy=(end, i), xytext=(start, i),
                    arrowprops={"arrowstyle": "->", "color": color, "linewidth": 2})
    ax.scatter(table[before], y, s=40, color=GREY, zorder=3, label=labels[0])
    ax.scatter(table[after], y, s=40, color="black", zorder=3, label=labels[1])
    ax.set_yticks(y, table.index)
    ax.legend(frameon=False, loc="lower right")
    _clean_axes(ax)
    return ax


def plot_paired_bars(ax, table, first, second, labels, fmt="%+.0f%%"):
    """
    Two bars per group (e.g. price and rent change per distance band), value written.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    table : pandas.DataFrame
        Index = groups (x axis), columns ``first`` and ``second``.
    first, second : str
        The two columns.
    labels : tuple of str
        Legend labels.
    fmt : str, optional
        Format of the values.

    Returns
    -------
    matplotlib.axes.Axes
    """
    x = np.arange(len(table))
    width = 0.38
    bars_1 = ax.bar(x - width / 2, table[first], width, color=GREY, label=labels[0])
    bars_2 = ax.bar(x + width / 2, table[second], width, color=BLUE, label=labels[1])
    ax.bar_label(bars_1, fmt=fmt, padding=3, fontsize=9)
    ax.bar_label(bars_2, fmt=fmt, padding=3, fontsize=9)
    ax.axhline(0, color="#444", linewidth=1)
    ax.set_xticks(x, [str(i) for i in table.index])
    ax.legend(frameon=False)
    ax.margins(y=0.15)
    _clean_axes(ax)
    return ax


def plot_mortgage_steps(ax, steps, limit=None):
    """
    Waterfall of the mortgage share: start, then each cause added in turn.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    steps : pandas.Series
        Output of ``metrics.mortgage_steps`` (index: start, + price, + rate, + wage).
    limit : float, optional
        A bank's usual limit (%), drawn as a dashed line.

    Returns
    -------
    matplotlib.axes.Axes
    """
    values = steps.to_numpy()
    x = np.arange(len(values))
    bottoms = np.r_[0, values[:-1]]
    heights = values - bottoms
    heights[0] = values[0]
    colors = [GREY] + [RED if h > 0 else BLUE for h in heights[1:]]
    bars = ax.bar(x, heights, bottom=bottoms, color=colors, width=0.6)
    ax.bar_label(bars, labels=[f"{v:.0f}%" for v in values], padding=3, fontsize=10)
    if limit is not None:
        ax.axhline(limit, color="#444", linestyle="--", linewidth=1)
        ax.annotate(f"usual bank limit {limit}%", (x[-1] + 0.35, limit), va="bottom",
                    ha="right", fontsize=8, color="#444")
    ax.set_xticks(x, steps.index)
    ax.set_ylabel("Mortgage payment / monthly wage (%)")
    ax.set_ylim(0, max(values.max(), limit or 0) * 1.2)
    _clean_axes(ax)
    return ax


def plot_comune_profile(ax, zones):
    """
    Price of every zone of one comune, grouped by position (centre -> rural).

    Moved from notebook 02: one dot per zone, a bar for the median of each position,
    and the median as a % of the centre.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    zones : pandas.DataFrame
        Rows of ``omi_zones.csv`` for one comune and year (``fascia``, ``buy_mid``).

    Returns
    -------
    matplotlib.axes.Axes
    """
    fasce = [f for f in FASCIA_LABELS if f in set(zones["fascia"])]
    summary = zones.groupby("fascia")["buy_mid"].agg(["count", "median"]).reindex(fasce)
    centre = summary.loc["B", "median"] if "B" in fasce else np.nan
    x = np.arange(len(fasce))
    bars = ax.bar(x, summary["median"], color=BLUE, width=0.6, alpha=0.35)
    labels = [f"{m:,.0f}" + (f"\n({m / centre:.0%} of centre)" if centre == centre else "")
              for m in summary["median"]]
    ax.bar_label(bars, labels=labels, padding=3, fontsize=8, color="#444")
    rng = np.random.default_rng(0)                    # fixed jitter: same picture every run
    for i, fascia in enumerate(fasce):
        prices = zones.loc[zones["fascia"] == fascia, "buy_mid"].dropna()
        ax.scatter(i + rng.uniform(-0.18, 0.18, len(prices)), prices, s=24, color=BLUE,
                   edgecolor="white", linewidth=0.8, zorder=3)
    ax.set_xticks(x, [f"{FASCIA_LABELS[f]}\n{int(n)} zone{'s' if n != 1 else ''}"
                      for f, n in zip(fasce, summary["count"])])
    ax.set_ylabel("Price to buy (€/m²)")
    ax.set_ylim(0, zones["buy_mid"].max() * 1.25)
    _clean_axes(ax)
    return ax


def plot_share_bars(ax, shares, fmt="{:.0%}", xlabel=""):
    """
    Horizontal bars of shares, in the given order, value written.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    shares : pandas.Series
        Index = labels (drawn top to bottom), values between 0 and 1.
    fmt : str, optional
        Format of the labels.
    xlabel : str, optional
        Label of the x axis.

    Returns
    -------
    matplotlib.axes.Axes
    """
    y = np.arange(len(shares))[::-1]
    bars = ax.barh(y, shares.to_numpy(), color=BLUE, height=0.6)
    ax.bar_label(bars, labels=[fmt.format(v) for v in shares], padding=3, fontsize=9)
    ax.set_yticks(y, shares.index)
    ax.set_xlim(0, max(shares.max() * 1.2, 0.01))
    ax.set_xticks([])
    ax.set_xlabel(xlabel)
    _clean_axes(ax)
    ax.spines["bottom"].set_visible(False)
    return ax


def plot_income_mix(ax, mix, before, after, column="pct_taxpayers", order=None):
    """
    Share of taxpayers with each type of income, two years side by side.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    mix : pandas.DataFrame
        ``income_mix.csv``: ``year``, ``income_type``, ``pct_taxpayers``, ``pct_income``.
    before, after : int
        The two years.
    column : str, optional
        ``pct_taxpayers`` or ``pct_income``.
    order : list, optional
        Income types from bottom to top; by default sorted by the second year.

    Returns
    -------
    matplotlib.axes.Axes
    """
    table = mix.pivot_table(index="income_type", columns="year", values=column)
    table = table.sort_values(after) if order is None else table.reindex(order)
    y = np.arange(len(table))
    height = 0.38
    ax.barh(y - height / 2, table[before], height, color=GREY, label=str(before))
    bars = ax.barh(y + height / 2, table[after], height, color=BLUE, label=str(after))
    ax.bar_label(bars, fmt="%.0f%%", padding=3, fontsize=8)
    ax.set_yticks(y, table.index)
    ax.set_xlabel("% of taxpayers with this type of income" if column == "pct_taxpayers"
                  else "% of all income from this type")
    ax.legend(frameon=False, loc="lower right")
    _clean_axes(ax)
    return ax


def plot_lorenz(ax, curves):
    """
    Lorenz curves: cumulative share of income against cumulative share of taxpayers.

    Moved from notebook 01. The further a curve bends below the diagonal, the more
    unequal the incomes.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    curves : dict
        ``{label: (x, y, gini)}``, e.g. from ``inequality.lorenz_from_panel``.

    Returns
    -------
    matplotlib.axes.Axes
    """
    colors = [BLUE, LINE, RED]
    for (label, (x, y, gini)), color in zip(curves.items(), colors):
        ax.plot(x * 100, y * 100, marker="o", markersize=4, color=color,
                label=f"{label} (Gini {gini:.2f})")
    ax.plot([0, 100], [0, 100], "k--", linewidth=1, label="everybody earns the same")
    ax.set_xlabel("Cumulative % of taxpayers (poorest first)")
    ax.set_ylabel("Cumulative % of income")
    ax.legend(frameon=False)
    _clean_axes(ax)
    return ax


def plot_ranking(ax, values, fmt="{:.0f}", xlabel="", reference=None, highlight=()):
    """
    Horizontal bars of a ranking (first item on top), each value written at its end.

    Used for "the 10 least affordable comuni" and "years of wage by zone type".

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    values : pandas.Series
        Index = labels (drawn top to bottom), values = what is ranked.
    fmt : str, optional
        Format of the written values.
    xlabel : str, optional
        Label of the x axis.
    reference : tuple, optional
        ``(value, text)``: a dashed vertical line for comparison, e.g. Milan.
    highlight : iterable, optional
        Labels drawn in red instead of blue.

    Returns
    -------
    matplotlib.axes.Axes
    """
    y = np.arange(len(values))[::-1]
    colors = [RED if label in set(highlight) else BLUE for label in values.index]
    bars = ax.barh(y, values.to_numpy(), color=colors, height=0.6)
    ax.bar_label(bars, labels=[fmt.format(v) for v in values], padding=3, fontsize=9)
    ax.set_yticks(y, values.index)
    right = values.max()
    if reference is not None:
        ax.axvline(reference[0], color="#444", linewidth=1, linestyle="--")
        ax.annotate(reference[1], (reference[0], y.max() + 0.6), xytext=(3, 0),
                    textcoords="offset points", fontsize=9, color="#444", va="bottom")
        right = max(right, reference[0])
    ax.set_xlim(0, right * 1.15)
    ax.set_ylim(-0.6, len(values) + 0.2)
    ax.set_xlabel(xlabel)
    _clean_axes(ax)
    return ax


def plot_rate_history(ax, rates, years):
    """
    The monthly mortgage rate, with the yearly average of the compared years.

    Moved from notebook 03.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    rates : pandas.DataFrame
        Columns ``date`` (datetime) and ``rate_pct``.
    years : list of int
        Years whose average is drawn as a red segment (e.g. 2014 and 2024).

    Returns
    -------
    matplotlib.axes.Axes
    """
    ax.plot(rates["date"], rates["rate_pct"], color=BLUE, linewidth=2)
    yearly = rates.groupby(rates["date"].dt.year)["rate_pct"].mean()
    for year in years:
        if year in yearly.index:
            value = yearly[year]
            ax.hlines(value, pd.Timestamp(f"{year}-01-01"), pd.Timestamp(f"{year}-12-31"),
                      color=RED, linewidth=3)
            ax.annotate(f"{year}: {value:.2f}%", (pd.Timestamp(f"{year}-07-01"), value),
                        xytext=(0, 10), textcoords="offset points", ha="center", fontsize=9)
    low = rates.loc[rates["rate_pct"].idxmin()]
    ax.scatter(low["date"], low["rate_pct"], s=40, color="black", zorder=3)
    ax.annotate(f"lowest: {low['rate_pct']:.2f}% ({low['date']:%b %Y})",
                (low["date"], low["rate_pct"]), xytext=(0, -16), textcoords="offset points",
                ha="center", fontsize=9)
    ax.set_ylabel("Rate on new mortgages (% per year)")
    ax.set_ylim(0, rates["rate_pct"].max() * 1.2)
    _clean_axes(ax)
    return ax


def plot_compare_bars(ax, local, italy, name, xlabel="", horizontal=True, fmt="%.0f"):
    """
    One comune next to Italy, category by category (blue = the comune, grey = Italy).

    Moved from notebook 01 (``plot_income_types`` and ``plot_income_brackets``).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    local, italy : pandas.Series
        The same index (the categories, in the order to draw).
    name : str
        Name of the comune, for the legend.
    xlabel : str, optional
        Label of the value axis.
    horizontal : bool, optional
        Horizontal bars (long labels, e.g. income types) or vertical (brackets).
    fmt : str, optional
        Format of the values written on the comune's bars.

    Returns
    -------
    matplotlib.axes.Axes
    """
    pos = np.arange(len(local))
    width = 0.4
    if horizontal:
        bars = ax.barh(pos - width / 2, local.to_numpy(), width, color=BLUE, label=name)
        ax.barh(pos + width / 2, italy.to_numpy(), width, color=GREY, label="Italy")
        ax.set_yticks(pos, local.index)
        ax.invert_yaxis()                              # first category on top
        ax.set_xlabel(xlabel)
    else:
        bars = ax.bar(pos - width / 2, local.to_numpy(), width, color=BLUE, label=name)
        ax.bar(pos + width / 2, italy.to_numpy(), width, color=GREY, label="Italy")
        ax.set_xticks(pos, local.index)
        ax.set_ylabel(xlabel)
    ax.bar_label(bars, fmt=fmt, padding=2, fontsize=8)
    ax.legend(frameon=False, loc="best")
    _clean_axes(ax)
    return ax


def plot_histogram(ax, values, marker=None, xlabel="", bins=50):
    """
    Histogram across comuni, with the median comune and one comune marked.

    Moved from notebook 01 (``plot_mean_income_histogram`` and the Gini histogram).

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    values : pandas.Series
        One value per comune.
    marker : tuple, optional
        ``(value, text)`` of the comune to mark with a red line, e.g. Milan.
    xlabel : str, optional
        Label of the x axis.
    bins : int, optional
        Number of bars.

    Returns
    -------
    matplotlib.axes.Axes
    """
    values = values.dropna()
    ax.hist(values, bins=bins, color=BLUE, edgecolor="white")
    median = values.median()
    ax.axvline(median, color="black", linestyle="--", linewidth=1,
               label=f"median comune: {median:,.2f}" if median < 10
               else f"median comune: {median:,.0f}")
    if marker is not None:
        ax.axvline(marker[0], color=RED, linewidth=2, label=marker[1])
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Number of comuni")
    ax.legend(frameon=False)
    _clean_axes(ax)
    return ax


def plot_gini_vs_income(ax, data, highlight=None):
    """
    Average income against the Gini coefficient, one dot per comune.

    Moved from notebook 01: are richer comuni more unequal?

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Where to draw.
    data : pandas.DataFrame
        Columns ``mean_income``, ``gini`` and ``istat_code``.
    highlight : tuple, optional
        ``(istat_code, name)`` of a comune drawn in red and labelled.

    Returns
    -------
    matplotlib.axes.Axes
    """
    ax.scatter(data["mean_income"] / 1000, data["gini"], s=6, alpha=0.4, color=BLUE,
               linewidths=0)
    if highlight is not None:
        row = data[data["istat_code"] == highlight[0]]
        if not row.empty:
            x, y = row["mean_income"].iloc[0] / 1000, row["gini"].iloc[0]
            ax.scatter(x, y, s=50, color=RED, edgecolor="white", zorder=3)
            ax.annotate(highlight[1], (x, y), xytext=(5, 5), textcoords="offset points",
                        fontsize=9)
    ax.set_xlabel("Average taxable income (thousand €)")
    ax.set_ylabel("Gini coefficient")
    _clean_axes(ax)
    return ax
