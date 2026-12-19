"""Draws the figures of the final report.

  uv run --no-project --with matplotlib python make_figures.py

Sources: metricdb `metric_{head,random}set_total` (read 2026-12-19), Host2
`work/rank/2026-12-15.json`, and `BACKTEST-1212.md` for the backtests. The architecture
follows WebSearchEngine 04c6bb8 (solid lines) and PRs #70-#73 as of 2026-12-19 (dashed).
The schedule uses the start times in the PRs' settings and the durations of Dec 15: Host2
`work/refresh/outcomes`, the build record and `work/rank/2026-12-15.json`.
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
    """The timetable of section 2.7: one golden batch, hours in UTC."""
    fig, (before, golden) = plt.subplots(1, 2, figsize=(13, 5.6), sharey=True,
                                         width_ratios=(1.25, 1))
    fig.subplots_adjust(left=0.125, right=0.995, wspace=0.03, top=0.97, bottom=0.07)
    title(fig, "One golden batch: no manual step from the crawl to RankCov",
          "UTC, with the durations of Dec 15. G is the golden day. Blue runs today, orange is new "
          "or moved in the open PRs, gray is the Metric.")
    rows = ["New list", "Recrawl", "Train re-ranker", "Text index", "Metric", "Rank",
            "Dashboard"]
    modules = {"New list": (1, 6), "Recrawl": (2,), "Train re-ranker": (5,),
               "Text index": (3,), "Rank": (4, 5)}
    at = {name: len(rows) - 1 - n for n, name in enumerate(rows)}
    soft, orange_ink = "#9cc5f3", "#b84a0c"

    def bar(ax, row, start, end, color, text="", ink="white"):
        ax.barh(at[row], end - start, left=start, height=0.5, color=color, zorder=3,
                edgecolor="white", lw=1)
        ax.text((start + end) / 2, at[row], text, ha="center", va="center", fontsize=9.5,
                color=ink, zorder=5)

    def label(ax, row, x, text, *, color=INK, ha="left", dy=0.0):
        ax.text(x, at[row] + dy, text, ha=ha, va="center", fontsize=9.5, color=color, zorder=5,
                linespacing=1.2)

    bar(before, "New list", 2.25, 10.6, BLUE, "copy crawlerdb")
    bar(before, "New list", 10.6, 11.2, INK)
    label(before, "New list", 10.9, "train", ha="center", dy=0.39)
    bar(before, "New list", 11.2, 29.9, BLUE, "score 2.98B pages")
    bar(before, "New list", 29.9, 30.2, INK)
    label(before, "New list", 30.1, "swap 06:12", ha="center", dy=0.39)
    bar(before, "New list", 30.2, 35.2, soft, "fill queue", INK)
    bar(before, "Recrawl", 0, 35.2, soft, "runs all the time: pages of the old list", INK)
    bar(before, "Recrawl", 35.2, 48, BLUE, "pages of the new list")
    bar(golden, "Recrawl", 0, 17.5, BLUE, "pages of the new list")
    bar(before, "Train re-ranker", 27, 27.6, ORANGE)
    label(before, "Train re-ranker", 26.5, "03:00, train and test (#70)", color=orange_ink,
          ha="right")
    bar(before, "Text index", 39, 41.5, soft, "titles", INK)
    bar(before, "Text index", 41.5, 44.5, BLUE, "build")
    for ax, start, end in ((before, 44.5, 48), (golden, 0, 17.5)):
        ax.plot([start, end], [at["Text index"]] * 2, color=BLUE, lw=1.6, zorder=2)
    label(golden, "Text index", 8.75, "one fixed index for the whole day", ha="center", dy=0.2)

    bar(golden, "Metric", 0.08, 1.52, GRAY)
    label(golden, "Metric", 0.08, "random keywords", dy=0.39)
    bar(golden, "Metric", 7, 7.85, GRAY)
    label(golden, "Metric", 7, "head keywords", dy=0.39)
    label(golden, "Metric", 8.05, "07:51 measured")
    bar(golden, "Rank", 7.92, 8.17, ORANGE)
    label(golden, "Rank", 8.4, "07:55 to 08:10 (#71)", color=orange_ink)
    golden.barh(at["Rank"], 0.4, left=16, height=0.5, fc="white", ec=GRAY, ls="--", lw=1.2,
                zorder=3)
    label(golden, "Rank", 15.8, "Dec 15: 16:24", color=MUTED, ha="right")
    for x in (7.95, 8.25):
        golden.plot([x], [at["Dashboard"]], marker="D", ms=7, color=ORANGE, mec="white",
                    zorder=4)
    label(golden, "Dashboard", 8.65, "copied twice (#73)",
          color=orange_ink)
    golden.plot([17], [at["Dashboard"]], marker="D", ms=7, color="white", mec=GRAY, zorder=4)
    label(golden, "Dashboard", 15.8, "Dec 15: 17:00", color=MUTED, ha="right")

    top = len(rows) - 0.35
    for ax, x, text, color in ((before, 39, "15:00 last swap (#72 keeps it)", INK),
                               (golden, 15.6, "16:00 deadline", INK)):
        ax.plot([round(x)] * 2, [-0.5, top - 0.05], color=color, lw=1.2, ls=(0, (4, 2.5)),
                zorder=1)
        ax.text(x, top + 0.05, text, ha="center", va="center", fontsize=9.5, color=color)
    before.axvline(24, color="#bbbbbb", lw=1, zorder=1)
    for ax, x, text in ((before, 12, "G−2  (Dec 30 for the Jan 1 batch)"),
                        (before, 36, "G−1  (Dec 31)"), (golden, 8.75, "G  (Jan 1)")):
        ax.text(x, top + 0.5, text, ha="center", va="center", fontsize=11, fontweight="bold")
    before.set_xlim(0, 48)
    before.set_xticks(range(0, 48, 6), [f"{h % 24:02d}:00" for h in range(0, 48, 6)],
                      fontsize=9.5)
    golden.set_xlim(0, 17.5)
    golden.set_xticks(range(0, 17, 4), [f"{h:02d}:00" for h in range(0, 17, 4)], fontsize=9.5)
    for ax in (before, golden):
        ax.set_ylim(-0.5, top + 0.75)
        ax.set_yticks([])
        ax.set_facecolor("#fafafa" if ax is golden else "white")
        ax.grid(axis="x")
    left = before.get_yaxis_transform()
    for name, y in at.items():
        before.text(-0.245, y, name, transform=left, ha="left", va="center", fontsize=11)
        for k, n in enumerate(modules.get(name, ())):
            before.text(-0.03 - 0.032 * (len(modules[name]) - 1 - k), y, str(n), transform=left,
                        ha="center", va="center", fontsize=9, color="white", fontweight="bold",
                        bbox={"boxstyle": "circle,pad=0.22", "fc": BLUE, "ec": "none"})
    save(fig, "fig4-schedule.png")


if __name__ == "__main__":
    architecture()
    coverage()
    factors()
    gains()
    schedule()
