"""域注册表：一个域 = domains/<id>/domain.yaml（配置）+ domains/<id>/skills/（专属技能）。

六阶段骨架不随域改变；换域只需换目录，不改主代码。
路径写在 YAML 里时相对仓库根目录，这里统一解析成绝对路径。

别名：nr_ntn -> rrc（NR NTN RRC 子集）、ts_28_105 -> ml（TS 28.105 AI/ML 管理）。
"""
import functools
import os

try:  # 包内安装后走这里
    from tools.paths import repo_root
except ImportError:  # 源码树直跑
    from paths import repo_root

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = repo_root()
DOMAINS_DIR = os.path.join(ROOT, "domains")

ALIASES = {
    "nr_ntn": "rrc", "nr-ntn": "rrc", "nrntn": "rrc",
    "ts_28_105": "ml", "ts-28-105": "ml", "ts28105": "ml",
}


def _yaml():
    try:
        import yaml
    except ImportError as exc:  # pragma: no cover - 依赖缺失时给出可执行提示
        raise RuntimeError("domain packs need PyYAML: pip install -r requirements.txt") from exc
    return yaml


def _resolve(value):
    if not isinstance(value, str) or not value:
        return value
    return value if os.path.isabs(value) else os.path.join(ROOT, value)


@functools.lru_cache(maxsize=None)
def load(domain_id):
    """读取并规范化一个域的配置；未知域抛 KeyError。"""
    path = os.path.join(DOMAINS_DIR, domain_id, "domain.yaml")
    if not os.path.isfile(path):
        raise KeyError("unknown domain: %s" % domain_id)
    with open(path, encoding="utf-8") as f:
        cfg = _yaml().safe_load(f) or {}

    cfg["id"] = cfg.get("id") or domain_id
    for key in ("bench", "ctx", "symbols", "score_report"):
        cfg[key] = _resolve(cfg.get(key))
    cfg["skills_dir"] = os.path.join(DOMAINS_DIR, domain_id, "skills")
    cfg["actors"] = tuple(cfg.get("actors") or ())
    cfg["directions"] = tuple(cfg.get("directions") or ())
    cfg["steps_system"] = cfg.get("steps_system") or ""
    cfg["ie_system"] = cfg.get("ie_system") or ""
    cfg["symbols_targets"] = list(cfg.get("symbols_targets") or [])
    cfg["non_message_patterns"] = list(cfg.get("non_message_patterns") or [])
    return cfg


def get(name=None):
    key = (name or os.environ.get("VERISPEC_DOMAIN") or "rrc").strip().lower()
    key = ALIASES.get(key, key)
    return load(key)


def list_domains():
    if not os.path.isdir(DOMAINS_DIR):
        return []
    return sorted(d for d in os.listdir(DOMAINS_DIR)
                  if os.path.isfile(os.path.join(DOMAINS_DIR, d, "domain.yaml")))


def list_cases(name=None):
    d = get(name)
    return sorted(n[:-5] for n in os.listdir(d["bench"]) if n.endswith(".json"))
