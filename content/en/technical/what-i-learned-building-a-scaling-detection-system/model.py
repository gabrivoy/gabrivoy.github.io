"""Train daily alarm classifiers and reproduce the article's three ML figures."""

from __future__ import annotations

import re
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, TimeSeriesSplit
from xgboost import DMatrix
from xgboost.sklearn import XGBClassifier

from reproduce import (
    RESET_LEVEL,
    TREND_LIMIT,
    peak_limits,
    save,
    simulate,
    trend,
    windows,
)

Labels = NDArray[np.bool_]
Chart = list[str]

SEED = 42
TEST_DAYS = 400
FOLDS = 5
ALARM_THRESHOLD = 0.5
CONTEXT_DAYS = 5
WEEKLY_HORIZON = 7

# Only the figure labels change between editions.
PORTUGUESE = {
    "Alarm risk": "Risco de alarme",
    "Full alarm": "Alarme completo",
    "Event detected": "Evento detectado",
    "Forecast day": "Dia da previsão",
    "Training": "Treino",
    "Validation": "Validação",
    "Gap · 7 days": "Intervalo · 7 dias",
    "StratifiedKFold · shuffled days": "StratifiedKFold · dias embaralhados",
    "TimeSeriesSplit · weekly change": "TimeSeriesSplit · variação semanal",
    "Day": "Dia",
    "Daily F1 · alarm forecast": "F1 diário · previsão de alarmes",
    "Shuffled": "Aleatória",
    "Chronological": "Cronológica",
    "Share of mean |SHAP|": "Participação de cada variável · |SHAP| médio",
    "Unfiltered": "Sem filtro",
    "Filtered": "Com filtro",
    "chemical_a · mean signed SHAP (log odds)": (
        "chemical_a · SHAP médio com sinal (log-odds)"
    ),
    "Lowest dose": "Menor dose",
    "Highest dose": "Maior dose",
    "Filtered model · 100 days per group": "Com filtro · 100 dias por grupo",
}


def labels(series: pd.Series, signal: pd.Series) -> tuple[Labels, Labels]:
    """Return daily confirmed crossings before and after peak suppression."""
    confirmed = np.zeros(len(series), dtype=bool)
    filtered = confirmed.copy()
    for start, end, limit in peak_limits(series, windows(signal), RESET_LEVEL):
        # Skip the first crossing. Confirmation cannot be backdated to that day.
        days = slice(start + 1, end + 1)
        confirmed[days] = signal.iloc[days].to_numpy() > TREND_LIMIT
        # The window's final peak is unknown until it ends.
        running_peak = series.iloc[start : end + 1].cummax().to_numpy()
        filtered[days] = confirmed[days] & (running_peak[1:] > limit)
    return confirmed, filtered


def simulate_operation() -> tuple[pd.DataFrame, pd.Series]:
    """Generate operating conditions first, then their delayed pressure response."""
    background = simulate()
    rng = np.random.default_rng(SEED + 1)
    days = len(background)

    def fluctuation(memory: float) -> pd.Series:
        """Draw a persistent disturbance with unit long-run standard deviation."""
        noise = pd.Series(rng.normal(size=days))
        smooth = noise.ewm(alpha=1 - memory, adjust=False).mean()
        return pd.Series(smooth.to_numpy() * np.sqrt((1 + memory) / (1 - memory)))

    def lag(series: pd.Series) -> pd.Series:
        """Carry the initial state into the first day of the simulation."""
        return pd.Series(series.shift(1, fill_value=series.iloc[0]).to_numpy())

    # Dimensionless operating indices fluctuate around a nominal value of one.
    load = fluctuation(0.84)
    composition = 0.4 * load + 0.8 * fluctuation(0.72)
    process_a = 1 + 0.03 * lag(load) + 0.02 * fluctuation(0.65)
    process_b = 1 + 0.13 * composition + 0.06 * fluctuation(0.4)
    process_c = 1 + 0.13 * load + 0.10 * composition + 0.05 * fluctuation(0.4)
    process_d = 1 + 0.08 * lag(composition) + 0.09 * fluctuation(0.6)
    feature_b = 1 + 0.12 * composition + 0.09 * fluctuation(0.55)
    chemical_b = 1 + 0.55 * (lag(feature_b) - 1) + 0.08 * fluctuation(0.5)

    # Short interruptions in dosing are independent of the detector and its labels.
    shortfall = pd.Series(np.zeros(days))
    # Each 25-day block has one 5–9 day dip with a variable start and depth.
    block_days = 25
    for start in range(10, days, block_days):
        onset = start + int(rng.integers(0, 12))
        duration = int(rng.integers(5, 10))
        shortfall.iloc[onset : onset + duration] = rng.uniform(0.25, 0.55)
    chemical_a = 1 - shortfall - 0.04 * composition + 0.06 * fluctuation(0.5)

    # These illustrative weights impose a delayed response to a treatment
    # shortfall and an imbalance between two process streams.
    stress = (
        60 * (1 - chemical_a)
        + 26 * (process_b - 1)
        + 22 * (process_c - process_d)
        + 65 * (process_a - 1)
    ).clip(lower=0)
    # A delayed, smoothed response represents hydraulic stress, not deposit mass.
    response_span_days = 7
    response = lag(stress).ewm(span=response_span_days, adjust=False).mean()
    excess = background + response
    features = pd.DataFrame(
        {
            "feature_a": excess,
            "process_a": process_a,
            "process_b": process_b,
            "process_c": process_c,
            "process_d": process_d,
            "chemical_a": chemical_a,
            "chemical_b": chemical_b,
            "feature_b": feature_b,
        }
    )
    return features, excess


def dataset() -> tuple[pd.DataFrame, Labels, Labels]:
    """Align each day's targets with features available the evening before."""
    readings, excess = simulate_operation()
    confirmed, filtered = labels(excess, trend(excess))
    features = readings.shift(1).iloc[1:]
    return features, confirmed[1:], filtered[1:]


def fit(features: pd.DataFrame, target: Labels) -> XGBClassifier:
    """Fit the same shallow tree ensemble for every split and labeling rule."""
    model = XGBClassifier(
        n_estimators=80,
        max_depth=3,
        learning_rate=0.08,
        tree_method="hist",
        random_state=SEED,
        n_jobs=1,
    )
    model.fit(features, target)
    return model


def validate(features: pd.DataFrame, target: Labels) -> list[float]:
    """Pool out-of-fold predictions and compare F1 on common validation days."""
    strategies = (
        StratifiedKFold(FOLDS, shuffle=True, random_state=SEED),
        TimeSeriesSplit(FOLDS),
    )
    forecasts = []
    for strategy in strategies:
        scores = np.full(len(target), np.nan)
        for train, validation in strategy.split(features, target):
            model = fit(features.iloc[train], target[train])
            scores[validation] = model.predict_proba(features.iloc[validation])[:, 1]
        forecasts.append(scores)

    # The expanding split only uses the first block for training.
    common = np.isfinite(forecasts).all(axis=0)
    print("Shared validation days:", int(common.sum()))
    return [
        float(f1_score(target[common], scores[common] > ALARM_THRESHOLD))
        for scores in forecasts
    ]


def explain(model: XGBClassifier, features: pd.DataFrame) -> pd.DataFrame:
    """Keep signed TreeSHAP contributions in log odds for each test day."""
    booster = model.get_booster()
    matrix = DMatrix(features)
    values = booster.predict(matrix, pred_contribs=True)
    # The last column is the bias. Include it only in the log-odds check.
    margin = booster.predict(matrix, output_margin=True)
    np.testing.assert_allclose(values.sum(axis=1), margin, atol=1e-5)
    return pd.DataFrame(values[:, :-1], index=features.index, columns=features.columns)


def importance(contributions: pd.DataFrame) -> pd.Series:
    """Normalize mean absolute contributions within one model."""
    magnitude = contributions.abs().mean()
    return 100 * magnitude / magnitude.sum()


def text(x: float, y: float, label: str, anchor: str = "start") -> str:
    """Place a text label on the shared SVG canvas."""
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}">{label}</text>'


def bar(x: float, y: int, width: float, color: str) -> str:
    """Draw a horizontal bar in a named theme color."""
    return (
        f'<rect x="{x}" y="{y}" width="{width:.1f}" height="18" '
        f'fill="var(--{color})" rx="2"/>'
    )


def longest_alarm(scores: pd.Series) -> tuple[int, int]:
    """Find the longest run above the threshold as a half-open index range."""
    # Pad both ends to count runs that touch the test boundaries.
    above = np.r_[False, scores > ALARM_THRESHOLD, False]
    runs = np.flatnonzero(np.diff(above)).reshape(-1, 2)
    if not len(runs):
        raise ValueError("No alarm crossed the threshold in the test period.")
    start, stop = max(runs, key=lambda pair: pair[1] - pair[0])
    return int(start), int(stop)


def risk_chart(scores: pd.Series) -> Chart:
    """Highlight the first detection and the full run of positive predictions."""
    start, stop = longest_alarm(scores)
    first = max(0, start - CONTEXT_DAYS)
    segment = scores.iloc[first : stop + CONTEXT_DAYS]
    detection = start - first
    left, bottom = 65, 288
    plot_width, plot_height = 520, 210
    step = plot_width / (len(segment) - 1)
    # Center each daily score in its shaded interval.
    span_left = left + (detection - 0.5) * step
    span_width = (stop - start) * step
    threshold_y = bottom - plot_height * ALARM_THRESHOLD
    parts = [
        text(24, 32, "Alarm risk"),
        text(614, 32, "predict_proba", "end"),
        f'<rect x="{span_left}" y="69" width="{span_width}" height="219" '
        'fill="var(--ink)" opacity=".16"/>',
        text(span_left + span_width / 2, 61, "Full alarm", "middle"),
        f'<path class="series" d="M{span_left} 78v-9h{span_width}v9"/>',
        '<path stroke="var(--rust)" stroke-dasharray="6 4" '
        f'd="M{left} {threshold_y}h{plot_width}"/>',
        '<path class="rule" d="M65 78h520M65 288h520"/>',
        text(50, 84, "1", "end"),
        text(50, threshold_y + 6, str(ALARM_THRESHOLD), "end"),
        text(50, 294, "0", "end"),
    ]
    points = [
        (left + index * step, bottom - plot_height * score)
        for index, score in enumerate(segment)
    ]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    parts.append(f'<polyline class="series" points="{line}" stroke-width="2.5"/>')
    ticks = {
        segment.index[0],
        scores.index[start],
        scores.index[stop - 1],
        segment.index[-1],
    }
    for (x, y), day, score in zip(points, segment.index, segment, strict=True):
        color = "rust" if score > ALARM_THRESHOLD else "ink"
        parts.append(f'<circle cx="{x}" cy="{y:.2f}" r="4" fill="var(--{color})"/>')
        if day in ticks:
            parts.append(text(x, 317, str(day), "middle"))
    x, y = points[detection]
    parts += [
        '<path stroke="currentColor" fill="none" '
        f'd="M{x - 5} {y - 5}L{x - 38} 122h-18"/>',
        text(x - 48, 111, "Event detected", "end"),
        text(320, 345, "Forecast day", "middle"),
    ]
    return parts


def validation_chart(f1: Sequence[float]) -> Chart:
    """Separate illustrative split timelines from measured daily F1 scores."""

    def row(y: int, colors: list[str]) -> str:
        """Draw one square per simulated day."""
        return "".join(bar(27 + 21 * i, y, 18, color) for i, color in enumerate(colors))

    def weekly_split(train_days: int) -> list[str]:
        """Leave one forecast horizon before a four-day validation block."""
        return ["ink"] * train_days + ["grid"] * WEEKLY_HORIZON + ["rust"] * 4

    parts = []
    for x, label, color in [
        (28, "Training", "ink"),
        (221, "Validation", "rust"),
        (431, "Gap · 7 days", "grid"),
    ]:
        parts += [bar(x, 20, 17, color), text(x + 26, 35, label)]
    # The schematic shows four weeks, including a held-out Tuesday between
    # two training days. The actual validation runs on the full training set.
    held_out_days = {2, 5, 9, 15, 18, 22, 27}
    shuffled = ["rust" if day in held_out_days else "ink" for day in range(1, 29)]
    parts += [
        '<path class="rule" d="M26 56H614M26 198H614M26 396H614"/>',
        text(27, 88, "StratifiedKFold · shuffled days"),
        row(111, shuffled),
        '<path stroke="currentColor" fill="none" '
        'd="M329 134V150M308 134L275 150M350 134L383 150"/>',
        text(268, 172, "t − 1", "middle"),
        text(329, 172, "t", "middle"),
        text(390, 172, "t + 1", "middle"),
        text(27, 230, "TimeSeriesSplit · weekly change"),
        row(258, weekly_split(13)),
        row(302, weekly_split(17)),
    ]
    for day in (1, 7, 14, 21, 28):
        parts.append(text(36 + 21 * (day - 1), 349, str(day), "middle"))
    parts += [
        text(320, 378, "Day", "middle"),
        text(27, 432, "Daily F1 · alarm forecast"),
    ]
    full_width = 342
    for y, label, score in zip(
        (454, 495), ("Shuffled", "Chronological"), f1, strict=True
    ):
        parts += [
            text(27, y + 16, label),
            bar(192, y, full_width, "grid"),
            bar(192, y, full_width * score, "ink"),
            text(555, y + 16, f"{score:.3f}"),
        ]
    return parts


def shap_chart(shares: pd.DataFrame, direction: pd.Series) -> Chart:
    """Separate absolute feature importance from the signed dose relationship."""
    parts = [
        text(26, 35, "Share of mean |SHAP|"),
        '<path class="rule" d="M26 55H614"/>',
        text(205, 95, "Unfiltered"),
        text(425, 95, "Filtered"),
    ]
    full_width = 120
    for index, name in enumerate(shares.index):
        y = 124 + 41 * index
        parts.append(text(26, y + 16, name))
        for x, color, column in [(205, "rust", "unfiltered"), (425, "ink", "filtered")]:
            share = shares.loc[name, column]
            parts += [
                bar(x, y, full_width, "grid"),
                bar(x, y, full_width * share / 100, color),
                text(x + 128, y + 16, f"{share:.1f}%"),
            ]

    zero = 370
    scale = 160 / direction.abs().max()
    parts += [
        '<path class="rule" d="M26 457H614M370 526V671"/>',
        text(26, 491, "chemical_a · mean signed SHAP (log odds)"),
        text(zero, 521, "0", "middle"),
    ]
    groups = ["Q1 ·", "Q2", "Q3", "Q4 ·"]
    for index, value in enumerate(direction):
        y = 534 + 36 * index
        width = abs(value) * scale
        positive = value >= 0
        start = zero if positive else zero - width
        label_x = zero + width + 8 if positive else start - 8
        parts += [
            text(26, y + 15, groups[index]),
            bar(start, y, width, "rust" if positive else "ink"),
            text(label_x, y + 15, f"{value:+.2f}", "start" if positive else "end"),
        ]
    parts += [
        text(70, 549, "Lowest dose"),
        text(70, 657, "Highest dose"),
        text(320, 701, "Filtered model · 100 days per group", "middle"),
    ]
    return parts


def save_chart(name: str, height: int, parts: Chart, translated_folder: Path) -> None:
    """Localize text nodes only, leaving SVG coordinates and model values intact."""
    drawing = "\n".join(parts)
    save(name, height, drawing)

    def translate(match: re.Match[str]) -> str:
        """Translate captions and use decimal commas for numeric labels."""
        label = match.group()
        if label[0].isdigit() or label[0] in "+-":
            return label.replace(".", ",")
        return PORTUGUESE.get(label, label)

    drawing = re.sub(r"(?<=>)[^<>]+(?=</text>)", translate, drawing)
    save(name, height, drawing, translated_folder)


def main() -> None:
    """Reserve the last 400 days for testing and export both sets of charts."""
    features, confirmed, filtered = dataset()
    train = features.iloc[:-TEST_DAYS]
    test = features.iloc[-TEST_DAYS:]
    train_labels, test_labels = filtered[:-TEST_DAYS], filtered[-TEST_DAYS:]
    f1 = validate(train, train_labels)
    baseline = fit(train, confirmed[:-TEST_DAYS])
    model = fit(train, train_labels)
    filtered_shap = explain(model, test)
    shares = pd.DataFrame(
        {
            "unfiltered": importance(explain(baseline, test)),
            "filtered": importance(filtered_shap),
        }
    )
    dose_groups = pd.qcut(test["chemical_a"], 4, labels=False)
    direction = filtered_shap["chemical_a"].groupby(dose_groups).mean()
    risk = pd.Series(model.predict_proba(test)[:, 1], index=test.index)
    predicted = risk > ALARM_THRESHOLD

    print("Shuffled and chronological F1:", f1)
    print("Test F1:", f1_score(test_labels, predicted))
    print("Test TN, FP, FN, TP:", confusion_matrix(test_labels, predicted).ravel())
    print(shares)
    print("Mean signed chemical_a SHAP by quartile:", direction.to_list())
    start, stop = longest_alarm(risk)
    results = pd.DataFrame({"risk": risk, "alarm": test_labels})
    print(results.iloc[max(0, start - 1) : stop + 1])

    translated_folder = Path(sys.argv[1] if len(sys.argv) > 1 else "figures-pt")
    save_chart("risk", 364, risk_chart(risk), translated_folder)
    save_chart("validation", 540, validation_chart(f1), translated_folder)
    save_chart("shap", 724, shap_chart(shares, direction), translated_folder)


if __name__ == "__main__":
    main()
