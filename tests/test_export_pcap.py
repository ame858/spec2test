"""tools/export_pcap.py 的验收测试：PCAP 容器结构、字节序、包顺序与时间戳。

说明：linktype=147 是 DLT_USER0（用户自定义链路层），Wireshark 不会自动解码为
NR-RRC；本测试只校验 PCAP 容器与原始字节，不做任何协议自动解码断言。
"""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import export_pcap  # noqa: E402


def _read_pcap(path: Path):
    """解析 PCAP，返回 (network, records, raw_bytes)。

    records 元素为 (ts_sec, ts_usec, incl_len, orig_len, payload)。
    """
    data = Path(path).read_bytes()
    network = struct.unpack_from("<I", data, 20)[0]
    records = []
    off = 24
    while off < len(data):
        ts_sec, ts_usec, incl_len, orig_len = struct.unpack(
            "<IIII", data[off:off + 16]
        )
        payload = data[off + 16:off + 16 + incl_len]
        records.append((ts_sec, ts_usec, incl_len, orig_len, payload))
        off += 16 + incl_len
    return network, records, data


def test_single_packet_length_and_magic(tmp_path):
    raw = bytes.fromhex("0011223344")
    out = tmp_path / "one.pcap"
    export_pcap.write_uper_pcap(["0011223344"], out)

    data = out.read_bytes()
    # Global Header 24 + Record Header 16 + payload len(raw)。
    assert len(data) == 24 + 16 + len(raw)
    # little-endian magic 0xA1B2C3D4 的字节序。
    assert data[:4] == b"\xd4\xc3\xb2\xa1"


def test_multiple_packets_order_length_and_timestamps(tmp_path):
    hex_list = ["DEADBEEF", "00112233", "AABBCCDD"]
    raws = [bytes.fromhex(h) for h in hex_list]
    out = tmp_path / "multi.pcap"
    export_pcap.write_uper_pcap(hex_list, out)

    network, records, data = _read_pcap(out)

    expected_len = 24 + sum(16 + len(r) for r in raws)
    assert len(data) == expected_len

    # payload 逐字节相等，顺序与输入一致。
    assert [rec[4] for rec in records] == raws

    # ts_sec 严格递增：now, now+1, now+2。
    secs = [rec[0] for rec in records]
    assert secs == [secs[0], secs[0] + 1, secs[0] + 2]
    assert all(rec[1] == 0 for rec in records)
    assert all(rec[2] == rec[3] == len(rec[4]) for rec in records)


def test_default_linktype_is_147(tmp_path):
    out = tmp_path / "default.pcap"
    export_pcap.write_uper_pcap(["00"], out)

    network, _, data = _read_pcap(out)
    # Global Header network 字段：offset 20，小端 u32。
    assert struct.unpack_from("<I", data, 20)[0] == 147
    assert network == 147


def test_custom_linktype_roundtrip(tmp_path):
    out = tmp_path / "custom.pcap"
    export_pcap.write_uper_pcap(["00"], out, linktype=12)

    network, _, data = _read_pcap(out)
    assert struct.unpack_from("<I", data, 20)[0] == 12
    assert network == 12


def test_invalid_hex_raises_value_error(tmp_path):
    with pytest.raises(ValueError, match="第 2 个包"):
        export_pcap.write_uper_pcap(["0011", "ZZXX"], tmp_path / "bad.pcap")


def test_hex_with_spaces_and_newlines_parses(tmp_path):
    out = tmp_path / "whitespace.pcap"
    export_pcap.write_uper_pcap(["00 11 22\n33", "  aabb  "], out)

    _, records, _ = _read_pcap(out)
    assert records[0][4] == bytes.fromhex("00112233")
    assert records[1][4] == bytes.fromhex("aabb")


def test_main_cli_returns_zero(tmp_path):
    out = tmp_path / "cli.pcap"
    rc = export_pcap.main(["0011223344", "-o", str(out)])
    assert rc == 0
    assert out.exists()
    assert out.stat().st_size == 24 + 16 + 5
