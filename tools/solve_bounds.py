"""用 Z3 求解器生成 3GPP Srxlev 的正常 / 临界 / 负向测试向量。

Srxlev = q_rxlevmeas - q_rxlevmin（dB）。约束域：
q_rxlevmeas ∈ [-140, -44] dBm，默认 q_rxlevmin = -120 dBm。

三组向量：

- ``normal``        正常驻留：srxlev >= 10
- ``boundary_pass`` 临界刚通过：srxlev == 1（+1 dB）
- ``negative_fail`` 负向刚失败：srxlev == -1（-1 dB）

每组返回 ``{"q_rxlevmeas": int, "q_rxlevmin": int, "srxlev": int}``；
约束不可满足或模型缺少具体整数解时抛 :class:`SolveBoundsError`，不返回假数据。
"""
import argparse
import json
import sys

import z3

MEAS_MIN = -140
MEAS_MAX = -44
DEFAULT_RXLEVMIN = -120


class SolveBoundsError(RuntimeError):
    """Srxlev 边界约束不可满足，或模型缺少具体整数解时抛出。"""


def _solve_case(name, q_rxlevmin, meas, condition):
    solver = z3.Solver()
    solver.add(meas >= MEAS_MIN)
    solver.add(meas <= MEAS_MAX)
    solver.add(condition)
    status = solver.check()
    if status != z3.sat:
        raise SolveBoundsError("用例 %s 约束不可满足（status=%s）" % (name, status))
    model = solver.model()
    meas_value = model[meas]
    if meas_value is None:
        raise SolveBoundsError("用例 %s 模型未给出 q_rxlevmeas 的具体整数解" % name)
    q_rxlevmeas = meas_value.as_long()
    srxlev = q_rxlevmeas - q_rxlevmin
    return {
        "q_rxlevmeas": q_rxlevmeas,
        "q_rxlevmin": q_rxlevmin,
        "srxlev": srxlev,
    }


def solve_srxlev_vectors(q_rxlevmin: int = DEFAULT_RXLEVMIN) -> dict[str, dict]:
    """求解三套 Srxlev 向量，键名严格为 normal / boundary_pass / negative_fail。"""
    conditions = {}
    meas = z3.Int("q_rxlevmeas")
    srxlev = meas - q_rxlevmin
    conditions["normal"] = srxlev >= 10
    conditions["boundary_pass"] = srxlev == 1
    conditions["negative_fail"] = srxlev == -1
    return {
        name: _solve_case(name, q_rxlevmin, meas, condition)
        for name, condition in conditions.items()
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="用 Z3 求解 Srxlev 正常 / 临界 / 负向测试向量")
    parser.add_argument("--q-rxlevmin", type=int, default=DEFAULT_RXLEVMIN,
                        help="最小接收电平阈值 q_RxLevMin（dBm），默认 -120")
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    vectors = solve_srxlev_vectors(args.q_rxlevmin)
    print(json.dumps(vectors, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
