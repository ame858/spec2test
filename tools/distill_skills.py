"""从历史修复轨迹中蒸馏确定性规则。

每条修复轨迹记录形如 ``{"msg": ..., "bad_field": ..., "fixed_field": ...}``；
对相同 ``(msg, bad_field, fixed_field)`` 重复出现达到 ``min_hits`` 次以上的轨迹，
蒸馏成可复用的字段替换规则：``{"msg", "replace", "with", "hits"}``。

本模块仅依赖标准库。
"""
import argparse
import json
import os
import sys
from collections import Counter


def _as_rule_key(record):
    """校验单条轨迹，返回可统计的 key；不合规返回 None。"""
    if not isinstance(record, dict):
        return None
    if "msg" not in record or "bad_field" not in record or "fixed_field" not in record:
        return None
    msg = record["msg"]
    bad = record["bad_field"]
    good = record["fixed_field"]
    if not isinstance(msg, str) or not isinstance(bad, str) or not isinstance(good, str):
        return None
    if not msg or not bad or not good or bad == good:
        return None
    return (msg, bad, good)


def distill_repair_rules(traces, min_hits=2):
    """统计历史修复轨迹，蒸馏出命中次数达标 的确定性规则。

    - 记录必须同时具备 ``msg``、``bad_field``、``fixed_field`` 三个字符串字段，
      且 ``bad_field`` 非空、与 ``fixed_field`` 不同，否则跳过；
    - 以 ``(msg, bad_field, fixed_field)`` 为 key 计数；
    - 命中数 >= ``min_hits`` 才产出规则；
    - 输出按命中数降序，命中数相同按 ``(msg, bad_field, fixed_field)`` 字典序，
      保证稳定可复现；
    - 输入为 None 或空列表返回 ``[]``；非 dict 元素跳过而不抛异常。
    """
    if not traces:
        return []

    counter = Counter()
    for record in traces:
        key = _as_rule_key(record)
        if key is not None:
            counter[key] += 1

    rules = []
    for (msg, bad, good), hits in counter.items():
        if hits >= min_hits:
            rules.append({"msg": msg, "replace": bad, "with": good, "hits": hits})
    rules.sort(key=lambda r: (-r["hits"], r["msg"], r["replace"], r["with"]))
    return rules


def distill_from_jsonl(trace_path, out_path=None, min_hits=2):
    """从 JSONL 修复轨迹（每行一条）蒸馏规则；可选写 JSON 输出。"""
    if not trace_path or not os.path.exists(trace_path):
        return []
    traces = []
    try:
        with open(trace_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    traces.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        return []
    rules = distill_repair_rules(traces, min_hits=min_hits)
    if out_path and rules:
        try:
            os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(rules, f, ensure_ascii=False, indent=2)
        except OSError:
            pass
    return rules


def main(argv=None):
    """命令行入口：读取轨迹 JSON 数组文件，打印蒸馏出的规则 JSON。

    用法::

        py -3.12 tools/distill_skills.py traces.json [--min-hits 2] [-o out.json]

    成功返回 0；轨迹文件不存在或无法解析返回非 0 并打印明确错误。
    """
    ap = argparse.ArgumentParser(
        prog="distill_skills",
        description="从历史修复轨迹中自动蒸馏确定性字段替换规则。",
    )
    ap.add_argument("traces", help="轨迹 JSON 文件路径（JSON 数组）")
    ap.add_argument("--min-hits", type=int, default=2,
                    help="规则最小命中次数，默认 2")
    ap.add_argument("-o", "--out", help="规则 JSON 输出路径；缺省打印到 stdout")
    args = ap.parse_args(argv)

    try:
        with open(args.traces, encoding="utf-8") as f:
            traces = json.load(f)
    except FileNotFoundError:
        print(f"错误: 轨迹文件不存在: {args.traces}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"错误: 无法读取轨迹文件 {args.traces}: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"错误: 轨迹文件不是合法 JSON: {exc}", file=sys.stderr)
        return 1

    rules = distill_repair_rules(traces, min_hits=args.min_hits)
    text = json.dumps(rules, ensure_ascii=False, indent=2)

    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as exc:
            print(f"错误: 无法写入输出文件 {args.out}: {exc}", file=sys.stderr)
            return 1
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
