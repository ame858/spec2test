"""spec2test 命令行：只做参数解析与转发，业务逻辑仍在 tools/*.py。

子命令与底层主函数一一对应：
    extract        -> tools/extract_cases.py::main(src, outdir)
    symbols        -> tools/build_symbols.py::main(txt, out, ...)
    generate       -> tools/generate.py::main(ctx_dir, out_dir, dry, limit)
    validate       -> tools/validate.py::main(ir_dir, sym_path, out_path, --asn, --r5)
    score          -> tools/score.py::main(gold_steps, gold_ie, out, base, report)
    codegen        -> tools/codegen_ttcn3.py::main(ir, out, --target ttcn3)
    diff           -> tools/spec_diff.py::main(old, new)
    verify-domains -> scripts/verify_domains.py（保留其 --fixtures-dir 等参数）
    solve-bounds   -> tools/solve_bounds.py::main(--q-rxlevmin)
    export-pcap    -> tools/export_pcap.py::main(input, -o, --linktype)
"""
import argparse
import os
import runpy
import sys

try:  # 包内安装后走这里（from tools import cli）
    from tools.paths import missing_hint, repo_root
except ImportError:  # 源码树直跑 tools/cli.py
    from paths import missing_hint, repo_root

ROOT = repo_root()
TOOLS = os.path.join(ROOT, "tools")
SCRIPTS = os.path.join(ROOT, "scripts")
for path in (TOOLS, SCRIPTS):
    if path not in sys.path:
        sys.path.insert(0, path)

VERSION = "0.1.0"


def _extract(args):
    import extract_cases
    extract_cases.main(args.src, args.outdir)
    return 0


def _symbols(args):
    import build_symbols
    targets = [t.strip() for t in (args.targets or "").split(",") if t.strip()] or None
    build_symbols.main(args.txt, args.out, targets=targets, max_depth=args.max_depth,
                       engine=args.engine, keep_existing=not args.no_keep_existing,
                       source=args.source)
    return 0


def _generate(args):
    import generate
    generate.main(args.ctx_dir, args.out_dir, args.dry, args.limit)
    return 0


def _validate(args):
    import validate
    asn = [p.strip() for p in (getattr(args, "asn", "") or "").split(",") if p.strip()]
    validate.main(args.ir_dir, args.sym_path, args.out_path,
                  asn_files=asn or None, r5=bool(getattr(args, "r5", False)))
    return 0


def _codegen(args):
    import codegen_ttcn3
    codegen_ttcn3.main(args.ir, args.out, target=args.target, ptc=args.ptc)
    return 0


def _diff(args):
    import spec_diff
    diff = spec_diff.main(args.old, args.new, as_json=args.json)
    return 1 if args.fail_on_change and any(diff.values()) else 0


def _score(args):
    import score
    score.main(args.gold_steps, args.gold_ie, args.out_dir, args.base_dir, args.report_dir)
    return 0


def _solve_bounds(args):
    import solve_bounds
    return solve_bounds.main(["--q-rxlevmin", str(args.q_rxlevmin)])


def _export_pcap(args):
    import export_pcap
    extra = [args.input, "-o", args.out]
    if args.linktype is not None:
        extra += ["--linktype", str(args.linktype)]
    return export_pcap.main(extra)


def _distill_skills(args):
    import distill_skills
    argv = [args.traces, "--min-hits", str(args.min_hits)]
    if args.out:
        argv += ["-o", args.out]
    return distill_skills.main(argv)


def _verify_domains(args):
    """跑 scripts/verify_domains.py，保留它自己的参数面（--fixtures-dir/--data-dir）。"""
    script = os.path.join(SCRIPTS, "verify_domains.py")
    if not os.path.isfile(script):
        print(missing_hint("scripts/verify_domains.py"), file=sys.stderr)
        return 2
    old = sys.argv
    sys.argv = [script] + list(args.passthrough or [])
    try:
        runpy.run_path(script, run_name="__main__")
        return 0
    except SystemExit as exc:
        return int(exc.code or 0)
    finally:
        sys.argv = old


def build_parser():
    ap = argparse.ArgumentParser(prog="spec2test",
                                 description="VeriSpec 核心编译器（3GPP 条款 → 测试意图）")
    ap.add_argument("--version", action="version", version="spec2test %s" % VERSION)
    ap.add_argument("--domain", default=None,
                    help="域：rrc | ml（也接受 nr_ntn / ts_28_105 别名）")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("extract", help="用例切片：PDF/文本 → 基准目录")
    p.add_argument("src")
    p.add_argument("outdir")
    p.set_defaults(fn=_extract)

    p = sub.add_parser("symbols", help="ASN.1 → 符号表")
    p.add_argument("txt")
    p.add_argument("out")
    p.add_argument("--engine", default="auto", choices=["auto", "asn1tools", "scanner"])
    p.add_argument("--max-depth", type=int, default=6)
    p.add_argument("--targets", default="", help="逗号分隔；默认取域配置 symbols_targets")
    p.add_argument("--no-keep-existing", action="store_true")
    p.add_argument("--source", default="TS 38.331 v19.4.0")
    p.set_defaults(fn=_symbols)

    p = sub.add_parser("generate", help="按上下文生成测试意图（需模型密钥）")
    p.add_argument("ctx_dir")
    p.add_argument("out_dir")
    p.add_argument("--dry", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    p.set_defaults(fn=_generate)

    p = sub.add_parser("validate", help="确定性校验 R1–R6")
    p.add_argument("ir_dir")
    p.add_argument("sym_path")
    p.add_argument("out_path")
    p.add_argument("--asn", default="",
                   help="逗号分隔的 ASN.1 文件；给出时启用 R4 UPER 试编码")
    p.add_argument("--r5", action="store_true", help="启用 R5 RRC 时序状态机校验")
    p.set_defaults(fn=_validate)

    p = sub.add_parser("codegen", help="IR → TTCN-3 代码生成")
    p.add_argument("ir")
    p.add_argument("out")
    p.add_argument("--target", default="ttcn3", choices=["ttcn3"])
    p.add_argument("--ptc", default="NR_PTC")
    p.set_defaults(fn=_codegen)

    p = sub.add_parser("diff", help="规范切片增量对比（新增/变化/删除）")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--json", action="store_true")
    p.add_argument("--fail-on-change", action="store_true")
    p.set_defaults(fn=_diff)

    p = sub.add_parser("score", help="打分与报告")
    p.add_argument("gold_steps")
    p.add_argument("gold_ie")
    p.add_argument("out_dir")
    p.add_argument("base_dir")
    p.add_argument("report_dir")
    p.set_defaults(fn=_score)

    p = sub.add_parser("verify-domains", help="两域确定性回归（可回退合成夹具）")
    p.add_argument("passthrough", nargs=argparse.REMAINDER,
                   help="原样传给 scripts/verify_domains.py")
    p.set_defaults(fn=_verify_domains)

    p = sub.add_parser("solve-bounds", help="Z3 求解 Srxlev 正常/临界/负向测试向量")
    p.add_argument("--q-rxlevmin", type=int, default=-120,
                   help="最小接收电平阈值 q_RxLevMin（dBm），默认 -120")
    p.set_defaults(fn=_solve_bounds)

    p = sub.add_parser("export-pcap", help="UPER 十六进制字节流 → PCAP（linktype=147 DLT_USER0）")
    p.add_argument("input", help="hex 文件路径，或逗号分隔的内联 hex 串")
    p.add_argument("-o", "--out", required=True, help="输出 PCAP 文件路径")
    p.add_argument("--linktype", type=int, default=147,
                   help="PCAP network 字段；147=DLT_USER0，Wireshark 需手动 Decode As")
    p.set_defaults(fn=_export_pcap)

    p = sub.add_parser("distill-skills", help="修复轨迹 → 确定性字段替换规则")
    p.add_argument("traces", help="轨迹 JSON 数组文件（每项含 msg/bad_field/fixed_field）")
    p.add_argument("--min-hits", type=int, default=2, help="规则最小命中次数，默认 2")
    p.add_argument("-o", "--out", help="规则 JSON 输出路径；缺省打印到 stdout")
    p.set_defaults(fn=_distill_skills)
    return ap


def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args, extra = parser.parse_known_args(raw)
    if args.command == "verify-domains":
        # 子命令之后的参数原样透传，保持顺序（--fixtures-dir 的值不能被拆开）
        args.passthrough = raw[raw.index("verify-domains") + 1:]
    elif extra:
        parser.error("unrecognized arguments: %s" % " ".join(extra))
    if args.domain:
        os.environ["VERISPEC_DOMAIN"] = args.domain
    result = args.fn(args)
    return result if isinstance(result, int) else 0


if __name__ == "__main__":
    sys.exit(main())
