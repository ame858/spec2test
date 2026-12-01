"""为 start.bat 计算前端源码指纹，避免文件时间戳导致跳过必要构建。"""
import hashlib
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "webapp")
STAMP = os.path.join(WEB, ".next", "verispec-source.sha256")
SOURCE_DIRS = ("app", "components", "lib", "views", "public")
SOURCE_FILES = ("package.json", "package-lock.json", "next.config.ts", "tsconfig.json")


def digest():
    paths = []
    for name in SOURCE_DIRS:
        base = os.path.join(WEB, name)
        if not os.path.isdir(base):
            continue
        for current, dirs, files in os.walk(base):
            dirs[:] = sorted(d for d in dirs if d not in ("node_modules", ".next"))
            paths.extend(os.path.join(current, filename) for filename in sorted(files))
    paths.extend(os.path.join(WEB, name) for name in SOURCE_FILES if os.path.isfile(os.path.join(WEB, name)))
    h = hashlib.sha256()
    for path in sorted(set(paths)):
        rel = os.path.relpath(path, WEB).replace("\\", "/")
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        with open(path, "rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                h.update(chunk)
    return h.hexdigest()


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    current = digest()
    if mode == "write":
        os.makedirs(os.path.dirname(STAMP), exist_ok=True)
        with open(STAMP, "w", encoding="ascii") as target:
            target.write(current + "\n")
        return 0
    try:
        with open(STAMP, encoding="ascii") as source:
            recorded = source.read().strip()
    except OSError:
        recorded = ""
    return 0 if recorded == current else 1


if __name__ == "__main__":
    raise SystemExit(main())
