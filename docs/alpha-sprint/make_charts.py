"""生成 Alpha 冲刺答辩用的进度曲线与燃尽图。"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from datetime import date

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(__file__).parent
START = date(2026, 11, 8)
END = date(2026, 11, 21)

COMMITS = [
    (date(2026, 11, 7), 24),
    (date(2026, 11, 8), 27),
    (date(2026, 11, 9), 35),
    (date(2026, 11, 10), 37),
]

REMAIN = [
    (date(2026, 11, 7), 6),
    (date(2026, 11, 8), 6),
    (date(2026, 11, 9), 3),
    (date(2026, 11, 10), 1),
    (date(2026, 11, 20), 1),
    (date(2026, 11, 21), 0),
]


def plot_progress() -> None:
    xs = [p[0] for p in COMMITS]
    ys = [p[1] for p in COMMITS]
    fig, ax = plt.subplots(figsize=(9, 5), dpi=200)
    ax.plot(xs, ys, marker="o", linewidth=2.5, color="#2563EB", label="累计提交数")
    for x, y in zip(xs, ys):
        ax.annotate(str(y), (x, y), textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=10, color="#1E293B")
    ax.set_title("Alpha 冲刺累计提交进度曲线（main 分支）", fontsize=15, pad=14)
    ax.set_xlabel("日期")
    ax.set_ylabel("累计提交数")
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.set_xlim(date(2026, 11, 6), date(2026, 11, 12))
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "progress-curve.png")
    plt.close(fig)


def plot_burndown() -> None:
    ideal_x = [START, END]
    ideal_y = [6, 0]
    actual_x = [p[0] for p in REMAIN]
    actual_y = [p[1] for p in REMAIN]

    fig, ax = plt.subplots(figsize=(9, 5), dpi=200)
    ax.plot(ideal_x, ideal_y, linestyle="--", linewidth=2, color="#94A3B8", label="理想燃尽")
    ax.plot(actual_x, actual_y, marker="o", linewidth=2.5, color="#DC2626", label="实际剩余改进项")
    for x, y in zip(actual_x, actual_y):
        ax.annotate(str(y), (x, y), textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=10, color="#7F1D1D")
    ax.set_title("Alpha 冲刺燃尽图（以 6 项改进为任务单位）", fontsize=15, pad=14)
    ax.set_xlabel("日期")
    ax.set_ylabel("剩余改进项")
    ax.set_ylim(-0.5, 6.8)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=2))
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "burndown-chart.png")
    plt.close(fig)


if __name__ == "__main__":
    plot_progress()
    plot_burndown()
    print("已生成:", OUT / "progress-curve.png")
    print("已生成:", OUT / "burndown-chart.png")