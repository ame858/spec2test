"""生成三类规则的分层样本集：dev / holdout。

样本是“IR + 期望状态”的确定性夹具，不调用模型。构建脚本固定、可重跑；
留出集与开发集物理分离，评测时只读不写。

用法：
  python tools/build_semantic_set.py            # 重建 dev 与 holdout
  python tools/build_semantic_set.py --set dev  # 只重建 dev
"""
import argparse
import copy
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GOLD = os.path.join(ROOT, "data", "gold_ir")
OUT = os.path.join(ROOT, "data", "semantic_set")


def gold(case):
    with open(os.path.join(GOLD, case + ".json"), encoding="utf-8") as f:
        return json.load(f)


def block(ir, message):
    for item in ir.get("messages") or []:
        if item.get("message") == message:
            return item
    return None


def add_block(ir, message, ies, step=None):
    item = {"message": message, "ies": list(ies)}
    if step is not None:
        item["step"] = step
    ir.setdefault("messages", []).append(item)
    return item


def add_step(ir, st, message, tp_ref=None, direction="none", procedure=""):
    ir.setdefault("steps", []).append({
        "st": st, "procedure": procedure, "direction": direction,
        "message": message, "tp": ",".join(str(x) for x in (tp_ref or [])) or "-",
        "verdict": "-",
    })


def sample(sid, family, expected, note, ir):
    return {"id": sid, "family": family, "expected": expected, "note": note, "ir": ir}


# ------------------------------------------------------------------ R4

def r4_samples():
    rows = []
    base = gold("6.7.1.3")

    for name, index, value, note in (
        ("value_absent_to_notbarred", 0, "notBarred", "缺失场景被改成 notBarred"),
        ("value_notbarred_to_barred", 1, "barred", "可驻留场景被改成 barred"),
        ("value_barred_to_notbarred", 2, "notBarred", "禁止驻留场景被改成 notBarred"),
    ):
        ir = copy.deepcopy(base)
        ir["messages"][index]["ies"][0]["value"] = value
        rows.append(sample("R4-" + name, "value_behavior", "conflict", note, ir))

    ir = copy.deepcopy(base)
    ir["tp"][1]["then"] = "the UE considers the cell barred and no camping can take place"
    rows.append(sample("R4-behavior_reversed", "value_behavior", "conflict",
                       "枚举值正确，但 TP2 预期行为写反", ir))

    rows.append(sample("R4-gold_control", "value_behavior", "control",
                       "官方答案，三态均正确", copy.deepcopy(base)))

    ir = copy.deepcopy(base)
    ir["messages"] = ir["messages"][:2]
    rows.append(sample("R4-partial_control", "value_behavior", "control",
                       "缺少第三个取值时只暴露为未验证，不伪造冲突", ir))
    return rows


def r4_holdout():
    rows = []
    base = gold("6.7.1.3")

    ir = copy.deepcopy(base)
    ir["messages"][0]["ies"][0]["value"] = "barred"
    rows.append(sample("R4H-absent_to_barred", "value_behavior", "conflict",
                       "缺失场景被改成 barred", ir))

    ir = copy.deepcopy(base)
    ir["messages"][2]["ies"][0]["value"] = "notBarred"
    rows.append(sample("R4H-barred_to_notbarred", "value_behavior", "conflict",
                       "禁止驻留场景被改成 notBarred", ir))

    ir = copy.deepcopy(base)
    ir["tp"][2]["then"] = "the UE considers the cell suitable and camps on it"
    rows.append(sample("R4H-behavior_reversed_tp3", "value_behavior", "conflict",
                       "TP3 预期行为写反", ir))

    rows.append(sample("R4H-gold_control", "value_behavior", "control",
                       "官方答案", copy.deepcopy(base)))
    return rows


# ------------------------------------------------------------------ R5

def _r5_dev():
    rows = []

    ir = gold("6.7.1.3")
    add_block(ir, "Paging", [{"name": "ue-Identity",
                              "path": "Paging.ue-Identity", "value": "5G-S-TMSI"}])
    rows.append(sample("R5-paging_ue_identity_toplevel", "field_hierarchy", "conflict",
                       "ue-Identity 放在 Paging 顶层", ir))

    ir = gold("6.7.1.3")
    ir["messages"][0]["ies"].append({"name": "ntn-Config-r17",
                                     "path": "SIB1.ntn-Config-r17", "value": "Present"})
    rows.append(sample("R5-sib1_ntn_config", "field_hierarchy", "conflict",
                       "ntn-Config 放进 SIB1", ir))

    ir = gold("6.7.1.5")
    ir["messages"][1]["ies"].append({"name": "freqBandIndicatorNR",
                                     "path": "SIB4.freqBandIndicatorNR", "value": "78"})
    rows.append(sample("R5-sib4_freqband_toplevel", "field_hierarchy", "conflict",
                       "freqBandIndicatorNR 直接放在 SIB4 顶层", ir))

    ir = gold("6.7.1.3")
    add_block(ir, "Paging", [{"name": "ue-Identity",
                              "path": "Paging.pagingGroupList[].ue-Identity",
                              "value": "5G-S-TMSI"}])
    rows.append(sample("R5-paging_ue_identity_wrong_parent", "field_hierarchy", "conflict",
                       "ue-Identity 放在错误的嵌套父节点", ir))

    ir = gold("6.7.1.3")
    add_block(ir, "Paging", [{"name": "ue-Identity",
                              "path": "Paging.pagingRecordList[].PagingRecord.ue-Identity",
                              "value": "5G-S-TMSI"}])
    rows.append(sample("R5-paging_ue_identity_nested_control", "field_hierarchy", "control",
                       "ue-Identity 位于 PagingRecord", ir))

    ir = gold("6.7.1.5")
    add_block(ir, "SIB19", [{"name": "ntn-Config-r17", "path": "SIB19.ntn-Config-r17",
                             "value": "Present"}])
    ir["messages"][1]["ies"].append({
        "name": "freqBandIndicatorNR",
        "path": "SIB4.frequencyBandList[].freqBandIndicatorNR", "value": "78"})
    rows.append(sample("R5-nested_control", "field_hierarchy", "control",
                       "ntn-Config 在 SIB19，freqBandIndicatorNR 在 frequencyBandList 内", ir))
    return rows


def _r5_holdout():
    rows = []

    ir = gold("6.7.1.3")
    add_block(ir, "Paging", [{"name": "ue-Identity", "value": "5G-S-TMSI"}])
    rows.append(sample("R5H-paging_ue_identity_leaf_only", "field_hierarchy", "insufficient",
                       "只有叶子名，无法判断层级，应返回证据不足", ir))

    ir = gold("6.7.1.3")
    add_block(ir, "Paging", [{"name": "ue-Identity",
                              "path": "Paging.pagingRecordList[].ue-Identity",
                              "value": "5G-S-TMSI"}])
    rows.append(sample("R5H-paging_ue_identity_allowed_alt", "field_hierarchy", "control",
                       "PagingRecordList 元素直挂 ue-Identity，属于允许路径", ir))

    ir = gold("6.7.1.3")
    ir["messages"][0]["ies"].append({
        "name": "ntn-Config-r17",
        "path": "SIB1.nonCriticalExtension.ntn-Config-r17", "value": "Present"})
    rows.append(sample("R5H-sib1_ntn_config_nested", "field_hierarchy", "conflict",
                       "ntn-Config 即使嵌在 SIB1 扩展里仍属错误消息", ir))

    ir = gold("6.7.1.5")
    ir["messages"][1]["ies"].append({
        "name": "freqBandIndicatorNR",
        "path": "SIB4.interFreqCarrierFreqList[].freqBandIndicatorNR", "value": "78"})
    rows.append(sample("R5H-sib4_freqband_missing_frequencybandlist",
                       "field_hierarchy", "conflict",
                       "freqBandIndicatorNR 缺少 frequencyBandList 父节点", ir))
    return rows


# ------------------------------------------------------------------ R6

def _r6_dev():
    rows = []

    ir = gold("6.7.1.10")
    block(ir, "SIB25")["step"] = 1
    rows.append(sample("R6-sib25_before_paging", "ordering_dependency", "conflict",
                       "SIB25 先于 Paging", ir))

    ir = gold("6.7.1.10")
    add_block(ir, "SIB4", [{"name": "dl-CarrierFreq", "value": "100"}], step=1)
    rows.append(sample("R6-sib4_before_paging", "ordering_dependency", "conflict",
                       "SIB4 先于 Paging", ir))

    ir = gold("6.7.1.5")
    ir["messages"] = [m for m in ir["messages"] if m.get("message") != "SIB4"]
    rows.append(sample("R6-missing_sib4", "ordering_dependency", "conflict",
                       "TP 涉及异频重选，但结果缺少 SIB4", ir))

    ir = gold("6.7.1.5")
    for ie in block(ir, "SIB4")["ies"]:
        if ie.get("name") == "dl-CarrierFreq":
            ie["name"] = "dl-CarrierFreq-EUTRA"
    rows.append(sample("R6-missing_required_field", "ordering_dependency", "conflict",
                       "SIB4 存在但缺少载频字段", ir))

    ir = gold("6.7.1.10")
    add_block(ir, "SIB4", [{"name": "dl-CarrierFreq", "value": "100"}], step=3)
    rows.append(sample("R6-order_control", "ordering_dependency", "control",
                       "Paging 在 SIB25/SIB4 之前或同一步", ir))

    ir = gold("6.7.1.5")
    rows.append(sample("R6-dependency_control", "ordering_dependency", "control",
                       "异频重选依赖齐全", ir))

    ir = gold("6.7.1.5")
    ir["tp"] = [{"index": 1, "given": "UE in NR RRC_IDLE",
                 "when": "UE reselects the cell", "then": "UE reselects"}]
    rows.append(sample("R6-insufficient_evidence", "ordering_dependency", "insufficient",
                       "TP 只提到重选，缺少 SIB4/异频证据，应返回证据不足", ir))
    return rows


def _r6_holdout():
    rows = []

    ir = gold("6.7.1.10")
    block(ir, "SIB25")["step"] = 3
    for step in ir["steps"]:
        if step.get("message") == "NR RRC: Paging":
            step["st"] = 4
    rows.append(sample("R6H-paging_after_sib25", "ordering_dependency", "conflict",
                       "Paging 晚于 SIB25", ir))

    ir = gold("6.7.1.6")
    ir["messages"] = [m for m in ir["messages"] if m.get("message") != "SIB4"]
    rows.append(sample("R6H-missing_sib4_case6", "ordering_dependency", "conflict",
                       "6.7.1.6 异频重选缺少 SIB4", ir))

    ir = gold("6.7.1.6")
    block(ir, "SIB4")["ies"] = [ie for ie in block(ir, "SIB4")["ies"]
                                if ie.get("name") != "dl-CarrierFreq"]
    rows.append(sample("R6H-missing_carrier_field", "ordering_dependency", "conflict",
                       "SIB4 缺少载频字段", ir))

    ir = gold("6.7.1.6")
    rows.append(sample("R6H-dependency_control", "ordering_dependency", "control",
                       "6.7.1.6 依赖齐全", ir))
    return rows


# ------------------------------------------------------------------ 输出

SETS = {
    "dev": lambda: r4_samples() + _r5_dev() + _r6_dev(),
    "holdout": lambda: r4_holdout() + _r5_holdout() + _r6_holdout(),
}


def write_set(name, rows):
    directory = os.path.join(OUT, name)
    os.makedirs(directory, exist_ok=True)
    manifest = []
    for row in rows:
        path = os.path.join(directory, row["id"] + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(row, f, ensure_ascii=False, indent=2)
        manifest.append({"id": row["id"], "family": row["family"],
                         "expected": row["expected"], "note": row["note"],
                         "file": os.path.relpath(path, ROOT).replace("\\", "/")})
    with open(os.path.join(directory, "_index.json"), "w", encoding="utf-8") as f:
        json.dump({"set": name, "count": len(manifest), "samples": manifest},
                  f, ensure_ascii=False, indent=2)
    print("%s: %d samples" % (name, len(manifest)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=sorted(SETS), help="只重建指定集合")
    args = parser.parse_args()
    for name in ([args.set] if args.set else ["dev", "holdout"]):
        write_set(name, SETS[name]())


if __name__ == "__main__":
    main()
