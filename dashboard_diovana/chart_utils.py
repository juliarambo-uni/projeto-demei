from __future__ import annotations

import math
from typing import Any

import pandas as pd


MONTH_ABBREVIATIONS = (
    "jan", "fev", "mar", "abr", "mai", "jun",
    "jul", "ago", "set", "out", "nov", "dez",
)


def month_axis_settings(timestamps: Any) -> dict[str, Any]:
    """Return axis labels that never depend on the browser's locale."""
    values = pd.Series(pd.to_datetime(pd.Series(timestamps), errors="coerce")).dropna()
    if values.empty:
        return {"tickformat": "%d/%m"}

    month_keys = values.dt.strftime("%Y-%m")
    months = pd.DataFrame({"timestamp": values, "month_key": month_keys})
    months = months.drop_duplicates("month_key").reset_index(drop=True)
    if len(months) < 2:
        return {"tickformat": "%d/%m"}

    years = values.dt.year.nunique()
    step = max(1, math.ceil(len(months) / 14))
    selected = months.iloc[::step]
    tick_values = selected["timestamp"].tolist()
    tick_text = []
    for timestamp in tick_values:
        label = MONTH_ABBREVIATIONS[timestamp.month - 1]
        if years > 1:
            label = f"{label}/{timestamp.year}"
        tick_text.append(label)

    return {"tickmode": "array", "tickvals": tick_values, "ticktext": tick_text}


def available_series_columns(columns: Any, identity_columns: tuple[str, ...] = ("estacao", "variavel")) -> list[str]:
    """List measurement fields; station and variable identifiers are shown separately."""
    return [str(column) for column in columns if str(column) not in identity_columns]
