"""生成交付证据：跑一遍虚构测试句集，导出 JSON 报告与 PNG 示意图。

用法（仓库根目录）：
    python scripts/make_evidence.py

输出：
- evidence/summary.json：真实运行结果（改动条数、按规则统计、逐条 before/after）
- evidence/samples.png：四类规则处理前后对照图（真实渲染）
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from transcript_postprocess import PostProcessConfig, PostProcessor, Segment  # noqa: E402

CONFIG_PATH = ROOT / "config" / "postprocess.example.json"
CASES_PATH = ROOT / "tests" / "fixtures" / "cases.json"
OUT_DIR = ROOT / "evidence"

RULE_LABEL = {
    "filler": "口语词删减",
    "number": "数字规范",
    "hotword": "热词纠正",
    "punctuation": "标点恢复",
}


def build_report() -> dict:
    """跑完整测试句集，返回可序列化的证据报告。"""
    config = PostProcessConfig.from_json(CONFIG_PATH)
    processor = PostProcessor(config)
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
    rows = []
    counts = {}
    changed = 0
    raw_kept = 0
    for case in cases:
        result = processor.process_segment(Segment(case["id"], case["raw_text"]))
        rules = []
        for correction in result.corrections:
            counts[correction.rule] = counts.get(correction.rule, 0) + 1
            if correction.rule not in rules:
                rules.append(correction.rule)
        if result.text != result.raw_text:
            changed += 1
        if result.raw_text == case["raw_text"]:
            raw_kept += 1
        rows.append(
            {
                "id": case["id"],
                "raw_text": result.raw_text,
                "text": result.text,
                "rules": rules,
                "changed": result.summary.changed,
                "label": result.summary.label,
                "corrections": [
                    {
                        "segment_id": c.segment_id,
                        "before": c.before,
                        "after": c.after,
                        "rule": c.rule,
                    }
                    for c in result.corrections
                ],
            }
        )
    return {
        "case_count": len(cases),
        "changed_segment_count": changed,
        "raw_text_unchanged_count": raw_kept,
        "correction_count": sum(counts.values()),
        "corrections_by_rule": counts,
        "rows": rows,
    }


def render_png(report: dict, png_path: Path) -> None:
    """渲染四类规则处理前后对照图。"""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    font_path = Path(r"C:\Windows\Fonts\msyh.ttc")
    if font_path.is_file():
        font_manager.fontManager.addfont(str(font_path))
        plt.rcParams["font.sans-serif"] = ["Microsoft YaHei"]
    plt.rcParams["axes.unicode_minus"] = False

    samples = []
    for rule in ("filler", "number", "hotword", "punctuation"):
        for row in report["rows"]:
            if rule in row["rules"]:
                samples.append((rule, row))
                break
    fig, axes = plt.subplots(len(samples), 1, figsize=(11.5, 2.35 * len(samples)))
    if len(samples) == 1:
        axes = [axes]
    for ax, (rule, row) in zip(axes, samples):
        ax.axis("off")
        ax.set_title("%s（rule=%s，segment_id=%s）" % (RULE_LABEL.get(rule, rule), rule, row["id"]), fontsize=12, loc="left")
        ax.text(0.01, 0.72, "原文：" + row["raw_text"], fontsize=11, va="top", wrap=True)
        ax.text(0.01, 0.42, "处理后：" + row["text"], fontsize=11, va="top", color="#0b6bcb")
        detail = "；".join("%s: %s → %s" % (c["rule"], c["before"], c["after"]) for c in row["corrections"])
        ax.text(0.01, 0.12, "改动：" + (detail or "无"), fontsize=9.5, va="top", color="#666666")
    fig.suptitle(
        "转写稿后处理：四类规则处理前后对照（真实运行 %d 条虚构测试句）" % report["case_count"],
        fontsize=13.5,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    fig.savefig(png_path, dpi=140)
    plt.close(fig)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    report = build_report()
    report_path = OUT_DIR / "summary.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    png_path = OUT_DIR / "samples.png"
    render_png(report, png_path)
    print("用例数: %d" % report["case_count"])
    print("改动段数: %d" % report["changed_segment_count"])
    print("raw_text 保持不变: %d/%d" % (report["raw_text_unchanged_count"], report["case_count"]))
    print("改动总条数: %d" % report["correction_count"])
    print("按规则统计: %s" % json.dumps(report["corrections_by_rule"], ensure_ascii=False))
    print("报告: %s" % report_path.name)
    print("图示: %s" % png_path.name)


if __name__ == "__main__":
    main()
