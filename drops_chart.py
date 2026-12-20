"""Create progress SVGs from content configs and drop logs."""

from base64 import b64encode
from datetime import timedelta
from itertools import accumulate
from math import ceil, comb
from pathlib import Path
import tomllib


ROOT = Path(__file__).resolve().parent
REPORT = "perilous_moons"
CONFIG = tomllib.loads((ROOT / "config" / f"{REPORT}_config.toml").read_text(encoding="utf-8"))
LOG = tomllib.loads((ROOT / "data" / f"{REPORT}_log.toml").read_text(encoding="utf-8"))
OUTPUT = ROOT / "bin" / f"{REPORT}_drops_chart.svg"
WIDTH, HEIGHT = 1000, 545
LEFT, RIGHT, TOP, BOTTOM = 80, 100, 80, 75
PLOT_WIDTH = WIDTH - LEFT - RIGHT
PLOT_HEIGHT = HEIGHT - TOP - BOTTOM
MAX_KC = LOG["current_kc"]
MAX_ITEMS = CONFIG["chart"]["max_items"]
RATE_DENOMINATOR = CONFIG["drop_rate_denominator"]
DROP_CHANCE = 1 / RATE_DENOMINATOR
TARGET_DROPS = CONFIG["chart"]["chance_at_least_drops"]
DROPS = tuple(sorted(entry["kc"] for entry in LOG["drops"]))


def point(kc: float, items: float) -> tuple[float, float]:
    return LEFT + kc / MAX_KC * PLOT_WIDTH, TOP + (MAX_ITEMS - items) / MAX_ITEMS * PLOT_HEIGHT


def chance_of_target_or_more(kc: int) -> float:
    if kc < TARGET_DROPS:
        return 0.0
    return 1 - sum(comb(kc, drops) * DROP_CHANCE**drops * (1 - DROP_CHANCE)**(kc - drops)
                   for drops in range(TARGET_DROPS))


def chance_point(kc: int) -> tuple[float, float]:
    x, _ = point(kc, 0)
    return x, TOP + (1 - chance_of_target_or_more(kc)) * PLOT_HEIGHT


def line_path(points: list[tuple[float, float]]) -> str:
    return " ".join(f"{'M' if index == 0 else 'L'} {x:.2f} {y:.2f}" for index, (x, y) in enumerate(points))


def endpoint_label(x: float, y: float, value: str, color: str, border: str,
                   label_y: float | None = None, label_center_x: float | None = None) -> list[str]:
    label_width = len(value) * 8 + 20
    label_x = x - 12 - label_width if label_center_x is None else label_center_x - label_width / 2
    if label_y is None:
        label_y = y - 36
    return [
        f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5.5" fill="{color}" stroke="white" stroke-width="1.5"/>',
        f'<rect x="{label_x:.2f}" y="{label_y:.2f}" width="{label_width}" height="23" rx="7" fill="white" stroke="{border}" stroke-width="1.5"/>',
        f'<text x="{label_x + label_width / 2:.2f}" y="{label_y + 16:.2f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="{color}">{value}</text>',
    ]


def main() -> None:
    if MAX_KC < 1 or RATE_DENOMINATOR < 1 or TARGET_DROPS < 1 or MAX_ITEMS < 1:
        raise ValueError("KC, drop rate denominator, target drops, and axis maximum must be positive")
    if not DROPS or DROPS[0] < 1 or DROPS[-1] > MAX_KC:
        raise ValueError("Drop log must contain KCs between 1 and current_kc")
    drop_events = tuple((kc, count) for count, kc in enumerate(DROPS, 1))
    observed = [point(0, 0)]
    for kc, drops in drop_events:
        observed.extend((point(kc, drops - 1), point(kc, drops)))
    if drop_events[-1][0] < MAX_KC:
        observed.append(point(MAX_KC, drop_events[-1][1]))

    drop_kcs = [kc for kc, _ in drop_events]
    dry_streak_lengths = [drop_kcs[0] - 1]
    dry_streak_lengths.extend(next_kc - previous_kc - 1
                              for previous_kc, next_kc in zip(drop_kcs, drop_kcs[1:]))
    dry_streak_lengths.append(MAX_KC - drop_kcs[-1])
    longest_dry_streak_kc = max(dry_streak_lengths)
    longest_dry_streak_chance = (1 - DROP_CHANCE) ** longest_dry_streak_kc
    expected = [point(0, 0), point(MAX_KC, MAX_KC * DROP_CHANCE)]
    target_drop_chance = [chance_point(kc) for kc in range(MAX_KC + 1)]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="Observed drops, expected drops, and chance of at least {TARGET_DROPS} drops by kill count">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="80" y="32" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#17243a">{CONFIG["chart"]["title"]}</text>',
        '<rect x="650" y="7" width="230" height="65" rx="8" fill="#f7f9fc" stroke="#b9cce2"/>',
        f'<text x="662" y="24" font-family="Arial, sans-serif" font-size="12" fill="#596579">Expected rate: 1 item per {RATE_DENOMINATOR} KC</text>',
        '<line x1="662" y1="32" x2="868" y2="32" stroke="#dce5ef"/>',
        '<text x="662" y="49" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#17243a">Longest Dry Streak</text>',
        f'<text x="868" y="49" text-anchor="end" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="#2367ae">{longest_dry_streak_kc} KC</text>',
        f'<text x="662" y="66" font-family="Arial, sans-serif" font-size="12" fill="#596579"><tspan font-weight="700">{100 * longest_dry_streak_chance:.2f}%</tspan> chance of 0 drops</text>',
    ]

    for items in range(MAX_ITEMS):
        x, y = point(0, items)
        parts.append(f'<line x1="{LEFT}" y1="{y:.2f}" x2="{WIDTH - RIGHT}" y2="{y:.2f}" stroke="#e6eaf0"/>')
        parts.append(f'<text x="{LEFT - 14}" y="{y + 5:.2f}" text-anchor="end" font-family="Arial, sans-serif" font-size="13" fill="#596579">{items}</text>')

    x_ticks = [kc for kc in range(0, MAX_KC, RATE_DENOMINATOR) if MAX_KC - kc >= 20] + [MAX_KC]
    for kc in x_ticks:
        x, y = point(kc, 0)
        parts.append(f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{x:.2f}" y2="{y + 6:.2f}" stroke="#8793a4"/>')
        parts.append(f'<text x="{x:.2f}" y="{y + 25:.2f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="13" fill="#596579">{kc}</text>')

    for percent in (0, 25, 50, 75, 100):
        y = TOP + (1 - percent / 100) * PLOT_HEIGHT
        parts.append(f'<line x1="{WIDTH - RIGHT}" y1="{y:.2f}" x2="{WIDTH - RIGHT + 6}" y2="{y:.2f}" stroke="#8793a4"/>')
        parts.append(f'<text x="{WIDTH - RIGHT + 12}" y="{y + 5:.2f}" font-family="Arial, sans-serif" font-size="13" fill="#596579">{percent}%</text>')

    x0, y0 = point(0, 0)
    parts.extend([
        f'<line x1="{LEFT}" y1="{TOP}" x2="{LEFT}" y2="{y0:.2f}" stroke="#8793a4" stroke-width="1.5"/>',
        f'<line x1="{LEFT}" y1="{y0:.2f}" x2="{WIDTH - RIGHT}" y2="{y0:.2f}" stroke="#8793a4" stroke-width="1.5"/>',
        f'<line x1="{WIDTH - RIGHT}" y1="{TOP}" x2="{WIDTH - RIGHT}" y2="{y0:.2f}" stroke="#8793a4" stroke-width="1.5"/>',
        f'<path d="{line_path(target_drop_chance)}" fill="none" stroke="#7a8088" stroke-width="3" stroke-dasharray="8 6"/>',
        f'<path d="{line_path(expected)}" fill="none" stroke="#e18730" stroke-width="3"/>',
        f'<path d="{line_path(observed)}" fill="none" stroke="#2367ae" stroke-width="3.5" stroke-linejoin="round"/>',
    ])

    for drops in range(1, MAX_KC // RATE_DENOMINATOR + 1):
        x, y = point(drops * RATE_DENOMINATOR, drops)
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="#e18730" stroke="white" stroke-width="1.5"/>')

    for kc, items in drop_events:
        if kc == MAX_KC:
            continue
        x, y = point(kc, items)
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4.5" fill="#2367ae" stroke="white" stroke-width="1.5"/>')

    for kc, items in drop_events:
        if kc == MAX_KC:
            continue
        x, y = point(kc, items)
        parts.extend([
            f'<rect x="{x - 27:.2f}" y="{y - 34:.2f}" width="54" height="22" rx="6" fill="#ffffff" stroke="#b9cce2"/>',
            f'<text x="{x:.2f}" y="{y - 19:.2f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="#2367ae">{kc} KC</text>',
        ])

    expected_x, expected_y = expected[-1]
    chance_x, chance_y = target_drop_chance[-1]
    observed_x, observed_y = observed[-1]
    parts.extend(endpoint_label(expected_x, expected_y, f"{MAX_KC * DROP_CHANCE:.2f}", "#e18730", "#e9c6a2", label_y=chance_y + 35))
    parts.extend(endpoint_label(chance_x, chance_y, f"{100 * chance_of_target_or_more(MAX_KC):.2f}%", "#7a8088", "#c8ccd1", label_y=expected_y - 36))
    parts.extend(endpoint_label(observed_x, observed_y, f"{MAX_KC} KC", "#2367ae", "#b9cce2", label_y=observed_y + 15, label_center_x=observed_x))

    parts.extend([
        f'<text x="{LEFT + PLOT_WIDTH / 2:.2f}" y="{HEIGHT - 17}" text-anchor="middle" font-family="Arial, sans-serif" font-size="15" fill="#17243a">KC</text>',
        f'<text transform="translate(23 {TOP + PLOT_HEIGHT / 2:.2f}) rotate(-90)" text-anchor="middle" font-family="Arial, sans-serif" font-size="15" fill="#17243a">Drops</text>',
        f'<text transform="translate({WIDTH - 22} {TOP + PLOT_HEIGHT / 2:.2f}) rotate(90)" text-anchor="middle" font-family="Arial, sans-serif" font-size="15" fill="#17243a">Chance of {TARGET_DROPS}+ drops</text>',
        '<line x1="80" y1="107" x2="120" y2="107" stroke="#2367ae" stroke-width="3.5"/>',
        '<text x="128" y="112" font-family="Arial, sans-serif" font-size="13" fill="#17243a">Your drops</text>',
        '<line x1="235" y1="107" x2="275" y2="107" stroke="#e18730" stroke-width="3"/>',
        '<circle cx="255" cy="107" r="5" fill="#e18730" stroke="white" stroke-width="1.5"/>',
        '<text x="283" y="112" font-family="Arial, sans-serif" font-size="13" fill="#17243a">Expected</text>',
        '<line x1="390" y1="107" x2="430" y2="107" stroke="#7a8088" stroke-width="3" stroke-dasharray="8 6"/>',
        f'<text x="438" y="112" font-family="Arial, sans-serif" font-size="13" fill="#17243a">Chance of {TARGET_DROPS}+ drops</text>',
        '</svg>',
    ])
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("\n".join(parts), encoding="utf-8")
    print(OUTPUT)


def render_gauntlet() -> None:
    """Plot daily corrupted KC as bars and cumulative corrupted KC as a line."""
    config = tomllib.loads((ROOT / "config" / "gauntlet_config.toml").read_text(encoding="utf-8"))
    log = tomllib.loads((ROOT / "data" / "gauntlet_log.toml").read_text(encoding="utf-8"))
    mode = config["comparison_mode"]
    if mode != "corrupted":
        raise ValueError("The Gauntlet progress chart currently supports corrupted KC only")
    enhanced_rate_kc = config["drop_rates"][mode]["Enhanced Crystal Weapon Seed"]
    armor_rate_kc = config["drop_rates"][mode]["Crystal Armor Seed"]
    if enhanced_rate_kc < 1:
        raise ValueError("Enhanced crystal weapon seed rate denominator must be positive")
    if armor_rate_kc < 1:
        raise ValueError("Crystal armor seed rate denominator must be positive")
    armor_references = [(count, count * armor_rate_kc) for count in (5, 6)]
    icon_files = {
        "Crystal Armor Seed": ("crystal_armour_seed.png", "#2367ae"),
        "Crystal Weapon Seed": ("crystal_weapon_seed.png", "#7a8088"),
        "Enhanced Crystal Weapon Seed": ("enhanced_crystal_weapon_seed.png", "#e18730"),
    }
    icons = {
        item: ("data:image/png;base64," + b64encode((ROOT / "assets" / "gauntlet" / filename).read_bytes()).decode("ascii"), color)
        for item, (filename, color) in icon_files.items()
    }

    activity = {entry["date"]: entry for entry in log["activity"]}
    if len(activity) != len(log["activity"]):
        raise ValueError("Gauntlet activity has duplicate dates")
    if not activity:
        raise ValueError("Gauntlet activity log is empty")
    first_day, last_day = min(activity), max(activity)
    days = [first_day + timedelta(days=offset) for offset in range((last_day - first_day).days + 1)]
    daily = [activity.get(day, {}).get("corrupted_kc", 0) for day in days]
    if any(kc < 0 for kc in daily):
        raise ValueError("Daily KC cannot be negative")
    cumulative = list(accumulate(daily))

    width, height = 1000, 545
    left, right, top, bottom = 80, 100, 145, 95
    plot_width = width - left - right
    plot_height = height - top - bottom
    baseline = top + plot_height
    day_step = plot_width / len(days)
    bar_width = min(58, day_step * 0.58)
    daily_max = 5 * max(5, ((max(daily) + 4) // 5) * 5)
    cumulative_max = max(100, ceil(max(cumulative[-1], enhanced_rate_kc,
                                        *(kc for _, kc in armor_references)) * 1.15 / 100) * 100)
    x_positions = [left + (index + 0.5) * day_step for index in range(len(days))]
    x_by_day = dict(zip(days, x_positions))
    cumulative_by_day = dict(zip(days, cumulative))
    previous_by_day = dict(zip(days, [0, *cumulative[:-1]]))

    def daily_y(value: int) -> float:
        return baseline - value / daily_max * plot_height

    def cumulative_y(value: int) -> float:
        return baseline - value / cumulative_max * plot_height

    best_day = max(daily)
    average_daily = cumulative[-1] / len(days)
    average_label = f"{average_daily:.2f}".rstrip("0").rstrip(".")
    last_day_label = f"{last_day:%b} {last_day.day}, {last_day.year}"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Daily corrupted Gauntlet completions as bars and cumulative corrupted completions as a line from {first_day} to {last_day}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="80" y="32" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#17243a">Corrupted Gauntlet progress</text>',
        '<rect x="650" y="7" width="230" height="85" rx="8" fill="#f7f9fc" stroke="#b9cce2"/>',
        '<text x="662" y="25" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#17243a">Current total</text>',
        f'<text x="868" y="25" text-anchor="end" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#2367ae">{cumulative[-1]} KC</text>',
        '<line x1="662" y1="32" x2="868" y2="32" stroke="#dce5ef"/>',
        f'<text x="662" y="52" font-family="Arial, sans-serif" font-size="12" fill="#596579">Best day: {best_day} KC</text>',
        f'<text x="868" y="52" text-anchor="end" font-family="Arial, sans-serif" font-size="12" fill="#596579">{last_day_label}</text>',
        '<text x="662" y="74" font-family="Arial, sans-serif" font-size="12" fill="#596579">Avg/day</text>',
        f'<text x="868" y="74" text-anchor="end" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="#2367ae">{average_label} KC</text>',
        '<rect x="80" y="97" width="16" height="14" rx="3" fill="#2367ae" opacity="0.78"/>',
        '<text x="104" y="109" font-family="Arial, sans-serif" font-size="13" fill="#17243a">Daily corrupted KC</text>',
        '<line x1="300" y1="104" x2="340" y2="104" stroke="#e18730" stroke-width="3.5"/>',
        '<circle cx="320" cy="104" r="4.5" fill="#e18730" stroke="white" stroke-width="1.5"/>',
        '<text x="348" y="109" font-family="Arial, sans-serif" font-size="13" fill="#17243a">Cumulative corrupted KC</text>',
        '<line x1="604" y1="104" x2="644" y2="104" stroke="#7a8088" stroke-width="3" stroke-dasharray="8 6"/>',
        f'<text x="652" y="109" font-family="Arial, sans-serif" font-size="13" fill="#17243a">Enhanced seed rate (1/{enhanced_rate_kc})</text>',
    ]

    for tick in range(6):
        y = baseline - tick / 5 * plot_height
        daily_tick = tick * daily_max // 5
        cumulative_tick = tick * cumulative_max // 5
        parts.extend([
            f'<line x1="{left}" y1="{y:.2f}" x2="{width - right}" y2="{y:.2f}" stroke="#e6eaf0"/>',
            f'<text x="{left - 14}" y="{y + 5:.2f}" text-anchor="end" font-family="Arial, sans-serif" font-size="13" fill="#e18730">{cumulative_tick}</text>',
            f'<text x="{width - right + 14}" y="{y + 5:.2f}" font-family="Arial, sans-serif" font-size="13" fill="#2367ae">{daily_tick}</text>',
        ])

    parts.extend([
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{baseline}" stroke="#8793a4" stroke-width="1.5"/>',
        f'<line x1="{width - right}" y1="{top}" x2="{width - right}" y2="{baseline}" stroke="#8793a4" stroke-width="1.5"/>',
        f'<line x1="{left}" y1="{baseline}" x2="{width - right}" y2="{baseline}" stroke="#8793a4" stroke-width="1.5"/>',
        f'<line x1="{left}" y1="{cumulative_y(enhanced_rate_kc):.2f}" x2="{width - right}" y2="{cumulative_y(enhanced_rate_kc):.2f}" stroke="#7a8088" stroke-width="2.5" stroke-dasharray="8 6"/>',
        f'<text x="{left + 10}" y="{cumulative_y(enhanced_rate_kc) - 6.3:.2f}" text-anchor="start" font-family="Arial, sans-serif" font-size="8.4" font-weight="700" fill="#596579">Enhanced Drop Rate</text>',
    ])
    for count, expected_kc in armor_references:
        reference_y = cumulative_y(expected_kc)
        parts.extend([
            f'<line x1="{left}" y1="{reference_y:.2f}" x2="{width - right}" y2="{reference_y:.2f}" stroke="#617489" stroke-width="2.5" stroke-dasharray="3 5"/>',
            f'<text x="{left + 10}" y="{reference_y - 5.6:.2f}" text-anchor="start" font-family="Arial, sans-serif" font-size="8.4" font-weight="700" fill="#52647a">Expected {count} armor seeds</text>',
        ])

    line_points = [(x, cumulative_y(kc)) for x, kc in zip(x_positions, cumulative)]
    raised_daily_labels = {}
    for day, kc, x, (_, line_y) in zip(days, daily, x_positions, line_points):
        y = daily_y(kc)
        if kc:
            label_y = max(top + 15, y - 8)
            label_color = "#2367ae"
            # Use the gap below the line when it fits; otherwise use the bar.
            if label_y + 2 >= line_y - 6 and label_y - 11 <= line_y + 6:
                if line_y + 16 <= y - 2:
                    label_y = line_y + 16
                elif max(y + 17, line_y + 16) <= baseline - 2:
                    label_y = max(y + 17, line_y + 16)
                    label_color = "#ffffff"
                else:
                    label_y = min(label_y, line_y - 11)
                    raised_daily_labels[day] = label_y
            parts.append(f'<rect x="{x - bar_width / 2:.2f}" y="{y:.2f}" width="{bar_width:.2f}" height="{baseline - y:.2f}" rx="4" fill="#2367ae" opacity="0.78"/>')
            parts.append(f'<text x="{x:.2f}" y="{label_y:.2f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="{label_color}">{kc}</text>')
        label_day = day == first_day or day.weekday() == 0
        tick_length = 8 if label_day else 5
        parts.append(f'<line x1="{x:.2f}" y1="{baseline}" x2="{x:.2f}" y2="{baseline + tick_length}" stroke="#8793a4" stroke-width="1.2"/>')
        if label_day:
            parts.append(f'<text x="{x:.2f}" y="{baseline + 25}" text-anchor="middle" font-family="Arial, sans-serif" font-size="13" fill="#596579">{day:%m/%d}</text>')

    parts.append(f'<path d="{line_path(line_points)}" fill="none" stroke="#e18730" stroke-width="3.5" stroke-linejoin="round" stroke-linecap="round"/>')
    for x, y in line_points:
        parts.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="5" fill="#e18730" stroke="white" stroke-width="1.5"/>')

    # Anchor each badge near its bar and line, then lift only badges that overlap.
    badge_events = []
    for drop in sorted(log["drops"], key=lambda entry: entry["kc"]):
        if drop["mode"] != mode or drop["item"] not in icons:
            continue
        kc = drop["kc"]
        day = drop.get("date")
        if day is None:
            day = next((candidate for candidate in days if cumulative_by_day[candidate] >= kc), None)
        if day not in x_by_day or not previous_by_day[day] < kc <= cumulative_by_day[day]:
            raise ValueError(f"Drop at {kc} KC does not match its activity date")

        x = x_by_day[day]
        label = f"{kc} KC"
        label_width = len(label) * 4.55
        label_left = x + 16 + label_width > width - right - 6
        span = (x - 16 - label_width, x + 12) if label_left else (x - 12, x + 16 + label_width)
        nearby = [index for index, px in enumerate(x_positions) if span[0] - 4 <= px <= span[1] + 4]
        bar_limit = min((daily_y(daily[index]) - 38 for index in nearby if daily[index]), default=baseline)
        raised_limit = min((raised_daily_labels[days[index]] - 30 for index in nearby
                            if days[index] in raised_daily_labels), default=baseline)
        bar_limit = min(bar_limit, raised_limit)
        line_limit = min(line_points[index][1] - 25 for index in nearby)
        if day == last_day:
            line_limit = min(line_limit, line_points[-1][1] - 55)
        badge_events.append({"drop": drop, "x": x, "span": span, "label_left": label_left,
                             "preferred_y": min(bar_limit, line_limit)})

    placed_badges = []
    for badge in sorted(badge_events, key=lambda event: (-event["preferred_y"], event["drop"]["kc"])):
        badge_y = badge["preferred_y"]
        span = badge["span"]
        while True:
            conflicts = [other_y for other_span, other_y in placed_badges
                         if not (span[1] + 4 < other_span[0] or span[0] - 4 > other_span[1])
                         and abs(badge_y - other_y) < 29]
            if not conflicts:
                break
            badge_y = min(conflicts) - 29
        badge["y"] = badge_y
        placed_badges.append((span, badge_y))

    for badge in sorted(badge_events, key=lambda event: event["drop"]["kc"]):
        drop = badge["drop"]
        x = badge["x"]
        badge_y = badge["y"]
        icon_data, border = icons[drop["item"]]
        label_x = x - 16 if badge["label_left"] else x + 16
        anchor = "end" if badge["label_left"] else "start"
        parts.extend([
            f'<g><title>{drop["item"]} at {drop["kc"]} corrupted KC</title>',
            f'<circle cx="{x:.2f}" cy="{badge_y}" r="12" fill="white" stroke="{border}" stroke-width="1.5"/>',
            f'<image x="{x - 9:.2f}" y="{badge_y - 9}" width="18" height="18" href="{icon_data}" image-rendering="pixelated"/>',
            f'<text x="{label_x:.2f}" y="{badge_y + 3}" text-anchor="{anchor}" font-family="Arial, sans-serif" font-size="7.7" font-weight="700" fill="#17243a">{drop["kc"]} KC</text></g>',
        ])

    end_x, end_y = line_points[-1]
    parts.extend([
        f'<text x="{end_x:.2f}" y="{end_y - 16:.2f}" text-anchor="middle" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#a35b18">{cumulative[-1]} KC</text>',
        f'<text x="{left + plot_width / 2:.2f}" y="{height - 17}" text-anchor="middle" font-family="Arial, sans-serif" font-size="15" fill="#17243a">Date ({last_day.year})</text>',
        f'<text transform="translate(23 {top + plot_height / 2:.2f}) rotate(-90)" text-anchor="middle" font-family="Arial, sans-serif" font-size="15" fill="#e18730">Cumulative corrupted KC</text>',
        f'<text transform="translate({width - 22} {top + plot_height / 2:.2f}) rotate(90)" text-anchor="middle" font-family="Arial, sans-serif" font-size="15" fill="#2367ae">Daily corrupted KC</text>',
        '</svg>',
    ])
    output = ROOT / "bin" / "gauntlet_progress_chart.svg"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(parts), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
    render_gauntlet()
