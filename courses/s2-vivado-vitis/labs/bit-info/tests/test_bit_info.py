# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""bit_info reads what Vivado writes, and says so when a file is cut short or for another chip."""
import struct
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import bit_info as bi  # noqa: E402


def make_bit(part="xczu48dr-ffvg1517-2-e", idcode=0x04AA5093, size=34_437_356, options="", cut=0) -> bytes:
    """The layout of a real file: magic, four text fields, a length, then the configuration data."""
    def field(key: str, text: str) -> bytes:
        raw = text.encode() + b"\0"
        return key.encode() + struct.pack(">H", len(raw)) + raw

    head = b"\x00\x09\x0f\xf0\x0f\xf0\x0f\xf0\x0f\xf0\x00\x00\x01"
    head += field("a", f"top;{options}UserID=0XFFFFFFFF;Version=2026.1") + field("b", part)
    head += field("c", "2026/12/31") + field("d", "12:00:00") + b"e" + struct.pack(">I", size)
    data = b"\xff" * 64 + bi.SYNC + bytes.fromhex("20000000") + bi.WRITE_IDCODE + struct.pack(">I", idcode)
    return head + (data + b"\0" * (size - len(data)))[: size - cut]


def text_of(blob: bytes, want: str = "") -> tuple[str, int]:
    out, bad = bi.describe(bi.read_bit(blob), want)
    return "\n".join(out), bad


def test_a_full_bitstream_for_the_right_chip():
    text, bad = text_of(make_bit(), "xczu48dr")
    assert bad == 0
    assert "100.0 % of a full xczu48dr bitstream (34,437,356 bytes), marked not compressed" in text
    assert "04AA5093, as in other bitstreams for xczu48dr" in text


def test_same_size_but_another_chip():
    text, bad = text_of(make_bit("xczu28dr-ffvg1517-2-e", 0x04A82093), "xczu48dr")
    assert bad == 1
    assert "PROBLEM: this is for xczu28dr-ffvg1517-2-e, and you want xczu48dr" in text


def test_the_revision_digit_does_not_matter():
    assert text_of(make_bit(idcode=0x14AA5093))[1] == 0


def test_an_idcode_that_does_not_fit_the_part_is_reported():
    assert text_of(make_bit(idcode=0x04A82093))[1] == 1


def test_compression_is_read_from_the_header():
    text, bad = text_of(make_bit(size=5_000_000, options="COMPRESS=TRUE;"))
    assert bad == 0 and "marked compressed" in text and "14.5 %" in text


@pytest.mark.parametrize(
    ("blob", "says"), [(make_bit(cut=1000), "cut short"), (b"\xff" * 100, "does not start like a .bit")]
)
def test_damaged_files(blob, says):
    with pytest.raises(ValueError, match=says):
        bi.read_bit(blob)


@pytest.mark.parametrize("bytes_, bits", [(34_437_356, 275_498_848), (2_970_620, 23_764_960), (19_311_092, 154_488_736)])
def test_bits_and_bytes_agree(bytes_, bits):
    assert bytes_ * 8 == bits and bits in {d[0] for d in bi.DEVICES.values()}


def test_command_line(tmp_path):
    f = tmp_path / "x.bit"
    f.write_bytes(make_bit("xczu7ev-ffvc1156-2-e", size=19_311_092))
    r = subprocess.run([sys.executable, str(LAB / "bit_info.py"), str(f), "--want", "xczu48dr"],
                       capture_output=True, text=True, check=False)
    assert r.returncode == 1 and "PROBLEM: this is for xczu7ev" in r.stdout


def test_the_right_chip_in_another_package_is_a_problem():
    """The ZCU208 and the RFSoC 4x2 carry the same chip, so the package is the only warning in the file."""
    blob = make_bit(part="xczu48dr-fsvg1517-2-e")
    assert text_of(blob, "xczu48dr")[1] == 0
    text, bad = text_of(blob, "xczu48dr-ffvg1517")
    assert bad == 1 and "you want xczu48dr-ffvg1517" in text
