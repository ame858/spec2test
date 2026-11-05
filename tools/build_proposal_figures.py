"""从评测 JSON 重建竞赛方案中的两张证据图，避免图片内标题与题注重复。"""

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGDIR = os.path.join(ROOT, "docs", "proposal", "figs")


def load_json(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return json.load(handle)


def set_style():
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = "white"


def build_blindset():
    report = load_json("results", "blindset", "report.json")
    legacy = report["summary"]["legacy"]
    current = report["summary"]["current"]
    detected = [legacy["detected"], current["detected"]]
    missed = [legacy["missed"], current["missed"]]
    labels = ["改动前", "当前"]

    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    bars_detected = ax.bar(labels, detected, color="#2E8B57", label="检出")
    bars_missed = ax.bar(labels, missed, bottom=detected, color="#C9302C", label="漏检")
    for bars, values, bottoms in (
        (bars_detected, detected, [0, 0]),
        (bars_missed, missed, detected),
    ):
        for bar, value, bottom in zip(bars, values, bottoms):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bottom + value / 2,
                str(value),
                ha="center",
                va="center",
                color="white",
                fontweight="bold",
            )
    ax.set_ylabel("真实错误条数")
    ax.set_ylim(0, max(legacy["total"], current["total"]) + 1)
    ax.legend(frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGDIR, "fig2-blindset-clean.png"), dpi=220)
    plt.close(fig)


def build_l3():
    report = load_json("results", "score", "report.json")
    rows = [
        item
        for item in report
        if isinstance(item.get("L3_recall"), (int, float))
    ]
    labels = [item["case"] for item in rows]
    product = [item["L3_recall"] for item in rows]
    baseline = [item["L3_base_relaxed"] for item in rows]
    x = range(len(rows))
    width = 0.36

    fig, ax = plt.subplots(figsize=(8.4, 3.4))
    left = ax.bar([i - width / 2 for i in x], product, width, color="#3F75AA", label="VeriSpec（精确）")
    right = ax.bar([i + width / 2 for i in x], baseline, width, color="#D1A91E", label="裸 prompt 基线（relaxed）")
    for bars in (left, right):
        for bar in bars:
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.025,
                f"{bar.get_height():.2f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
    ax.set_ylabel("L3 字段召回")
    ax.set_xticks(list(x), labels)
    ax.set_ylim(0, 1.12)
    ax.grid(axis="y", alpha=0.25, linestyle=":")
    ax.legend(frameon=False, loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGDIR, "fig3-l3-clean.png"), dpi=220)
    plt.close(fig)


def main():
    os.makedirs(FIGDIR, exist_ok=True)
    set_style()
    build_blindset()
    build_l3()


if __name__ == "__main__":
    main()
