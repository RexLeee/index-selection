"""Draws the figures of the final report.

  uv run --no-project --with matplotlib python make_figures.py

Sources: metricdb `metric_{head,random}set_total` (read 2026-12-19), Host2
`work/rank/2026-12-15.json`, and `BACKTEST-1212.md` for the backtests. The architecture
follows WebSearchEngine 04c6bb8 (solid lines) and PRs #70-#73 as of 2026-12-19 (dashed).
The schedule uses the start times in the PRs' settings and the durations of Dec 15: Host2
`work/refresh/outcomes`, the build record, `work/rank/2026-12-15.json`, and the Metric log.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#9c9c9c"

# (label, crawled, indexed, ranked): counts of distinct golden URLs, total first.
HEAD = [("Oct 1", 7475, 2285, 0, 0), ("Oct 16", 7329, 1908, 1814, 0),
        ("Nov 1", 7193, 2321, 1411, 0), ("Dec 1", 7102, 2531, 1993, 761),
        ("Dec 8", 6802, 2597, 2131, 904), ("Dec 15", 7152, 2986, 2549, 1420)]
RANDOM = [("Oct 1", 8046, 1532, 0, 0), ("Oct 16", 8031, 2025, 1849, 0),
          ("Nov 1", 7926, 2189, 1343, 0), ("Dec 1", 7779, 2677, 2116, 937),
          ("Dec 15", 7777, 3050, 2531, 1431)]
DAYS = {"Jun 5": -20, "Oct 1": 0, "Oct 16": 15, "Nov 1": 31, "Dec 1": 61, "Dec 8": 68, "Dec 15": 75}

# Last semester's final official indexCov (metricdb, batch of 2026-06-05), in percent.
BASELINE = {"Head": 20.56, "Random": 18.24}

# (label, gain, low, high, official): LTR minus the formula on one index, in points.
GAINS = [("Official: Dec 15, head", 4.28, 3.69, 4.88, True),
         ("Official: Dec 15, random", 3.46, 2.94, 3.99, True),
         ("Backtest: Dec 8, head", 3.69, 3.10, 4.29, False),
         ("Backtest: Dec 1, head", 4.56, 3.99, 5.14, False),
         ("Backtest: Dec 1, random", 3.02, 2.53, 3.52, False)]

plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 11,
    "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False,
    "axes.spines.left": False, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 1})


def save(fig, name):
    fig.savefig(OUT / name, dpi=200, facecolor="white", bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)


def title(fig, head, sub):
    height = fig.get_figheight()
    fig.text(0.0, 1 + 0.32 / height, head, fontsize=14, fontweight="bold", ha="left")
    fig.text(0.0, 1 + 0.05 / height, sub, fontsize=10.5, color=MUTED, ha="left")


def coverage():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    fig.subplots_adjust(left=0.04, right=0.93, wspace=0.2, top=0.9, bottom=0.1)
    title(fig, "Ranked coverage nearly doubled in two weeks: 10.7 % to 19.9 % (head)",
          "Official rates by golden batch, % of golden URLs. A line starts at the first batch "
          "with a real measurement. The single dot on the left is last semester.")
    for ax, name, rows in zip(axes, ("Head", "Random"), (HEAD, RANDOM), strict=True):
        ax.plot([DAYS["Jun 5"]], [BASELINE[name]], color=BLUE, marker="o", ms=7, mec="white",
                mew=1.5)
        ax.annotate(f"{BASELINE[name]:.1f}", (DAYS["Jun 5"], BASELINE[name]), xytext=(0, -14),
                    textcoords="offset points", ha="center", va="center", fontsize=9,
                    color=BLUE)
        # Crawled values sit above their points; indexed and ranked values sit below.
        for k, label, color, text, width, dy in (
                (2, "Crawled", GRAY, MUTED, 1.5, 8), (3, "Indexed", BLUE, BLUE, 2.2, -14),
                (4, "Ranked", ORANGE, ORANGE, 2.2, -14)):
            points = [(DAYS[r[0]], 100 * r[k] / r[1]) for r in rows if r[k]]
            x, y = zip(*points, strict=True)
            ax.plot(x, y, color=color, lw=width, marker="o", ms=7, mec="white", mew=1.5,
                    solid_capstyle="round")
            for px, py in points[:-1]:
                ax.annotate(f"{py:.1f}", (px, py), xytext=(0, dy), textcoords="offset points",
                            ha="center", va="center", fontsize=9, color=text, zorder=4,
                            bbox={"boxstyle": "square,pad=0.1", "fc": "white", "ec": "none"})
            ax.annotate(f"{label} {y[-1]:.1f}", (x[-1], y[-1]), xytext=(9, 0),
                        textcoords="offset points", va="center", fontsize=10.5)
        ax.text(DAYS["Dec 1"] - 1, 5.5, "First ranked batch: Dec 1", fontsize=9, color=MUTED,
                ha="center")
        ax.set_title(name, loc="left", fontsize=12, color=INK, pad=8)
        short = {"Nov 1": "Nov 1*", "Dec 8": "8*", "Dec 15": "15"}
        days = ["Jun 5", *(r[0] for r in rows)]
        ax.set_xticks([DAYS[d] for d in days], [short.get(d, d) for d in days], fontsize=9.5)
        ax.get_xticklabels()[days.index("Dec 1")].set_ha("right")
        ax.set_ylim(0, 46)
        ax.set_yticks(range(0, 50, 10))
        ax.set_xlim(-27, 98)
        ax.grid(axis="y")
    fig.text(0.0, -0.02, "* Measured again later: Nov 1 after a fix of the golden URLs, Dec 8 on "
             "the list that should have been live.", fontsize=9, color=MUTED)
    save(fig, "fig1-coverage.png")


def factors():
    fig, axes = plt.subplots(1, 2, figsize=(11, 2.7), sharey=True)
    fig.subplots_adjust(left=0.2, right=0.98, wspace=0.12, top=0.84, bottom=0.12)
    title(fig, "From Dec 1 to Dec 15, the last step grew the most",
          "Growth of each step's rate, as a factor. The three factors multiply to the RankCov "
          "growth: ×1.85 head, ×1.53 random.")
    steps = ["Crawled, of all golden", "On the list, of crawled", "In the top 10, of listed"]
    for ax, name, rows in zip(axes, ("Head", "Random"), (HEAD, RANDOM), strict=True):
        old, new = (next(r for r in rows if r[0] == d) for d in ("Dec 1", "Dec 15"))
        for n in range(3):
            a, b = (r[n + 2] / r[n + 1] for r in (old, new))
            ax.barh(2 - n, b / a - 1, left=1, height=0.44, color=GRAY if n == 0 else BLUE)
            ax.annotate(f"×{b / a:.2f}", (b / a, 2 - n), xytext=(7, 0),
                        textcoords="offset points", va="center", fontsize=11.5,
                        fontweight="bold")
        ax.set_title(name, loc="left", fontsize=12, color=INK, pad=8)
        ax.set_yticks([2, 1, 0], steps, color=INK, fontsize=10.5)
        ax.set_ylim(-0.5, 2.5)
        ax.set_xlim(1, 1.56)
        ax.axvline(1, color=MUTED, lw=1)
        ax.set_xticks([1], ["no change"], fontsize=9.5)
    keys = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (GRAY, BLUE)]
    axes[1].legend(keys, ["Crawler team", "Me"], loc="lower right", frameon=False, ncols=2,
                   fontsize=10, handlelength=1, handleheight=1, bbox_to_anchor=(1.0, 1.0))
    save(fig, "fig2-factors.png")


def gains():
    fig, ax = plt.subplots(figsize=(9.5, 2.9))
    fig.subplots_adjust(left=0.26, right=0.98, top=0.93, bottom=0.14)
    title(fig, "The official gain is inside the range of the backtests",
          "RankCov gain of the learned model over the formula on the same index, in points, "
          "with 95 % intervals.")
    for n, (label, gain, low, high, official) in enumerate(reversed(GAINS)):
        color = BLUE if official else GRAY
        ax.plot([low, high], [n, n], color=color, lw=2.2, solid_capstyle="round")
        ax.scatter([gain], [n], s=80, color=color, ec="white", lw=1.5, zorder=3)
        ax.annotate(f"+{gain:.2f}", (high, n), xytext=(9, 0), textcoords="offset points",
                    va="center", fontsize=10.5, fontweight="bold" if official else "normal")
    ax.set_yticks(range(len(GAINS)), [g[0] for g in reversed(GAINS)], color=INK, fontsize=10.5)
    ax.set_ylim(-0.5, len(GAINS) - 0.5)
    ax.set_xlim(0, 6)
    ax.set_xticks(range(7), ["0"] + [f"+{k}" for k in range(1, 7)])
    ax.grid(axis="x")
    save(fig, "fig3-ltr-gain.png")


def architecture():
    """The system of section 2.1, in canvas units (0.1 inch) with y up."""
    fig, ax = plt.subplots(figsize=(13, 10.2))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set(xlim=(0, 130), ylim=(0, 102))
    ax.axis("off")
    soft, orange_ink = "#444444", "#b84a0c"
    styles = {"mine": (BLUE, "white", "-", INK), "other": (GRAY, "#f1f1f1", "-", INK),
              "pr": (ORANGE, "#fef1ea", (0, (4, 2.5)), orange_ink)}

    def area(x, y, w, h, *, face, edge, z):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1",
                                    fc=face, ec=edge, lw=1.2, zorder=z))

    def number(x, y, n):
        ax.add_patch(plt.Circle((x, y), 1.7, color=BLUE, zorder=4))
        ax.text(x, y - 0.05, str(n), color="white", fontsize=11, fontweight="bold",
                ha="center", va="center", zorder=5)

    def box(x, y, w, h, head, *lines, style="mine", n=None):
        edge, face, line, ink = styles[style]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1",
                                    fc=face, ec=edge, lw=1.6, ls=line, zorder=3))
        top, left = y + h - 2.8, x + 1.5
        if n:
            number(left + 1.5, top, n)
            left += 4.4
        ax.text(left, top, head, fontsize=12, fontweight="bold", va="center", color=ink,
                zorder=5)
        for k, text in enumerate(lines):
            ax.text(x + 1.5, top - 3.4 - 2.5 * k, text, fontsize=10.5, va="center",
                    color=ink if style == "pr" else soft, zorder=5)

    def note(x, y, text, *, color=INK, ha="left", size=10.5, weight="normal"):
        ax.text(x, y, text, fontsize=size, color=color, ha=ha, va="center", zorder=5,
                linespacing=1.25, fontweight=weight)

    def arrow(*points, both=False, pr=False):
        x, y = zip(*points, strict=True)
        color, line = (ORANGE, (0, (4, 2.5))) if pr else (MUTED, "-")
        ax.plot(x[:-1], y[:-1], ls=line, color=color, lw=1.6, zorder=2)
        ax.annotate("", points[-1], points[-2], zorder=2, arrowprops={
            "arrowstyle": "<|-|>" if both else "-|>", "color": color, "lw": 1.6, "ls": line,
            "shrinkA": 0, "shrinkB": 0, "mutation_scale": 14})

    note(1, 100, "The system: six modules turn the crawl into a ranked top 10", size=15,
         weight="bold")
    for x, style, text in ((1, "mine", "I built it, and it runs today"),
                           (33, "other", "Another team's system"),
                           (60, "pr", "In my open PRs, not live on Dec 19. "
                           + "#72 changes settings, not the flow")):
        edge, face, line, _ = styles[style]
        ax.add_patch(FancyBboxPatch((x, 95), 3, 1.8, boxstyle="round,pad=0,rounding_size=0.4",
                                    fc=face, ec=edge, lw=1.5, ls=line))
        note(x + 4.2, 95.9, text, color=MUTED)

    box(3, 81, 36, 8.2, "crawlerdb", "crawler team, 2.98B crawled rows", style="other")
    box(49, 81, 25, 8.2, "Bulk crawl API", "crawler team", style="other")

    area(1, 27.5, 128, 48, face="#e9f2fd", edge="#bcd6f5", z=0)
    note(3, 73, "Host2: my services", color=BLUE, size=12.5, weight="bold")
    for x, y, w, label in ((3, 29.5, 38, "container: refresh"),
                           (47, 39.5, 29, "recrawl-plan, recrawl-archive"),
                           (82, 29.5, 45, "containers: rank, opensearch")):
        area(x, y, w, 70.5 - y, face="#f9fcff", edge="#bcd6f5", z=1)
        note(x + w - 1.5, 68.2, label, color=MUTED, ha="right", size=9.5)

    number(6.5, 68.2, 6)
    note(9.4, 68.2, "Automatic refresh", size=12, weight="bold")
    box(5, 56.5, 34, 8.4, "Export", "a read-only copy of every crawled row")
    box(5, 42.8, 34, 11, "Index selection", "LightGBM scores every row with",
        "45 features and keeps the best 64M", n=1)
    box(5, 31.5, 34, 8.4, "Publish, swap, check", "one transaction puts the list live")

    box(49, 54, 25, 11, "Recrawl", "sends the list as jobs,", "keeps the text, not HTML", n=2)
    box(49, 41.5, 25, 8.4, "Text store", "Parquet files on disk")
    box(49, 29.5, 25, 8.4, "Delta", "late pages, dry run only")

    box(84, 54, 20, 11, "Text index", "the listed pages, built", "the day before", n=3)
    box(109, 54, 16, 11, "OpenSearch", "64M documents,", "8 shards")
    box(84, 39.5, 20, 11, "Rank service", "scores by the formula,", "writes RankCov", n=4)
    box(109, 39.5, 16, 11, "Re-ranker", "learned model,", "34 features", n=5)
    box(105, 30, 20, 7, "#70: trains again", style="pr")
    note(106.5, 31.8, "before a golden day", color=orange_ink, size=9.5)

    area(1, 6, 106, 16, face="#fafafa", edge="#dddddd", z=0)
    note(3, 19.6, "Host1", color=MUTED, size=12.5, weight="bold")
    box(26, 7.5, 32, 11, "selectdb", "the live list of 64M pages", "and the recrawl queue")
    box(65, 7.5, 19, 11, "Metric", "golden URLs by SerpApi:", "crawled? indexed?",
        style="other")
    box(91, 7.5, 14.5, 11, "metricdb", "golden URLs", "and coverage", style="other")
    box(114, 7.5, 15, 11, "Dashboard", "the official rates", style="other")

    # What runs today.
    arrow((26, 81), (26, 64.9))
    note(27, 78.2, "read-only")
    arrow((22, 56.5), (22, 53.8))
    arrow((22, 42.8), (22, 39.9))
    arrow((33, 31.5), (33, 18.5))
    note(32, 24.8, "new list", ha="right")
    arrow((39, 86.5), (44, 86.5), (44, 91.5), (94, 91.5), (94, 65))
    note(95, 78.2, "titles, for pages\nwithout text")
    arrow((54, 81), (54, 65), both=True)
    note(55, 78.2, "jobs out, HTML back")
    arrow((61.5, 54), (61.5, 49.9))
    arrow((74, 45.7), (80.3, 45.7), (80.3, 59.5), (84, 59.5))
    note(79.5, 52, "text", ha="right")
    arrow((104, 59.5), (109, 59.5))
    arrow((117, 54), (117, 50.5))
    note(116, 52.3, "2 × 200 hits", ha="right")
    arrow((109, 45), (104, 45))
    note(106.5, 47.4, "top\n10", ha="center", size=9.5)
    arrow((53, 18.5), (53, 24.8), (44, 24.8), (44, 59.5), (49, 59.5))
    note(54, 24.8, "pages to fetch")
    arrow((58, 13), (65, 13))
    note(61.5, 15, "listed?", ha="center")
    arrow((84, 13), (91, 13))
    arrow((98, 18.5), (98, 39.5), both=True)
    note(99, 24.8, "keywords in, RankCov out")
    arrow((105.5, 13), (114, 13))
    note(110.5, 15, "hourly", ha="center")
    arrow((98, 7.5), (98, 3.2), (2, 3.2), (2, 48.3), (5, 48.3))
    note(50, 1.4, "past golden URLs train the selection model", ha="center")

    # What the open PRs add.
    arrow((117, 37), (117, 39.5), pr=True)
    arrow((80, 18.5), (80, 24.8), (88, 24.8), (88, 39.5), pr=True)
    note(79, 24.8, "#71: start at once", color=orange_ink, ha="right")
    note(114, 4.9, "#73: copied at once", color=orange_ink)
    note(65, 4.9, "#73: January dates", color=orange_ink)

    save(fig, "architecture.png")


def schedule():
    """Section 2.7: every step of one golden batch, and when its numbers come out (UTC)."""
    soft, orange_ink = "#9cc5f3", "#b84a0c"
    day1, day2 = 0, 24                   # G-2 and G-1 on the first time axis, in hours
    # (who, modules, step, what it does, when, bars); a bar is (axis, start, end, color).
    steps = [
        ("Refresh", (1,), "Copy crawlerdb", "Every crawled page: 2.98B rows", "02:15 (8 h)",
         [(0, day1 + 2.25, day1 + 10.57, BLUE)]),
        ("Refresh", (1,), "Train the selection model", "It learns from past golden batches",
         "10:35 (35 min)", [(0, day1 + 10.57, day1 + 11.17, BLUE)]),
        ("Refresh", (1,), "Score every page", "The best 64M become the new list", "11:10 (19 h)",
         [(0, day1 + 11.17, day2 + 6.03, BLUE)]),
        ("Refresh", (6,), "The new list goes live", "Then its new pages go to the recrawl queue",
         "06:10 (5 h)", [(0, day2 + 6.03, day2 + 11.21, BLUE)]),
        ("Recrawl", (2,), "Fetch the text of the listed pages",
         "Pages that are already fetched are skipped", "all the time",
         [(0, 0, day2 + 6.2, soft), (0, day2 + 6.2, 48, BLUE), (1, 0, 17.5, BLUE)]),
        ("Rank", (5,), "Train a new re-ranker (#70)", "Used only if it passes the gate", "03:00",
         [(0, day2 + 3, day2 + 3.6, ORANGE)]),
        ("Rank", (3,), "Get titles from crawlerdb", "For the listed pages without text",
         "15:00 (2.5 h)", [(0, day2 + 15, day2 + 17.42, BLUE)]),
        ("Rank", (3,), "Build the text index", "It stays the same for the whole golden day",
         "17:30 (3 h)", [(0, day2 + 17.5, day2 + 20.5, BLUE)]),
        ("Metric", (), "Ask Google for the golden URLs",
         "1,000 random keywords, then 1,000 head", "01:00, 07:00",
         [(1, 1, 1.52, GRAY), (1, 7, 7.5, GRAY)]),
        ("Metric", (), "Measure crawled and indexed (#73)",
         "Random and head together, in 1 minute", "about 07:30", [(1, 7.5, 7.6, ORANGE)]),
        ("Rank", (4, 5), "Rank all keywords (#71)", "First the formula, then the learned model",
         "about 07:35", [(1, 7.58, 7.83, ORANGE)]),
        ("Rank", (4,), "Check, then write RankCov", "If a check fails, nothing is written",
         "about 07:50", [(1, 7.83, 7.93, ORANGE)]),
    ]
    top = len(steps)
    fig = plt.figure(figsize=(13, 7.9))
    title(fig, "One golden batch: from the crawl to RankCov without a manual step",
          "The plan for Jan 1 with my four open PRs. Times are UTC, and the durations come from "
          "Dec 15. The numbers 1 to 6 are the modules of §1.2.")
    text = fig.add_axes((0, 0.035, 0.425, 0.925))
    before = fig.add_axes((0.43, 0.035, 0.26, 0.925))
    golden = fig.add_axes((0.695, 0.035, 0.305, 0.925))
    for ax in (text, before, golden):
        ax.set_ylim(-0.75, top + 1.0)
        ax.set_yticks([])
    text.set_xlim(0, 1)
    text.axis("off")
    before.set_xlim(0, 48)
    golden.set_xlim(0, 17.5)
    golden.set_facecolor("#fafafa")
    before.set_xticks(range(0, 48, 12), [f"{h % 24:02d}:00" for h in range(0, 48, 12)],
                      fontsize=9.5)
    golden.set_xticks(range(0, 17, 4), [f"{h:02d}:00" for h in range(0, 17, 4)], fontsize=9.5)
    for ax in (before, golden):
        ax.grid(axis="x")
    before.axvline(24, color="#bbbbbb", lw=1, zorder=1)

    for x, name in ((0, "Who"), (0.20, "What happens"), (0.805, "When")):
        text.text(x, top + 0.12, name, fontsize=10, color=MUTED, va="center")
    previous = None
    for n, (who, modules, step, detail, when, bars) in enumerate(steps):
        y = top - 1 - n
        if who != previous:
            text.text(0, y, who, fontsize=11, fontweight="bold", va="center")
            for ax in (text, before, golden):
                ax.axhline(y + 0.5, color="#cfcfcf", lw=0.9, zorder=1)
            previous = who
        for place, module in enumerate(reversed(modules)):
            text.text(0.172 - 0.04 * place, y, str(module), ha="center", va="center",
                      fontsize=8.5, color="white", fontweight="bold",
                      bbox={"boxstyle": "circle,pad=0.22", "fc": BLUE, "ec": "none"})
        new = bars[-1][3] == ORANGE
        text.text(0.20, y + 0.17, step, fontsize=11, fontweight="bold", va="center",
                  color=orange_ink if new else INK)
        text.text(0.20, y - 0.2, detail, fontsize=10, va="center", color=MUTED)
        text.text(0.805, y, when, fontsize=10.5, va="center", color=orange_ink if new else INK)
        for axis, start, end, color in bars:
            (before, golden)[axis].barh(y, end - start, left=start, height=0.52, color=color,
                                        zorder=3)

    def note(ax, x, y, words, *, color=INK, ha="left", size=9.8, weight="normal"):
        ax.text(x, y, words, ha=ha, va="center", fontsize=size, color=color, zorder=6,
                fontweight=weight)

    recrawl, index = top - 1 - 4, top - 1 - 7
    note(before, 15, recrawl, "old list", ha="center")
    note(before, 39, recrawl, "new list", ha="center", color="white")
    note(golden, 8.75, recrawl, "new list", ha="center", color="white")
    for ax, start, end in ((before, day2 + 20.5, 48), (golden, 0, 17.5)):
        ax.plot([start, end], [index] * 2, color=BLUE, lw=1.8, zorder=2)

    measured, written = top - 1 - 9, top - 1 - 11
    for x, y, name, then, old in ((7.6, measured, "indexCov", "about 07:30", 8.0),
                                  (7.95, written, "RankCov", "about 07:55", 17.0)):
        golden.plot([x + 0.3], [y], marker="*", ms=16, color=INK, mec="white", zorder=5)
        note(golden, x + 0.8, y + 0.17, f"{name}: {then}", size=10.5, weight="bold")
        note(golden, x + 0.8, y - 0.2, f"Dec 15: {old:02.0f}:00", color=MUTED, size=10)
    golden.plot([17], [written], marker="*", ms=14, color="white", mec=GRAY, zorder=5)

    late = "16:00, deadline: a Discord message\nif a set is still not measured"
    for ax, x, words, ha in ((before, 39, "15:00, last moment\nfor a new list", "center"),
                             (golden, 16, late, "right")):
        ax.plot([x, x], [-0.75, top - 0.5], color=INK, lw=1.2, ls=(0, (4, 2.5)), zorder=2)
        ax.text(x + (0.9 if ha == "right" else 0), top + 0.02, words, ha=ha, va="center",
                fontsize=9.5, linespacing=1.15,
                bbox={"fc": ax.get_facecolor(), "ec": "none", "pad": 1.5})
    for ax, x, words in ((before, 12, "G−2 (Dec 30)"), (before, 36, "G−1 (Dec 31)"),
                         (golden, 8.75, "G, the golden day (Jan 1)")):
        ax.text(x, top + 0.72, words, ha="center", va="center", fontsize=11, fontweight="bold",
                bbox={"fc": ax.get_facecolor(), "ec": "none", "pad": 1.5})

    for x, sign, color, words in (
            (0, "■", BLUE, "runs today"), (0.085, "■", GRAY, "runs today, by the Metric"),
            (0.25, "■", ORANGE, "new or earlier with the PRs"),
            (0.43, "★", INK, "the number is on the dashboard"),
            (0.64, "☆", GRAY, "the same on Dec 15")):
        fig.text(x, 0.987, sign, color=color, fontsize=13, va="center")
        fig.text(x + 0.015, 0.987, words, fontsize=10, va="center", color=INK)
    save(fig, "fig4-schedule.png")


if __name__ == "__main__":
    architecture()
    coverage()
    factors()
    gains()
    schedule()
