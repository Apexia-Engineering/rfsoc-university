# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the smoke test's analysis and its pass or fail decisions, with no board.

The spectrum code must put a tone at the right frequency and level, and the judge must
fail every fault a learner can cause with two SMA cables: a missing cable, a split
cable, a clipped ADC and a DAC on the wrong frequency.
"""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import smoke_test as st  # noqa: E402

BIN = st.FS / st.N


def tone(freq_hz, amplitude=1.0, n=st.N, phase=0.3):
    t = np.arange(n) / st.FS
    return amplitude * np.exp(2j * np.pi * (freq_hz - st.FC) * t + 1j * phase)


@pytest.mark.parametrize("amplitude", [1.0, 0.5, 0.1, 0.01])
def test_tone_on_a_bin_reads_its_amplitude(amplitude):
    f = st.FC - 381 * BIN                     # 1000.2 MHz, exactly on a bin
    m = st.measure(tone(f, amplitude), f)
    assert m.level_db == pytest.approx(20 * np.log10(amplitude), abs=0.01)
    assert m.peak_hz == pytest.approx(f)


def test_tone_between_two_bins_loses_at_most_the_window_scallop():
    f = st.FC - 381.5 * BIN                   # worst case: half a bin off
    m = st.measure(tone(f, 0.5), f)
    loss = 20 * np.log10(0.5) - m.level_db
    assert 0.75 < loss < 0.90                 # 4-term Blackman-Harris: 0.83 dB
    assert abs(m.error_bins) == pytest.approx(0.5)


@pytest.mark.parametrize("freq_mhz", [300.0, 1000.0, 1228.8, 1500.0, 2100.0])
def test_frequency_axis_both_sides_of_the_centre(freq_mhz):
    # A sign or fftshift mistake moves every tone except the one at the centre.
    m = st.measure(tone(freq_mhz * 1e6, 0.3), freq_mhz * 1e6)
    assert abs(m.error_bins) <= 0.5
    assert m.snr_db > 120                     # window leakage only: no noise in this tone


def test_frequency_outside_the_band_is_an_error():
    with pytest.raises(ValueError, match="outside the captured band"):
        st.measure(tone(1000e6), 2600e6)


def test_window_is_the_periodic_blackman_harris():
    w = st.blackman_harris(8)
    assert w[0] == pytest.approx(0.00006, abs=1e-5)
    assert w[4] == pytest.approx(1.0)         # the peak sits at n/2 in the periodic form
    assert np.sum(w) / 8 == pytest.approx(0.35875)


def test_healthy_loopback_passes_and_names_the_pairs():
    r = st.run_simulated()
    assert r.passed, st.report(r)
    assert [(p.tx, p.rx) for p in r.pairs] == [(0, 2), (1, 3)]
    assert "PASS: loopback pairs DAC 0 -> ADC 2, DAC 1 -> ADC 3" in st.report(r)


def test_any_one_to_one_cabling_passes():
    r = st.run_simulated({0: 0, 1: 1})
    assert r.passed, st.report(r)
    assert [p.rx for p in r.pairs] == [0, 1]


def test_report_says_when_captures_are_simulated():
    assert st.report(st.run_simulated()).startswith("SIMULATED CAPTURES")


def test_missing_cable_fails():
    r = st.run_simulated({0: 2})
    assert not r.passed
    assert r.pairs[1].rx is None
    assert any("found 1 loopback pair(s), expected 2" in m for m in r.problems)


def test_no_cables_at_all_fails():
    r = st.run_simulated({})
    assert not r.passed
    assert "FAIL: loopback pairs none" in st.report(r)


def test_split_cable_fails_on_isolation():
    r = st.run_simulated({0: (2, 3), 1: 1})
    assert not r.passed
    assert any("between ADC" in m for m in r.pairs[0].problems)


def test_two_dacs_into_one_adc_fails():
    r = st.run_simulated({0: 2, 1: 2})
    assert not r.passed
    assert "two DACs reached the same ADC" in r.problems


def test_clipping_shows_up_as_a_short_gain_step():
    # +9 dB of link gain drives a 0.5 tone to 1.41: the I and Q rails clip at 1.0.
    r = st.run_simulated(link_db=9.0)
    assert not r.passed
    assert any("halving the gain moved the tone" in m for p in r.pairs for m in p.problems)


def test_mistuned_dac_fails_on_frequency():
    r = st.run_simulated(freq_error_hz=1.5e6)   # 2.5 bins off
    assert not r.passed
    assert any("expected 1000.000 MHz" in m for m in r.pairs[0].problems)


def test_small_tuning_error_inside_the_tolerance_passes():
    assert st.run_simulated(freq_error_hz=0.6e6).passed     # one bin off


class FakeChannel:
    """A transmitter or receiver channel with the attributes run_board() touches."""

    def __init__(self, board, index):
        self.board, self.index = board, index
        self.control = type("Control", (), {"enable": False, "gain": 0.0})()
        self.dac_block = type("Dac", (), {"OutputCurr": 19993, "MixerSettings": {"Freq": 1228.8, "FineMixerScale": 1}})()
        self.adc_block = type("Adc", (), {"DSA": {"Attenuation": 0.0}, "MixerSettings": {"Freq": -1228.8}})()

    def transfer(self, n):
        if self.board.fail:
            raise RuntimeError("DMA channel not idle")
        on = [ch for ch in self.board.tx if ch.control.enable]
        assert len(on) == 1                              # one transmitter at a time
        ch = on[0]
        return self.board.capture(ch.index, ch.dac_block.MixerSettings["Freq"] * 1e6, ch.control.gain, n)[self.index]


@pytest.fixture
def fake_board(monkeypatch):
    class Board:
        fail = False
        capture = staticmethod(st.simulated_capture({0: 2, 1: 3}))

        def __init__(self, _bit):
            self.tx = [FakeChannel(self, i) for i in range(2)]
            rx = [FakeChannel(self, i) for i in range(4)]
            self.radio = type("Radio", (), {"transmitter": type("T", (), {"channel": self.tx}),
                                            "receiver": type("R", (), {"channel": rx})})
            Board.last = self

        def init_rf_clks(self):
            pass

    for name in ("pynq", "pynq.overlays", "pynq.overlays.base"):
        monkeypatch.setitem(sys.modules, name, type(sys)(name))
    sys.modules["pynq.overlays.base"].BaseOverlay = Board
    return Board


def test_board_run_reports_the_settings_and_turns_every_dac_off(fake_board):
    r = st.run_board()
    assert r.passed, st.report(r)
    assert "  settings: DAC current 19993 uA, mixer scale 1, ADC attenuation 0 dB" in st.report(r)
    assert not any(ch.control.enable for ch in fake_board.last.tx)


def test_an_overlay_with_another_band_is_refused_before_any_dac_starts(fake_board, monkeypatch):
    # The ZCU216's base overlay mixes by -614.4 MHz. A healthy board must not be told that it failed.
    monkeypatch.setattr(FakeChannel, "adc_block", property(lambda ch: type("Adc", (), {
        "MixerSettings": {"Freq": -614.4}})(), lambda ch, v: None), raising=False)
    monkeypatch.setattr(FakeChannel, "transfer", lambda ch, n: pytest.fail("captured in the wrong band"))
    with pytest.raises(SystemExit, match="614.4 MHz"):
        st.run_board()
    assert not any(ch.control.enable for ch in fake_board.last.tx)


def test_settings_that_cannot_be_read_do_not_spoil_the_result(fake_board, monkeypatch):
    monkeypatch.setattr(FakeChannel, "adc_block", property(lambda ch: type("Adc", (), {
        "MixerSettings": {"Freq": -1228.8}})(), lambda ch, v: None), raising=False)
    r = st.run_board()
    assert r.passed and "settings: could not be read" in st.report(r)


def test_board_run_turns_every_dac_off_when_a_capture_fails(fake_board):
    fake_board.fail = True
    with pytest.raises(RuntimeError):
        st.run_board()
    assert not any(ch.control.enable for ch in fake_board.last.tx)


def test_command_line_exit_codes(capsys):
    assert st.main(["--simulate"]) == 0
    assert "PASS" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        st.main(["--simulate", "-n", "8"])                   # transfer() needs 16 or more
    with pytest.raises(SystemExit):
        st.main([])                                          # --board or --simulate is required
