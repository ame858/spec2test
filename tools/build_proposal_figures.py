"""从评测 JSON 重建竞赛方案中的证据图，并重画 R1–R6 架构图。"""

import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGDIR = os.path.join(ROOT, "docs", "proposal", "figs")


def load_json(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as handle:
        return json.load(handle)


def set_style():
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.facecolor"] = "white"


def _box(ax, x, y, w, h, text, face, edge, dashed=False):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.4,rounding_size=1.2",
        linewidth=1.2, edgecolor=edge, facecolor=face,
        linestyle="--" if dashed else "-",
    )
    ax.add_patch(patch)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=9.5, color="#1F2D3D", linespacing=1.6)


def _arrow(ax, start, end, dashed=False):
    ax.annotate(
        "", xy=end, xytext=start,
        arrowprops=dict(arrowstyle="-|>", linewidth=1.2, color="#5B6B7C",
                        linestyle="--" if dashed else "-",
                        shrinkA=0, shrinkB=0),
    )


def build_pipeline():
    """单向、无环的 R1–R6 链路；规则与符号表是校验器的只读输入。"""
    fig, ax = plt.subplots(figsize=(12.4, 4.0))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 36)
    ax.axis("off")

    y, h, w = 21, 9, 13
    xs = [1, 17, 33, 49, 65, 81]
    texts = [
        "规范 PDF\n(TS 38.523-1)",
        "结构化用例\n输入侧 / 答案侧隔离",
        "上下文裁剪\n测试目的·条款·前置",
        "IR 生成\n模型调用",
        "确定性校验器\nR1–R6",
        "逐例评测\n证据导出",
    ]
    for x, text in zip(xs, texts):
        _box(ax, x, y, w, h, text, "#EAF1FB", "#3F75AA")
    for left, right in zip(xs, xs[1:]):
        _arrow(ax, (left + w, y + h / 2), (right, y + h / 2))

    # 三个只读输入
    by, bh, bw = 4, 7, 18
    _box(ax, 26, by, bw, bh, "官方答案\n仅评测比对", "#F4F4F4", "#8A8A8A", dashed=True)
    _box(ax, 52, by, bw, bh, "符号表\nTS 38.331", "#F7F3E8", "#B8860B")
    _box(ax, 78, by, bw, bh, "约束规则\ntools/rules/*.json", "#EEF7EE", "#2E8B57")

    _arrow(ax, (26 + bw, by + bh), (81 + w / 2, y), dashed=True)
    _arrow(ax, (52 + bw, by + bh), (65 + w / 2, y))
    _arrow(ax, (78 + bw / 2, by + bh), (65 + w * 0.78, y))

    fig.tight_layout()
    fig.savefig(os.path.join(FIGDIR, "fig1-pipeline.png"), dpi=220)
    plt.close(fig)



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
    build_pipeline()
    build_blindset()
    build_l3()


if __name__ == "__main__":
    main()
