"""确定性回归：一条命令验证两个域。

- 第一域 gold：0 违规
- 第一域缺陷集：仍有违规
- 第二域：revalidate 跑通且 L1 合法

不调用模型；失败时非零退出。

数据来源解析（优先级从高到低）：

1. ``--fixtures-dir <path>``：完全使用指定的合成夹具目录跑三项等价检查，
   不读取 ``data/`` 下任何文件；
2. 否则数据根取 ``--data-dir``（或环境变量 ``VERISPEC_DATA_DIR``），
   默认 ``ROOT/data``；若真实回归素材齐全则跑真实回归，检测不到则自动
   回退到 ``tests/fixtures/synthetic/`` 合成夹具，而不是跳过或报错。

裸调用（无参数）在本地存在 ``data/`` 时行为与旧版完全一致：三项真实回归。
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, TOOLS)
import validate as validate_mod

DEFAULT_FIXTURES = os.path.join(ROOT, "tests", "fixtures", "synthetic")

# ml 域的主体 / 方向口径（与 tools/domains.py 中 ml profile 一致），用于等价 L1 校验。
ML_ACTORS = ("MnS consumer", "MnS producer")
ML_DIRS = ("consumer->producer", "producer->consumer")


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _irs(path):
    data = _load(path)
    return [x for x in (data if isinstance(data, list) else [data]) if isinstance(x, dict)]


def _list_json(dir_path):
    if not os.path.isdir(dir_path):
        return []
    return [n for n in sorted(os.listdir(dir_path)) if n.endswith(".json")]


# ---------------------------------------------------------------- 真实数据回归

def check_gold_real(data_root):
    sym = _load(os.path.join(data_root, "symbols", "rrc_symbols.json"))
    gold_dir = os.path.join(data_root, "gold_ir")
    total = 0
    for name in _list_json(gold_dir):
        for ir in _irs(os.path.join(gold_dir, name)):
            total += len(validate_mod.validate(ir, sym))
    return total == 0, "gold violations=%d" % total


def check_defects_real(data_root):
    sym = _load(os.path.join(data_root, "symbols", "rrc_symbols.json"))
    ddir = os.path.join(data_root, "defects")
    hit = 0
    files = 0
    for name in _list_json(ddir):
        if name.startswith("_"):
            continue
        files += 1
        if any(validate_mod.validate(ir, sym) for ir in _irs(os.path.join(ddir, name))):
            hit += 1
    return hit == files and files > 0, "defects detected=%d/%d" % (hit, files)


def check_ml_real(data_root):
    ir = os.path.join(data_root, "out", "ml", "ml.1.json")
    if not os.path.exists(ir):
        return False, "missing %s" % os.path.relpath(ir, ROOT)
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "run_one.py"), "ml.1",
           "--domain", "ml", "--revalidate", "--ir-file", ir, "--no-write"]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        return False, "run_one exit=%d" % proc.returncode
    for line in (proc.stdout or "").splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("stage") == "score":
            l1 = (ev.get("detail") or {}).get("L1")
            return l1 == 1.0, "ml L1=%s" % l1
    return False, "no score event"


# ---------------------------------------------------------------- 合成夹具回归

def check_gold_fixture(fx_dir):
    sym = _load(os.path.join(fx_dir, "rrc", "symbols.json"))
    gold_dir = os.path.join(fx_dir, "rrc", "gold_ir")
    names = _list_json(gold_dir)
    total = 0
    for name in names:
        for ir in _irs(os.path.join(gold_dir, name)):
            total += len(validate_mod.validate(ir, sym))
    return len(names) > 0 and total == 0, "gold violations=%d" % total


def check_defects_fixture(fx_dir):
    sym = _load(os.path.join(fx_dir, "rrc", "symbols.json"))
    ddir = os.path.join(fx_dir, "rrc", "defects")
    hit = 0
    files = 0
    for name in _list_json(ddir):
        if name.startswith("_"):
            continue
        files += 1
        if any(validate_mod.validate(ir, sym) for ir in _irs(os.path.join(ddir, name))):
            hit += 1
    return hit == files and files > 0, "defects detected=%d/%d" % (hit, files)


def check_ml_fixture(fx_dir):
    """等价确定性 L1 校验：夹具 IR 经符号表 0 违规，且步骤结构合法率 L1=1.0。

    与 run_one.py --revalidate 的 finish() 口径一致：validate 无违规 +
    score.l1_ok 按 ml 域主体/方向判定；不调用模型、不读写 data/。
    """
    sym = _load(os.path.join(fx_dir, "ml", "symbols.json"))
    gold_dir = os.path.join(fx_dir, "ml", "gold_ir")
    names = _list_json(gold_dir)
    if not names:
        return False, "missing ml fixture IR"
    ir = _load(os.path.join(gold_dir, names[0]))
    viol = validate_mod.validate(ir, sym)
    import score
    l1 = score.l1_ok(ir, ML_ACTORS, ML_DIRS)
    ok = not viol and l1 == 1.0
    return ok, "ml L1=%s violations=%d" % (l1, len(viol))


# ---------------------------------------------------------------- 模式解析

def _real_data_available(data_root):
    """真实回归素材是否齐全：rrc 符号表、gold_ir 目录、defects 目录、ml 产物。"""
    required = [
        os.path.join(data_root, "symbols", "rrc_symbols.json"),
        os.path.join(data_root, "gold_ir"),
        os.path.join(data_root, "defects"),
        os.path.join(data_root, "out", "ml", "ml.1.json"),
    ]
    return all(os.path.exists(p) for p in required)


def main():
    ap = argparse.ArgumentParser(description="确定性双域回归（纯本地、不调用模型）")
    ap.add_argument("--fixtures-dir", default="",
                    help="完全使用指定合成夹具目录跑三项等价检查，不读取 data/")
    ap.add_argument("--data-dir", default=os.environ.get("VERISPEC_DATA_DIR", ""),
                    help="覆盖数据根目录（默认 ROOT/data）；也可用环境变量 VERISPEC_DATA_DIR")
    args = ap.parse_args()

    if args.fixtures_dir:
        mode, fx_dir, data_root = "fixture", os.path.abspath(args.fixtures_dir), None
    else:
        data_root = os.path.abspath(args.data_dir) if args.data_dir else os.path.join(ROOT, "data")
        if _real_data_available(data_root):
            mode, fx_dir = "real", None
        else:
            mode, fx_dir = "fixture", DEFAULT_FIXTURES

    if mode == "real":
        checks = [
            ("rrc-gold", lambda: check_gold_real(data_root)),
            ("rrc-defects", lambda: check_defects_real(data_root)),
            ("ml-revalidate", lambda: check_ml_real(data_root)),
        ]
    else:
        if not os.path.isdir(fx_dir):
            print("%-14s FAIL  fixtures dir missing: %s" % ("fixtures", fx_dir))
            return 1
        print("note           using synthetic fixtures: %s" % os.path.relpath(fx_dir, ROOT))
        checks = [
            ("rrc-gold", lambda: check_gold_fixture(fx_dir)),
            ("rrc-defects", lambda: check_defects_fixture(fx_dir)),
            ("ml-revalidate", lambda: check_ml_fixture(fx_dir)),
        ]

    ok = True
    for name, fn in checks:
        passed, detail = fn()
        print("%-14s %s  %s" % (name, "PASS" if passed else "FAIL", detail))
        ok = ok and passed
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
