# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB / os.environ.get("C110_SRC", "starter")), str(LAB.parent / "hwh" / "solution")]
import capture  # noqa: E402
import fakehw as fh  # noqa: E402
import hwh  # noqa: E402


class Board:
    """The design of example.hwh: a source that ignores backpressure, as the real one does."""

    def __init__(self, lose_beats=0, rename=None, retype=None):
        self.m = fh.Machine(budget=20_000)
        self.lose, self.count, self.lost = lose_beats, 0, 0
        ips = hwh.ip_dict(hwh.load(LAB.parent / "hwh" / "example.hwh"))
        self.dma = fh.AxiDma(self.m.dram, length_width=14)
        self.pg = fh.PacketGenerator(self.packet)
        for name, block in {"capture/axi_dma": self.dma, "capture/packet_generator": self.pg}.items():
            self.m.bus.attach(ips[name]["phys_addr"], ips[name]["addr_range"], block)
        ips["capture/axi_dma"]["parameters"] = {"c_sg_length_width": "14", "c_m_axi_s2mm_data_width": "128"}
        if retype:
            ips["capture/packet_generator"]["type"] = retype
        if rename:
            ips = {k.replace("capture/", rename + "/"): v for k, v in ips.items()}
        self.ol = fh.FakeOverlay(ips, self.m.bus)

    def packet(self, beats):
        """A ramp that keeps counting. If the DMA is not armed yet, the samples are gone."""
        data = np.arange(self.count, self.count + 8 * beats, dtype=np.int16)
        self.count += 8 * beats
        if not self.dma.s2mm.busy:
            self.lost += 1
            return
        if self.lose:
            middle = 8 * (beats // 2)
            data = np.concatenate([data[:middle], data[middle + 8 * self.lose :]])
        self.dma.feed(data)


def test_pynq_rules_bind_both_drivers():
    b = Board()
    assert type(b.ol.capture) is capture.Capture
    assert type(b.ol.capture.packet_generator) is capture.PacketGenerator
    assert type(b.ol.capture.axi_dma) is fh.DMA
    assert type(b.ol.leds_gpio) is fh.DefaultIP  # nobody wrote a driver for this one


def test_the_hierarchy_binds_by_content_not_by_name():
    assert type(getattr(Board(rename="rx0").ol, "rx0")) is capture.Capture


def test_another_ip_version_falls_back_with_a_warning():
    with pytest.warns(UserWarning, match="ignore_version=True"):
        b = Board(retype="xilinx.com:ip:packet_generator:1.1")
    assert type(b.ol.capture.packet_generator) is fh.DefaultIP


@pytest.mark.parametrize("n", [64, 1000, 1001, 4096])                # 1001 needs a 126th beat for its last sample
def test_transfer(n):
    b = Board()
    x = b.ol.capture.transfer(n)
    assert len(x) == n and x.dtype == np.int16 and (x == np.arange(n)).all()
    assert b.lost == 0


def test_captures_are_separate_and_survive_the_buffer():
    b = Board()
    first = b.ol.capture.transfer(64)
    second = b.ol.capture.transfer(64)
    assert type(first) is np.ndarray  # not a view of memory that has been freed
    assert first[0] == 0 and second[0] == 64
    assert b.pg.packets == 2


def test_the_buffer_goes_back_to_the_pool(monkeypatch):
    """512 MB serves every capture on the board, so a driver that keeps its buffers runs dry."""
    freed = []
    monkeypatch.setattr(fh.memory.Buffer, "freebuffer", lambda self: freed.append(self.nbytes))
    Board().ol.capture.transfer(64)
    assert freed == [128]


def test_limits():
    pg = Board().ol.capture.packet_generator
    pg.beats = 4096
    assert pg.beats == 4096
    for bad in (1, 4097):
        with pytest.raises(ValueError):
            pg.beats = bad


def test_lost_samples_are_an_error_not_a_short_array():
    with pytest.raises(RuntimeError, match=r"2048.*1920"):
        Board(lose_beats=8).ol.capture.transfer(1024)


def test_no_warnings_on_a_normal_load():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        Board()
