"""
Loading and cleaning of the fund data.

Every function is explained and tried out step by step in
``notebooks/01_data_cleaning.ipynb``. This module only holds the definitions,
so that later notebooks can reuse them with a single import.

Two principles guide the cleaning.

1. Nothing is deleted silently. Problems that need a decision (gaps, odd
   prices) are *found* by ``find_*`` functions and inspected in the notebook.
   Only clear technical issues (duplicate rows, the unfinished current month)
   are removed automatically.
2. Funds that stop having prices are kept. Dropping them would make the past
   look better than it was (survivorship bias).
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

#: Folder with the CSV files. It is found from the location of this file
#: (src/data.py -> project root -> data), so it works from any working directory.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

#: Category names that mean the same thing. Each key is replaced by its value.
#: Extend it after looking at the list of base categories in the notebook.
CATEGORY_ALIASES: dict[str, str] = {
    "Europe": "Europa",
    "Renta fija": "Renta Fija"
}

#: Values of ``Categoria`` that actually mean "no category yet".
MISSING_CATEGORY_LABELS: tuple[str, ...] = ("Pendiente",)

#: Suffixes of ``Categoria`` that describe the management style.
#: ``Idx`` = index fund, ``Act`` = actively managed.
MANAGEMENT_SUFFIXES: tuple[str, ...] = ("Idx", "Act")

PRICE_COLUMNS = ["PClose_Last", "PClose_Max", "PClose_Min"]


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _strip_text(df: pd.DataFrame) -> pd.DataFrame:
    """Remove surrounding spaces in text columns and turn empty strings into NaN."""
    df = df.copy()
    for col in df.columns:
        if pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object:
            s = df[col].str.strip()
            df[col] = s.where(s != "")
    return df


def load_fondos(path: str | Path) -> pd.DataFrame:
    """Read ``Fondos.csv`` (one row per fund).

    All columns are read as text. Spaces are stripped, empty cells become NaN
    and ISINs are written in upper case.
    """
    fondos = pd.read_csv(path, sep=";", dtype=str)
    fondos = _strip_text(fondos)
    fondos["ISIN"] = fondos["ISIN"].str.upper()
    return fondos


def load_precios(path: str | Path) -> pd.DataFrame:
    """Read ``Precios.csv`` (one row per fund and month).

    - ``Date`` is parsed as a date.
    - A column ``Mes`` (monthly period, e.g. ``2024-05``) is added. Funds use
      different last trading days, so the month is what aligns them.
    - The old column ``MM100`` is skipped if an older export still has it.
    - Rows are sorted by ISIN and date.
    """
    precios = pd.read_csv(
        path,
        sep=";",
        usecols=lambda col: col != "MM100",
        dtype={"ISIN": str},
        parse_dates=["Date"],
        date_format="%Y-%m-%d",
    )
    precios["ISIN"] = precios["ISIN"].str.strip().str.upper()
    precios["Mes"] = precios["Date"].dt.to_period("M")
    return precios.sort_values(["ISIN", "Date"], ignore_index=True)


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

def clean_categories(
    fondos: pd.DataFrame,
    aliases: dict[str, str] | None = None,
    missing_labels: tuple[str, ...] = MISSING_CATEGORY_LABELS,
) -> pd.DataFrame:
    """Split ``Categoria`` into a clean base category and a management style.

    ``"Europe-Idx"`` becomes ``Categoria = "Europa"`` and ``Gestion = "Idx"``.

    New columns
        ``Categoria_orig``  the category as it came in the file
        ``Categoria``       base category, suffix removed, aliases unified,
                            labels such as ``"Pendiente"`` turned into NaN
        ``Gestion``         ``"Idx"``, ``"Act"`` or NaN when the name has no suffix
    """
    aliases = CATEGORY_ALIASES if aliases is None else aliases
    out = fondos.copy()
    raw = out["Categoria"]

    suffixes = "|".join(MANAGEMENT_SUFFIXES)
    parts = raw.str.extract(
        rf"^(?P<base>.*?)(?:\s*-\s*(?P<gestion>{suffixes}))?$", flags=re.IGNORECASE
    )

    base = parts["base"].str.strip().replace(aliases)
    base = base.where(~base.isin(missing_labels) & (base != ""))

    out["Categoria_orig"] = raw
    out["Categoria"] = base
    out["Gestion"] = parts["gestion"].str.capitalize()
    return out


def group_rare_categories(
    categories: pd.Series, min_count: int, other: str = "Otros"
) -> pd.Series:
    """Replace categories with fewer than ``min_count`` funds by ``other``.

    Missing values stay missing. Useful later, when a category becomes an
    input of a model and very small groups carry no information.
    """
    counts = categories.value_counts()
    rare = counts.index[counts < min_count]
    return categories.where(~categories.isin(rare), other)


# ---------------------------------------------------------------------------
# Rows that need to be removed
# ---------------------------------------------------------------------------

def find_duplicate_months(precios: pd.DataFrame) -> pd.DataFrame:
    """Return all rows of a fund that share the same month with another row."""
    mask = precios.duplicated(["ISIN", "Mes"], keep=False)
    return precios.loc[mask].sort_values(["ISIN", "Date"])


def drop_duplicate_months(precios: pd.DataFrame) -> pd.DataFrame:
    """Keep one row per fund and month, the one with the latest date."""
    return (
        precios.sort_values(["ISIN", "Date"])
        .drop_duplicates(["ISIN", "Mes"], keep="last")
        .reset_index(drop=True)
    )


def last_complete_month(precios: pd.DataFrame, as_of=None) -> pd.Period:
    """Return the most recent month that has fully ended.

    ``as_of`` is the date of the data export. By default it is the latest
    ``Date`` in the data. If that date is before the last business day of its
    month, that month is not finished and the previous one is returned.

    Bank holidays are not taken into account. If the export was made exactly
    on a month's last trading day and it falls on a holiday-shifted date,
    pass ``as_of`` by hand.
    """
    as_of = precios["Date"].max() if as_of is None else pd.Timestamp(as_of)
    as_of = as_of.normalize()
    month = as_of.to_period("M")
    last_business_day = pd.offsets.BMonthEnd().rollforward(as_of)
    return month if as_of >= last_business_day else month - 1


def drop_incomplete_months(precios: pd.DataFrame, as_of=None) -> pd.DataFrame:
    """Remove the rows of months that have not ended yet (see ``last_complete_month``)."""
    last = last_complete_month(precios, as_of)
    return precios.loc[precios["Mes"] <= last].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Checks (they only report, they do not change the data)
# ---------------------------------------------------------------------------

def find_gaps(precios: pd.DataFrame) -> pd.DataFrame:
    """Count, for every fund, the months missing between its first and last price.

    Returns one row per ISIN with ``first_month``, ``last_month``,
    ``n_months`` (months with data), ``n_expected`` (months in the range) and
    ``n_missing``, sorted with the largest gaps first.
    """
    month_number = precios["Mes"].dt.year * 12 + precios["Mes"].dt.month
    by_fund = month_number.groupby(precios["ISIN"])
    months = precios.groupby("ISIN")["Mes"]

    summary = pd.DataFrame(
        {
            "first_month": months.min(),
            "last_month": months.max(),
            "n_months": by_fund.nunique(),
            "n_expected": by_fund.max() - by_fund.min() + 1,
        }
    )
    summary["n_missing"] = summary["n_expected"] - summary["n_months"]
    return summary.sort_values("n_missing", ascending=False)


def missing_months(precios: pd.DataFrame, isin: str) -> pd.PeriodIndex:
    """List the months without a price inside the history of one fund."""
    months = pd.PeriodIndex(precios.loc[precios["ISIN"] == isin, "Mes"])
    full = pd.period_range(months.min(), months.max(), freq="M")
    return full.difference(months)


def find_price_anomalies(
    precios: pd.DataFrame, max_abs_return: float = 0.5, tol: float = 1e-6
) -> pd.DataFrame:
    """Flag rows whose prices look wrong.

    A row is flagged when
        ``non_positive``       a price is zero or negative
        ``max_below_min``      ``PClose_Max`` is lower than ``PClose_Min``
        ``last_out_of_range``  ``PClose_Last`` is outside ``[PClose_Min, PClose_Max]``
        ``extreme_return``     the change from the previous row of the same fund is
                               larger than ``max_abs_return`` in absolute value
                               (0.5 = a rise or fall of more than 50 % in a month)

    Only flagged rows are returned, with their monthly ``return`` and one
    True/False column per check. A flag is a reason to look, not proof of an
    error: markets can fall 50 % in a month.
    """
    p = precios.sort_values(["ISIN", "Mes"])
    last, high, low = p["PClose_Last"], p["PClose_Max"], p["PClose_Min"]

    previous = p.groupby("ISIN")["PClose_Last"].shift(1)
    ret = last / previous - 1

    flags = pd.DataFrame(
        {
            "non_positive": (last <= 0) | (high <= 0) | (low <= 0),
            "max_below_min": high < low * (1 - tol),
            "last_out_of_range": (last > high * (1 + tol)) | (last < low * (1 - tol)),
            "extreme_return": ret.abs() > max_abs_return,
        },
        index=p.index,
    )
    flagged = flags.any(axis=1)

    result = p.loc[flagged, ["ISIN", "Date", "Mes", *PRICE_COLUMNS]].copy()
    result["return"] = ret[flagged]
    return result.join(flags.loc[flagged])


# ---------------------------------------------------------------------------
# Reshaping
# ---------------------------------------------------------------------------

def to_wide(precios: pd.DataFrame, value: str = "PClose_Last") -> pd.DataFrame:
    """Turn the long table into a wide one, months as rows and ISINs as columns.

    The index covers every month between the first and the last one, so
    months without any data appear as rows full of NaN instead of vanishing.
    Requires one row per fund and month (run ``drop_duplicate_months`` first).
    """
    wide = precios.pivot(index="Mes", columns="ISIN", values=value)
    full = pd.period_range(wide.index.min(), wide.index.max(), freq="M", name="Mes")
    return wide.reindex(full)


def monthly_returns(wide_prices: pd.DataFrame) -> pd.DataFrame:
    """Simple monthly returns from a wide price table, ``P_t / P_(t-1) - 1``.

    Missing prices are *not* filled. A month without a price gives NaN for
    that month and the next one, instead of an invented return.
    """
    return wide_prices / wide_prices.shift(1) - 1


# ---------------------------------------------------------------------------
# Whole pipeline
# ---------------------------------------------------------------------------

def load_clean_data(
    data_dir: str | Path = DATA_DIR,
    as_of=None,
    category_aliases: dict[str, str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load both files and apply all automatic cleaning steps.

    Returns ``(fondos, precios)``. This is the function later notebooks call,
    so that every notebook starts from exactly the same clean data.

    Steps
        1. ``load_fondos`` and ``clean_categories``
        2. ``load_precios``
        3. ``drop_duplicate_months``
        4. ``drop_incomplete_months``

    Gaps and price anomalies are not changed here. They are reported in
    ``01_data_cleaning.ipynb``.
    """
    data_dir = Path(data_dir)

    fondos = load_fondos(data_dir / "Fondos.csv")
    fondos = clean_categories(fondos, aliases=category_aliases)

    precios = load_precios(data_dir / "Precios.csv")
    precios = drop_duplicate_months(precios)
    precios = drop_incomplete_months(precios, as_of=as_of)

    return fondos, precios