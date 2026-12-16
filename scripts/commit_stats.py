"""Build commit-stats.svg from GitHub's contribution data.

Windows: today, this week (Mon-Sun), each week of the current month,
and the last three calendar months (current month included).
"""
import json
import os
import sys
import urllib.request
from datetime import date, datetime, time, timedelta, timezone

# India Standard Time. Change this if you commit from another timezone.
TZ = timezone(timedelta(hours=5, minutes=30))
OUTPUT = "commit-stats.svg"


def month_start(day, months_back=0):
    year, month = divmod(day.year * 12 + day.month - 1 - months_back, 12)
    return date(year, month + 1, 1)


def windows(today):
    """Return {key: (label, first_day, last_day)}."""
    result = {
        "today": ("Today", today, today),
        "week": ("This week", today - timedelta(days=today.weekday()), today),
    }

    # Weeks of the current month, Monday-Sunday, clipped to the month.
    start, number = month_start(today), 1
    while start <= today:
        end = start + timedelta(days=6 - start.weekday())
        result[f"w{number}"] = (f"Week {number}", start, min(end, today))
        start, number = end + timedelta(days=1), number + 1

    for back in (2, 1, 0):
        first = month_start(today, back)
        last = today if back == 0 else month_start(today, back - 1) - timedelta(days=1)
        result[f"m{back}"] = (first.strftime("%B"), first, last)
    return result


def fetch(user, token, spans):
    fields = []
    for key, (_, first, last) in spans.items():
        since = datetime.combine(first, time.min, TZ).isoformat()
        until = datetime.combine(last, time(23, 59, 59), TZ).isoformat()
        fields.append(
            f'{key}: contributionsCollection(from: "{since}", to: "{until}") '
            "{ totalCommitContributions }"
        )
    query = "query($user: String!) { user(login: $user) { %s } }" % " ".join(fields)

    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"user": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "commit-stats"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return {k: v["totalCommitContributions"] for k, v in body["data"]["user"].items()}


def text(x, y, content, size=13, fill="#8b949e", anchor="start", weight=400):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}">{content}</text>'
    )


def bars(y, title, keys, spans, counts):
    parts = [text(24, y, title, 14, "#c9d1d9", weight=600)]
    peak = max([counts.get(k, 0) for k in keys] + [1])
    for key in keys:
        y += 24
        label, first, last = spans[key]
        if key.startswith("w"):
            label += f" ({first.day}–{last.day})"
        value = counts.get(key)
        width = round(280 * (value or 0) / peak)
        parts.append(text(24, y, label))
        parts.append(f'<rect x="140" y="{y - 10}" width="280" height="10" rx="3" fill="#161b22"/>')
        parts.append(f'<rect x="140" y="{y - 10}" width="{width}" height="10" rx="3" fill="#26a641"/>')
        parts.append(text(471, y, "–" if value is None else value, fill="#c9d1d9", anchor="end"))
    return parts, y


def render(today, spans, counts):
    """An empty counts dict renders a placeholder with dashes."""
    quarter_keys = ["m2", "m1", "m0"]
    quarter = sum(counts[k] for k in quarter_keys) if counts else None

    parts = [text(24, 34, "Commit Activity", 18, "#39d353", weight=600)]
    tiles = [
        ("Today", counts.get("today")),
        ("This week", counts.get("week")),
        ("Last 3 months", quarter),
    ]
    for i, (label, value) in enumerate(tiles):
        x = 90 + i * 158
        parts.append(text(x, 82, "–" if value is None else value, 30, "#39d353", "middle", 700))
        parts.append(text(x, 104, label, anchor="middle"))

    week_keys = [k for k in spans if k.startswith("w") and k != "week"]
    block, y = bars(142, f"{today:%B} by week", week_keys, spans, counts)
    parts += block
    block, y = bars(y + 40, "Last 3 months", quarter_keys, spans, counts)
    parts += block

    updated = f"Updated {today:%d %b %Y}" if counts else "Waiting for first update"
    parts.append(text(471, y + 30, updated, 11, anchor="end"))
    height = y + 46

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="495" height="{height}" '
        f'viewBox="0 0 495 {height}" font-family="Segoe UI, Ubuntu, sans-serif">'
        f'<rect width="495" height="{height}" rx="6" fill="#0d1117"/>'
        + "".join(parts)
        + "</svg>\n"
    )


def main():
    today = datetime.now(TZ).date()
    spans = windows(today)
    if "--placeholder" in sys.argv:
        counts = {}
    else:
        counts = fetch(os.environ["GH_USER"], os.environ["GH_TOKEN"], spans)
    with open(OUTPUT, "w", encoding="utf-8") as file:
        file.write(render(today, spans, counts))


if __name__ == "__main__":
    main()
