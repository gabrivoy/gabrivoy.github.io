"""Simulate fouling cycles and draw the detector figures without plant data."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.typing import NDArray

Window = tuple[int, int]
Readings = NDArray[np.float64]

REFERENCE_DROP = 40
FLOW_EXPONENT = 1.8
TOLERANCE = 0.10
SHORT_DAYS = 3
LONG_DAYS = 7
TREND_LIMIT = 1.5
QUIET_DAYS = 1
PEAK_TOLERANCE = 1
RESET_LEVEL = 15
DETAIL_START, DETAIL_END = 834, 848

# Each synthetic cycle specifies duration, initial excess, final excess and curvature.
CYCLES = (
    (320, 0, 58, 1.4),
    (160, 2, 18, 1.1),
    (340, 1, 118, 1.6),
    (400, 2, 26, 1.2),
    (400, 1, 82, 1.3),
    (380, 0, 16, 1.1),
)


def simulate(seed: int = 42) -> pd.Series:
    """Return daily excess pressure drop with synthetic variation and resets."""
    ramps = [
        low + (high - low) * np.linspace(0, 1, days) ** power
        for days, low, high, power in CYCLES
    ]
    baseline = np.concatenate(ramps)
    day = np.arange(len(baseline))
    # The two waves mimic operating fluctuations on different time scales.
    waves = ((4, 90), (2.5, 29))
    variation = sum(
        amplitude * np.sin(2 * np.pi * day / period) for amplitude, period in waves
    )
    noise_std = 6
    noise = np.random.default_rng(seed).normal(0, noise_std, len(day))
    return pd.Series(baseline + variation + noise).clip(lower=0)


def trend(
    series: pd.Series, short: int = SHORT_DAYS, long: int = LONG_DAYS
) -> pd.Series:
    """Compare trailing means using only readings available by each day."""
    fast = series.rolling(short, min_periods=1).mean()
    slow = series.rolling(long, min_periods=1).mean()
    return fast - slow


def windows(signal: pd.Series) -> list[Window]:
    """Group threshold crossings into inclusive day ranges and drop singletons."""
    runs: list[Window] = []
    for day in np.flatnonzero(signal.to_numpy() > TREND_LIMIT).tolist():
        if runs and day - runs[-1][1] <= QUIET_DAYS + 1:
            runs[-1] = (runs[-1][0], day)
        else:
            runs.append((day, day))
    return [(start, end) for start, end in runs if end > start]


def peak_limits(
    series: pd.Series, events: list[Window], reset: float | None
) -> Iterable[tuple[int, int, float]]:
    """Yield each window with the peak it must beat, based on prior windows."""
    record = -np.inf
    previous_end = 0
    for start, end in events:
        if reset is not None and series.iloc[previous_end:start].min() <= reset:
            record = -np.inf
        yield start, end, record - PEAK_TOLERANCE
        record = max(record, series.iloc[start : end + 1].max())
        previous_end = end


def suppress(
    series: pd.Series, events: list[Window], reset: float | None = None
) -> list[Window]:
    """Keep windows whose maximum clears the previous peak minus tolerance."""
    return [
        (start, end)
        for start, end, limit in peak_limits(series, events, reset)
        if series.iloc[start : end + 1].max() > limit
    ]


def test_second_climb() -> None:
    """A reset should recover a smaller climb after the first peak."""
    series = pd.Series([0] * 7 + [10, 20, 30, 40] + [0] * 7 + [8, 16, 24, 32])
    events = windows(trend(series))
    assert events == [(7, 11), (18, 21)]
    assert suppress(series, events) == events[:1]
    assert suppress(series, events, reset=RESET_LEVEL) == events


def save(name: str, height: int, drawing: str, folder: Path = Path("figures")) -> None:
    """Write one self-contained SVG with light and dark palettes."""
    # Layout coordinates use the same 640-unit canvas for every figure.
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" \
width="640" height="{height}" viewBox="0 0 640 {height}">
<style>
svg {{ color:#30392d; --ink:#486348; --rust:#a54c2a; --grid:#c5cbbd; --paper:#eee9dc }}
@media (prefers-color-scheme:dark) {{
  svg {{ color:#e0e6d8; --ink:#bbd8a8; \
--rust:#ffad80; --grid:#485345; --paper:#2a3028 }}
}}
text {{ fill:currentColor; font:13px system-ui,sans-serif }}
@media (max-width:580px) {{ text {{ font-size:19px }} }}
.rule {{ stroke:var(--grid); fill:none }}
.series {{ fill:none; stroke:var(--ink); stroke-linejoin:round }}
.note {{ fill:var(--rust) }}
</style>
<rect width="640" height="{height}" fill="var(--paper)" rx="6"/>
{drawing}
</svg>'''
    folder.mkdir(parents=True, exist_ok=True)
    (folder / (name + ".svg")).write_text(svg, encoding="utf-8")


def theoretical(flow_ratio: Readings) -> Readings:
    """Evaluate the illustrative design curve at each relative flow."""
    return REFERENCE_DROP * flow_ratio**FLOW_EXPONENT


def operation() -> None:
    rng = np.random.default_rng(28)
    periods = [
        ("#725aa7", 94, 12, 1.65, 0.24),
        ("#4077ae", 91, 6, 2.65, 0.15),
        ("#168d91", 98, 10, 1.24, 0.12),
        ("#43ad7a", 103, 8, 1.84, 0.12),
        ("#9cc94a", 105, 10, 0.99, 0.06),
        ("#f4bd38", 73, 14, 1.09, 0.05),
    ]
    parts = []
    for tick in range(0, 151, 25):
        x, y = 54 + 3.7 * tick, 380 - 2 * tick
        parts.append(
            f'<path class="rule" d="M{x} 60V380M54 {y}H609"/>'
            f'<text x="{x}" y="404" text-anchor="middle">{tick}</text>'
            f'<text x="44" y="{y + 6}" text-anchor="end">{2 * tick}</text>'
        )
    for color, center, spread, resistance, noise in periods:
        flow = rng.normal(center, spread, 650).clip(36, 130)
        drop = theoretical(flow / 100) / REFERENCE_DROP * 100
        drop = drop * rng.normal(resistance, noise, len(flow)) + rng.normal(0, 4, len(flow))
        dots = "".join(
            f"M{round(54 + 3.7 * q)} {round(380 - p)}h0"
            for q, p in zip(flow, drop, strict=True) if 0 < p < 320
        )
        parts.append(
            f'<path stroke="{color}" stroke-width="7" stroke-linecap="round" '
            f'opacity=".8" d="{dots}"/>'
        )
    for scale in (1 - TOLERANCE, 1 + TOLERANCE, 1):
        points = " ".join(
            f"{54 + 3.7 * q:.1f},{380 - scale * 100 * (q / 100)**FLOW_EXPONENT:.1f}"
            for q in range(0, 151, 3)
        )
        style = 'stroke="currentColor" stroke-width="3"' if scale == 1 else (
            'stroke="var(--rust)" stroke-width="2" stroke-dasharray="6 4"'
        )
        parts.append(f'<polyline fill="none" stroke="var(--paper)" stroke-width="5" opacity=".6" points="{points}"/>')
        parts.append(f'<polyline fill="none" {style} points="{points}"/>')
    for i, (color, *_) in enumerate(periods):
        parts.append(f'<circle cx="{454 + i * 14}" cy="29" r="6" fill="{color}"/>')
    for folder, pressure, flow_label, early, late, curve_label in [
        ("figures", "Pressure drop", "Flow", "Earlier", "Later", "Design curve"),
        ("figures-pt", "Queda de pressão", "Vazão", "Início", "Fim", "Curva de projeto"),
    ]:
        save("operation", 460, "".join(parts) + f"""
<text x="24" y="35">{pressure} (%)</text>
<text x="436" y="35" text-anchor="end">{early}</text>
<text x="542" y="35">{late}</text>
<path d="M54 433h36" stroke="currentColor" stroke-width="3"/>
<text x="100" y="440">{curve_label}</text>
<path d="M280 433h36" stroke="var(--rust)" stroke-width="2" stroke-dasharray="6 4"/>
<text x="326" y="440">±10%</text>
<text x="609" y="440" text-anchor="end">{flow_label} (%)</text>""", Path(folder))


def curve(flow: Readings, measured: Readings) -> None:
    """Plot the ten readings and highlight the final point at design flow."""
    # Zoom in on the operating range so neighboring measurements stay visible.
    minimum_flow_percent = 84
    flow_percent = np.arange(minimum_flow_percent, 104)
    expected = theoretical(flow_percent / 100)

    def points(scale: float) -> list[str]:
        """Map a multiple of the design curve onto the pressure axis."""
        return [
            f"{52 + 20 * index},{270 - 8 * (scale * drop - 25):.1f}"
            for index, drop in enumerate(expected)
        ]

    upper = " ".join(points(1 + TOLERANCE))
    lower = " ".join(reversed(points(1 - TOLERANCE)))
    center = " ".join(points(1))
    dots = "".join(
        f'<circle cx="{52 + 20 * (100 * ratio - minimum_flow_percent):.1f}" '
        f'cy="{270 - 8 * (drop - 25):.1f}" r="4"/>'
        for ratio, drop in zip(flow[:-1], measured[:-1], strict=True)
    )
    save(
        "curve",
        328,
        f'''<text x="24" y="32">Pressure drop</text>
<path class="rule" d="M372 150V270M52 270H432" stroke-dasharray="4 3"/>
<polygon fill="var(--ink)" opacity=".18" points="{upper} {lower}"/>
<polyline fill="none" stroke="var(--rust)" stroke-width="2" points="{center}"/>
<g fill="currentColor" opacity=".65" stroke="var(--paper)">{dots}</g>
<path d="M372 70V118" stroke="var(--ink)" stroke-width="3"/>
<path d="M372 118V150" stroke="var(--rust)" stroke-width="3"/>
<path stroke="currentColor" fill="none" \
d="M364 118H380M382 70H453M382 118H453M382 150H453" stroke-width="1.2"/>
<circle cx="372" cy="70" r="5" fill="var(--ink)"/>
<circle cx="372" cy="150" r="5" fill="var(--rust)"/>
<text x="465" y="76">Measured · 50</text>
<text x="465" y="124">Limit · 44</text>
<text x="465" y="156">Theoretical · 40</text>
<text x="355" y="65" text-anchor="end">Day 10</text>
<text x="172" y="296" text-anchor="middle">90%</text>
<text x="272" y="296" text-anchor="middle">95%</text>
<text x="372" y="296" text-anchor="middle">100%</text>
<text x="72" y="296" text-anchor="middle">85%</text>
<text x="242" y="319" text-anchor="middle">Flow relative to design</text>''',
    )


def bridge(residual: Readings, excess: pd.Series) -> None:
    """Align each raw residual with the value fed to the moving averages."""
    parts = [
        '<text x="24" y="32">Residual</text>',
        '<text x="24" y="222">Detector input E</text>',
    ]
    for values, base, color in [(residual, 166, "rust"), (excess, 356, "ink")]:
        parts.append(f'<path class="rule" d="M52 {base}H602"/>')
        for i, value in enumerate(values):
            x, y = 66 + 58 * i, base - 10 * value
            label = f"{value:.2f}".rstrip("0").rstrip(".")
            parts.append(
                f'<path stroke="var(--{color})" stroke-width="12" '
                f'd="M{x} {base}V{y:.1f}"/>'
                f'<text x="{x}" y="{y - 10:.1f}" text-anchor="middle">{label}</text>'
            )
    for days, y in [(SHORT_DAYS, 382), (LONG_DAYS, 426)]:
        label = f"{days} days"
        x = 52 + 58 * (len(excess) - days)
        parts.append(
            f'<path class="series" d="M{x} {y - 7}V{y}H602v-7"/>'
            f'<text x="{(x + 602) / 2}" y="{y + 22}" '
            f'text-anchor="middle">{label}</text>'
        )
    parts.append('<text x="24" y="395">Days 1 to 10</text>')
    save("bridge", 464, "\n".join(parts))


def delta() -> None:
    """Follow the same ten daily measurements from flow to normalized excess."""
    flow = np.array([0.9, 0.96, 0.93, 0.95, 0.97, 0.94, 0.98, 0.96, 0.99, 1])
    expected = theoretical(flow)
    residual = np.array([1, 1.2, 1, 1.5, 2, 3, 4, 6, 8, 10])
    measured = expected + residual

    excess = pd.Series(np.maximum(0, residual - TOLERANCE * expected) / flow**2)
    curve(flow, measured)
    bridge(residual, excess)
    print("Daily excess:", excess.round(3).to_list())
    print("Final trend:", trend(excess).iloc[-1])

    def points(values: Readings) -> str:
        """Place daily readings on a common pressure scale."""
        return " ".join(
            f"{52 + 44 * i},{264 - 9 * (v - 30):.1f}" for i, v in enumerate(values)
        )

    parts = [
        '<text x="24" y="32">Pressure drop</text>',
        '<path class="series" stroke-width="2" d="M245 26h30"/>',
        '<text x="284" y="32">Measured</text>',
        '<path stroke="var(--rust)" stroke-width="2" '
        'stroke-dasharray="5 3" d="M414 26h30"/>',
        '<text x="453" y="32">Theoretical</text>',
    ]
    for value in (30, 40, 50):
        y = 264 - 9 * (value - 30)
        parts.append(
            f'<path class="rule" d="M52 {y}H486"/>'
            f'<text x="40" y="{y + 5}" text-anchor="end">{value}</text>'
        )
    for i in range(len(flow)):
        parts.append(
            f'<text x="{52 + 44 * i}" y="293" text-anchor="middle">{i + 1}</text>'
        )
    parts.append(f"""<text x="610" y="293" text-anchor="end">Day</text>
<polygon fill="var(--ink)" opacity=".12" \
points="{points(measured)} {" ".join(reversed(points(expected).split()))}"/>
<polyline class="series" stroke-width="2.5" points="{points(measured)}"/>
<polyline fill="none" stroke="var(--rust)" stroke-width="2.5" \
stroke-dasharray="6 4" points="{points(expected)}"/>
<circle cx="448" cy="84" r="4" fill="var(--ink)"/>
<circle cx="448" cy="174" r="4" fill="var(--rust)"/>
<path d="M476 84h10v90h-10" stroke="currentColor" fill="none"/>
<text x="500" y="122">50 − 40</text>
<text x="500" y="149">= 10 units</text>""")
    save("delta", 316, "\n".join(parts))


def forecast() -> None:
    """Contrast the information cutoffs for classification and regression."""
    save(
        "forecast",
        274,
        """<text x="24" y="35">Forecast an alarm</text>
<path class="rule" d="M60 72H580M60 201H580M400 51V218" stroke-dasharray="4 4"/>
<path class="series" stroke-width="4" d="M60 72H376M60 201H400"/>
<path stroke="var(--rust)" stroke-width="3" d="M400 201H580"/>
<g fill="var(--rust)"><circle cx="400" cy="72" r="5"/>\
<circle cx="580" cy="201" r="5"/></g>
<text x="60" y="105">Previous 14 days</text>
<text x="400" y="105" text-anchor="middle" class="note">Alarm today?</text>
<text x="24" y="164">Forecast a change in pressure</text>
<text x="60" y="237">Available readings</text>
<text x="400" y="237" text-anchor="middle">Today</text>
<text x="580" y="237" text-anchor="end" class="note">Day +7</text>""",
    )


def history(series: pd.Series, rows: list[tuple[str, list[Window]]]) -> None:
    """Compare suppression policies against a common pressure trace."""

    def x(day: int) -> float:
        """Map the day index to its horizontal position."""
        return 52 + 560 * day / len(series)

    def y(value: float) -> float:
        """Invert the vertical axis for SVG coordinates."""
        return 222 - 1.28 * value

    parts = [
        '<text x="22" y="32">Excess pressure drop</text>',
        '<text x="614" y="32" text-anchor="end">Simulated days</text>',
    ]
    for value in (0, 50, 100):
        parts.append(
            f'<path class="rule" d="M52 {y(value)}h560"/>'
            f'<text x="43" y="{y(value) + 6}" text-anchor="end">{value}</text>'
        )
    for day in range(0, len(series) + 1, 500):
        parts.append(f'<text x="{x(day)}" y="249" text-anchor="middle">{day}</text>')
    points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(series))
    peak = int(series.argmax())
    parts.append(
        f'<polyline class="series" stroke-width="1.1" points="{points}"/>'
        f'<circle cx="{x(peak)}" cy="{y(series.max())}" r="5" fill="var(--rust)"/>'
        f'<text class="note" x="{x(peak) + 12}" y="66">'
        f"Day {peak} · {series.max():.1f}</text>"
    )
    for row, (label, events) in enumerate(rows):
        top = 293 + 70 * row
        ticks = "".join(f"M{x(i):.1f} {top + 10}v21" for i, _ in events)
        color = "var(--rust)" if row == 1 else "var(--ink)"
        parts.append(
            f'<text x="22" y="{top}">{label} · {len(events)}</text>'
            f'<path class="rule" d="M52 {top + 31}h560"/>'
            f'<path stroke="{color}" stroke-width="2" d="{ticks}"/>'
        )
    save("history", 484, "\n".join(parts))


def detail(series: pd.Series, signal: pd.Series, events: list[Window]) -> None:
    """Show two confirmed windows, including a one-day dip in the first."""

    def x(day: int) -> float:
        """Map the day index to its horizontal position."""
        return 52 + (day - DETAIL_START) * 40

    def y(value: float) -> float:
        """Invert the vertical axis for SVG coordinates."""
        return 175 - 17 * value

    parts = [
        '<text x="22" y="32">Excess pressure drop</text>',
        '<path class="series" stroke-width="3" d="M320 26h34"/>',
        '<text x="366" y="32">3-day mean</text>',
        '<path stroke="var(--rust)" stroke-width="3" '
        'stroke-dasharray="6 4" d="M475 26h34"/>',
        '<text x="520" y="32">7-day mean</text>',
    ]
    for value in (0, 10, 20):
        top = 225 - 6 * value
        parts.append(
            f'<path class="rule" d="M52 {top}h560"/>'
            f'<text x="42" y="{top + 6}" text-anchor="end">{value}</text>'
        )
    for days, style in [
        (1, 'stroke="currentColor" opacity=".5"'),
        (SHORT_DAYS, 'stroke="var(--ink)" stroke-width="2.5"'),
        (LONG_DAYS, 'stroke="var(--rust)" stroke-width="2.5" stroke-dasharray="6 4"'),
    ]:
        values = series.rolling(days).mean().loc[DETAIL_START:DETAIL_END]
        points = " ".join(
            f"{x(i)},{225 - 6 * v:.1f}" for i, v in enumerate(values, DETAIL_START)
        )
        parts.append(f'<polyline fill="none" stroke="var(--paper)" stroke-width="5" opacity=".6" points="{points}"/>')
        parts.append(f'<polyline fill="none" {style} points="{points}"/>')
    parts.extend(
        [
            '<g transform="translate(0 244)">',
            '<text x="22" y="32">3-day mean minus 7-day mean</text>',
            '<text x="614" y="32" text-anchor="end">Simulated days</text>',
        ]
    )
    for start, end in events:
        if DETAIL_START <= start <= DETAIL_END:
            parts.append(
                f'<rect x="{x(start) - 18}" y="52" width="{x(end) - x(start) + 36}" '
                'height="202" fill="var(--ink)" opacity=".14"/>'
            )
    for value in (-4, -2, 0, 2, 4, 6):
        parts.append(
            f'<path class="rule" d="M52 {y(value)}h560"/>'
            f'<text x="42" y="{y(value) + 6}" text-anchor="end">{value}</text>'
        )
    samples = signal.loc[DETAIL_START:DETAIL_END]
    points = " ".join(f"{x(i)},{y(v):.1f}" for i, v in enumerate(samples, DETAIL_START))
    parts.append(
        f'<path d="M52 {y(TREND_LIMIT)}h560" stroke="var(--rust)" '
        f'stroke-width="2" stroke-dasharray="6 4"/>'
        f'<text x="65" y="134" class="note">{TREND_LIMIT}</text>'
        f'<polyline class="series" stroke-width="3" points="{points}"/>'
    )
    for day, value in enumerate(samples, DETAIL_START):
        parts.append(
            f'<circle cx="{x(day)}" cy="{y(value):.1f}" r="4" fill="var(--ink)"/>'
        )
        if day % 2 == 0:
            parts.append(
                f'<text x="{x(day)}" y="280" text-anchor="middle">{day}</text>'
            )
    parts.append("</g>")
    save("window", 544, "\n".join(parts))


def main() -> None:
    """Check the filter, print backtest counts and regenerate the figures."""
    # Count later alarms separately to expose suppression after the largest peak.
    restart_day = sum(days for days, *_ in CYCLES[:3])
    test_second_climb()
    series = simulate()
    signal = trend(series)
    raw = windows(signal)
    rows = [
        ("Candidates", raw),
        ("Peak filter", suppress(series, raw)),
        ("Peak filter with reset", suppress(series, raw, reset=RESET_LEVEL)),
    ]
    for label, events in rows:
        print(
            label,
            len(events),
            "total,",
            sum(start >= restart_day for start, _ in events),
            "from day",
            restart_day,
        )
    print(
        "Peak filter with reset at zero", len(suppress(series, raw, reset=0)), "total"
    )
    for short, long in [(7, 14), (14, 21)]:
        print(short, long, len(windows(trend(series, short, long))), "candidates")
    operation()
    delta()
    forecast()
    history(series, rows)
    detail(series, signal, raw)


if __name__ == "__main__":
    main()
