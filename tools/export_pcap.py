"""把 R4 UPER 十六进制字节流一键封装成标准 PCAP 文件。

纯 Python 标准库实现（struct + time + argparse + pathlib），零第三方依赖。

对外 API：
    write_uper_pcap(hex_packets, out_path, linktype=147) -> Path

CLI：
    py -3.12 tools/export_pcap.py <hex 文件路径或逗号分隔 hex 串> -o out.pcap

诚实说明（重要）
----------------
默认 ``linktype=147`` 对应 libpcap 的 ``DLT_USER0``（用户自定义链路层类型）。
Wireshark 打开这类 PCAP 时**不会**自动把 payload 解成 NR-RRC 协议树；需要用户
手动通过 ``Decode As`` 指定协议，或加载自定义 dissector。本模块只负责把 UPER
字节流按标准 PCAP 容器落盘，不做任何协议自动识别或解码。
"""
from __future__ import annotations

import argparse
import re
import struct
import sys
import time
from pathlib import Path
from typing import Optional, Sequence

#: 默认链路层类型：DLT_USER0（用户自定义，非内置 NR-RRC）。
DEFAULT_LINKTYPE = 147

#: Global Header：magic(u32 LE) major(u16) minor(u16) thiszone(i32)
#: sigfigs(u32) snaplen(u32) network(u32)，共 24 字节。
_GLOBAL_HEADER = struct.Struct("<IHHiIII")
#: Record Header：ts_sec(u32) ts_usec(u32) incl_len(u32) orig_len(u32)，共 16 字节。
_RECORD_HEADER = struct.Struct("<IIII")

_MAGIC = 0xA1B2C3D4
_MAJOR = 2
_MINOR = 4
_THISZONE = 0
_SIGFIGS = 0
_SNAPLEN = 65535

_WHITESPACE = re.compile(r"\s+")


def _parse_hex(hex_str: str, index: int) -> bytes:
    """解析单个 hex 串；允许空格/换行/大小写混排，非法时抛出带包序号的 ValueError。"""
    cleaned = _WHITESPACE.sub("", hex_str or "")
    if not cleaned:
        raise ValueError(f"第 {index + 1} 个包的 hex 为空")
    try:
        return bytes.fromhex(cleaned)
    except ValueError as exc:
        raise ValueError(f"第 {index + 1} 个包的 hex 非法: {exc}") from exc


def write_uper_pcap(
    hex_packets: list[str],
    out_path: str | Path,
    linktype: int = DEFAULT_LINKTYPE,
) -> Path:
    """把一组 UPER hex 包写入标准 little-endian PCAP 文件。

    参数:
        hex_packets: 每个元素是一个包的十六进制串（可含空白、大小写混排）。
        out_path: 输出 PCAP 路径；父目录不存在时会自动创建。
        linktype: PCAP Global Header 的 network 字段，默认 147（DLT_USER0）。
            注意 147 是用户自定义链路层类型，Wireshark 不会自动解码为 NR-RRC，
            需要手动 Decode As 或加载自定义 dissector。

    返回:
        输出文件的 :class:`pathlib.Path`。

    异常:
        ValueError: 任一 hex 串非法或为空（错误信息指明是第几个包）。
        OSError: 文件写入失败。
    """
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    raw_packets = [_parse_hex(h, i) for i, h in enumerate(hex_packets)]

    base_sec = int(time.time())
    with out.open("wb") as fh:
        fh.write(
            _GLOBAL_HEADER.pack(
                _MAGIC, _MAJOR, _MINOR, _THISZONE, _SIGFIGS, _SNAPLEN, linktype
            )
        )
        for idx, raw in enumerate(raw_packets):
            # ts_sec = now + idx，usec = 0，incl_len = orig_len = len(raw)。
            fh.write(_RECORD_HEADER.pack(base_sec + idx, 0, len(raw), len(raw)))
            fh.write(raw)

    return out


def _load_packets(input_arg: str) -> list[str]:
    """input 既可是 hex 文件路径（按非空行切包），也可是逗号分隔的内联 hex 串。"""
    candidate = Path(input_arg)
    if candidate.is_file():
        text = candidate.read_text(encoding="utf-8-sig")
        packets = [line.strip() for line in text.splitlines() if line.strip()]
        if not packets:
            raise ValueError("hex 文件为空，未解析到任何包")
        return packets
    return [part.strip() for part in input_arg.split(",") if part.strip()]


def main(argv: Optional[Sequence[str]] = None) -> int:
    """命令行入口；成功打印输出文件绝对路径并返回 0。"""
    parser = argparse.ArgumentParser(
        prog="export_pcap",
        description="把 R4 UPER 十六进制字节流封装成标准 PCAP 文件（纯标准库）。",
    )
    parser.add_argument(
        "input",
        help="hex 文件路径，或逗号分隔的内联 hex 串；默认 linktype=147 (DLT_USER0)。",
    )
    parser.add_argument("-o", "--out", required=True, help="输出 PCAP 文件路径。")
    parser.add_argument(
        "--linktype",
        type=int,
        default=DEFAULT_LINKTYPE,
        help="PCAP network 字段（默认 147 = DLT_USER0，需手动 Decode As）。",
    )

    args = parser.parse_args(argv)

    try:
        packets = _load_packets(args.input)
        out = write_uper_pcap(packets, args.out, linktype=args.linktype)
    except (ValueError, OSError) as exc:
        print(f"export-pcap 失败: {exc}", file=sys.stderr)
        return 2

    print(out.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
