# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The driver against a board made of the golden model and an ideal cable."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "sw"))
import analyzer as an  # noqa: E402
from analyzer import acceptance, model, regs, wavegen  # noqa: E402


class Regs(dict):
    def read(self, addr):
        return self.get(addr, 0)

    def write(self, addr, value):
        self[addr] = value


class FakeBoard:
    """Registers that behave like the RTL's, a loopback with no loss, and white noise."""

    def __init__(self, khz=307200, adc_noise=-69.0):
        self.info = Regs({0x00: an.BUILD_ID, 0x04: 0xC0FFEE01, 0x10: khz, 0x14: 307200})
        self.ctrl, self.spec = Regs({0x00: an.CTRL_ID}), Regs({regs.ID: regs.ID_VALUE})
        self.cable, self.noise, self.words, self.status = True, adc_noise, np.zeros(16384, np.uint32), an.DONE
        self.rng, self.mixers_set = np.random.default_rng(8), False
        self.spec.write, self.ctrl_writes = self._spec_write, []
        plain = self.ctrl.write

        def ctrl_write(addr, value):
            self.ctrl_writes.append((addr, value))
            plain(addr, value)
            if addr == 0x10 and self.ctrl.get(0x04, 0) & an.PLAY | (not self.ctrl.get(0x04, 0) & an.TRIGGER):
                self.ctrl[0x14] = self.status
        self.ctrl.write = ctrl_write

    def set_mixers(self):
        self.mixers_set = True

    def load(self, words):
        assert not self.ctrl.get(0x04, 0) & an.PLAY, "the table is rewritten while it plays"
        self.words[:len(words)] = words

    def signal(self, n):
        x = np.zeros(n, complex)
        if self.cable and self.ctrl.get(0x04, 0) & an.PLAY:
            x = np.resize(wavegen.from_words(self.words[:self.ctrl[0x08] + 1]), n)
        s = np.sqrt(10 ** (self.noise / 10) / 2)
        return x + s * (self.rng.standard_normal(n) + 1j * self.rng.standard_normal(n))

    def _spec_write(self, addr, value):
        if addr == regs.AVG_LOG2:
            self.k = value
        if addr == regs.CTRL and value & regs.CTRL_START:
            w = wavegen.to_words(self.signal(model.NFFT << self.k))
            i, q = (v.astype(np.uint16).astype(np.int16).astype(np.int64) for v in (w & 0xFFFF, w >> 16))
            power = regs.power_to_words(model.measure(i, q, self.k))
            self.spec.update({regs.POWER + 4 * n: int(v) for n, v in enumerate(power)})
            self.spec[regs.STATUS] = regs.STATUS_DONE

    def dma_start(self, n):
        self.asked = n

    def dma_wait(self):
        return wavegen.to_words(self.signal(self.asked))


def test_acceptance_end_to_end():
    hw = FakeBoard()

    def ask(text):
        hw.cable = "terminator" not in text
    board = an.Analyzer(hw)
    lab = 20 * np.log10(0.25 * np.sqrt(2)) - 0.1
    cap = board.acceptance(lab, ask=ask, soak_s=0.05)
    verdicts = acceptance.judge(cap)
    print(acceptance.report(cap, verdicts))
    assert [v.passed for v in verdicts] == [True] * 5 + [False], "only the 60 s soak may fail here"
    assert "c0ffee01" in cap.info["flow"]


def test_play_uses_the_last_index_and_closes_the_loop():
    hw = FakeBoard()
    real = an.Analyzer(hw).play([(1300.0, 0.25), (1300.15, 0.1)])
    assert hw.ctrl[0x08] == an.LOOP - 1
    assert real[0] == pytest.approx(1300.0, abs=1e-9)
    assert abs(real[1] - 1300.15) < 0.0096, "half a step of the 19 kHz grid"


def test_refuses_a_sum_that_clips():
    with pytest.raises(ValueError, match="back off"):
        an.Analyzer(FakeBoard()).play([(1300.0, 0.4), (1300.3, 0.4)])


def test_capture_and_its_complaints():
    hw = FakeBoard()
    board = an.Analyzer(hw)
    board.play([(1300.0, 0.25)])
    x = board.capture(4096)
    assert len(x) == 4096 and abs(np.abs(x).mean() - 0.3535) < 0.01
    assert (0x0C, 4096) in hw.ctrl_writes
    hw.status = an.DONE | an.OVERFLOW
    with pytest.raises(RuntimeError, match="missing"):
        board.capture(4096)
    hw.status = an.BUSY
    with pytest.raises(TimeoutError, match="trigger"):
        board.capture(4096, timeout_s=0.01)
    with pytest.raises(ValueError):
        board.capture(4098)


@pytest.mark.parametrize("khz", [0, 245760, 307300])
def test_stops_before_a_clock_that_is_not_there(khz):
    hw = FakeBoard(khz=khz)
    hw.ctrl.read = None                     # touching the far side would hang a real bus
    with pytest.raises(RuntimeError, match="fabric clock"):
        an.Analyzer(hw)
    assert not hw.mixers_set


def test_sets_the_mixers_once_the_clocks_are_right():
    hw = FakeBoard()
    an.Analyzer(hw)
    assert hw.mixers_set
