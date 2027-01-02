# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Every fault the lesson describes must be named, and a healthy board must pass."""
import os
import sys

import numpy as np
import pytest

LAB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, LAB)
import all_channels as ac  # noqa: E402


def run(fault, **k):
    return ac.report(ac.simulate(fault, **k), "t")


@pytest.mark.parametrize("n", [4, 8])
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_healthy_board_passes(n, seed):
    text, good = run("healthy", n_ch=n, seed=seed)
    assert good, text


@pytest.mark.parametrize("fault,word", [
    ("one-leg", "one lead of the pair"), ("open", "noise only"), ("zeros", "every sample is zero"),
    ("wrong-band", "wrong balun band"), ("overload", "15 dB itself"), ("hot", "clipping"), ("one-channel", "one channel several times"),
    ("stale", "identical samples")])
def test_each_fault_is_named(fault, word):
    text, good = run(fault)
    assert not good
    assert word in text, text


@pytest.mark.parametrize("fault", ["one-leg", "open", "zeros", "wrong-band", "overload", "hot"])
def test_only_the_bad_channel_is_blamed(fault):
    rows, _ = ac.judge(ac.simulate(fault))
    assert [c.name for c, v, _ in rows if v != "normal"] == ["ADC 226 ch 0"]


def test_one_channel_read_four_times_is_not_identical_data():
    # Separate bursts from one ADC differ sample by sample, and still agree in level far too well.
    ch = ac.simulate("one-channel")
    assert not np.array_equal(ch[0].samples, ch[1].samples)
    levels = [c.level_db for c in ch]
    assert 0 < max(levels) - min(levels) < ac.TOO_EQUAL_DB


def test_level_scatter_is_what_the_lesson_derives():
    # One channel, many captures: 6.14 x 10^(-SNR/20) dB, with the SNR against the mean noise in the bin.
    levels = np.array([ac.simulate("healthy", n_ch=1, seed=s)[0].level_db for s in range(200)])
    c = ac.simulate("healthy", n_ch=1)[0]
    mean_snr = c.snr_db + 10 * np.log10(np.log(2))         # the helper uses the median, 1.6 dB below the mean
    assert levels.std() == pytest.approx(6.14 * 10 ** (-mean_snr / 20), rel=0.2)


def test_noise_floor_matches_the_data_sheet():
    # -152.5 dBFS/Hz in a 1.2 MHz wide bin, less 6.02 dB for complex samples, less 1.59 dB from mean to median.
    c = ac.simulate("healthy", n_ch=1)[0]
    assert c.level_db - c.snr_db == pytest.approx(-152.5 + 60.79 - 6.02 - 1.59, abs=0.4)


@pytest.mark.parametrize("d,word", [(-3.0, "loose connector"), (-6.0, "one lead"), (-10.0, "wrong balun band"),
                                    (-15.0, "15 dB itself"), (-20.0, "wrong balun band"), (5.0, "wrong balun band")])
def test_each_size_of_drop_has_its_own_name(d, word):
    rows, _ = ac.judge([ac.Channel(f"c{i}", -10 + 0.1 * i, 80) for i in range(3)] + [ac.Channel("bad", -9.9 + d, 80)])
    assert word in rows[3][2], rows[3]


def test_a_neighbours_leak_is_not_a_signal():
    # DS926 puts crosstalk near -75 dBc. That is a clean line in the spectrum, and still not your cable.
    leak = ac.simulate("healthy", n_ch=1, level_db=-10.5 - 75)[0]
    assert leak.snr_db > 8 and not leak.heard
    assert not ac.Channel("weak", -45.0, 13.0).heard and ac.Channel("weak", -45.0, 40.0).heard


def test_stuck_data():
    c = ac.look("x", np.full(64, 0.25 + 0.1j))
    assert c.state == "stuck" and not c.heard


def test_two_channels_compare_with_the_louder():
    rows, _ = ac.judge([ac.Channel("a", -10, 80), ac.Channel("b", -16, 75)])
    assert [v for _, v, _ in rows] == ["normal", "wrong"]
    assert "one lead" in rows[1][2]


def test_paths_are_judged_apart():
    low = [ac.Channel(f"l{i}", -10 + 0.3 * i, 80, "low") for i in range(3)]
    mid = [ac.Channel(f"m{i}", -14 - 0.3 * i, 80, "mid") for i in range(3)]
    assert ac.report(low + mid, "t")[1]
    for c in mid:
        c.path = "low"
    assert not ac.report(low + mid, "t")[1]


def test_only_the_cabled_tiles_are_judged():
    ch = ac.simulate("open")
    assert [c.name for c in ac.only(ch, [224, 225])] == ["ADC 224 ch 0", "ADC 225 ch 0"]
    assert ac.report(ac.only(ch, [224, 225]), "t")[1] and not ac.report(ac.only(ch, None), "t")[1]


def links(dac, adc, pairs, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    return [{"dac": d, "adc": a, "level_db": dac[d] + adc[a] + noise * rng.standard_normal()} for d, a in pairs]


def test_solver_separates_dac_from_adc():
    dac = {"D2": -10.0, "D3": -11.2}
    adc = {"A0": 0.6, "A1": -0.2, "A2": -0.1, "A3": -0.3}
    got_d, got_a, err = ac.solve_links(links(dac, adc, [(d, a) for d in dac for a in adc]))
    assert err < 1e-9
    for k in adc:
        assert got_a[k] == pytest.approx(adc[k])           # these already average zero
    for k in dac:
        assert got_d[k] == pytest.approx(dac[k])


def test_solver_refuses_what_cannot_be_known():
    # One cabling alone: each DAC meets one ADC, so nothing ties the two ADCs together.
    with pytest.raises(ValueError, match="swap two cables"):
        ac.solve_links(links({"D2": -10, "D3": -11}, {"A0": 0, "A1": 0}, [("D2", "A0"), ("D3", "A1")]))


def test_solver_reports_poor_repeatability():
    dac, adc = {"D2": -10.0, "D3": -11.0}, {"A0": 0.5, "A1": -0.5, "A2": 0.1, "A3": -0.1}
    _, _, err = ac.solve_links(links(dac, adc, [(d, a) for d in dac for a in adc] * 2, noise=1.0))
    assert 0.5 < err < 1.5


def test_table(tmp_path, capsys):
    f = tmp_path / "levels.csv"
    f.write_text("channel,level_dbfs,snr_db,path\nADC 224 ch 0,-1.8,,low\nADC 224 ch 1,-2.1,,low\n"
                 "ADC 224 ch 2,-7.9,,low\nADC 224 ch 3,,,low\n")
    assert ac.main(["--table", str(f)]) == 1
    out = capsys.readouterr().out
    assert "3 channels" in out and "FAIL: look at ADC 224 ch 2" in out


def test_a_silent_channel_in_a_table_is_noise_whatever_its_snr(tmp_path, capsys):
    # The evaluation tool's SNR is against full scale, so it looks fine with no tone at all.
    f = tmp_path / "levels.csv"
    f.write_text("channel,level_dbfs,snr_db\nADC 224 ch 0,-1.8,55\nADC 224 ch 1,-2.1,55\nADC 224 ch 2,-88,55\n")
    assert ac.main(["--table", str(f)]) == 1
    assert "noise only" in capsys.readouterr().out


@pytest.mark.parametrize("name,n", [("levels-zcu208.csv", 8), ("levels-zcu216.csv", 16)])
def test_templates_list_every_adc_and_start_empty(name, n):
    with open(os.path.join(LAB, name)) as f:
        assert len(f.read().strip().splitlines()) == n + 1
    assert ac.main(["--table", os.path.join(LAB, name)]) == 1


def test_links_command(tmp_path, capsys):
    import json
    f = tmp_path / "a.json"
    f.write_text(json.dumps(links({"DAC 230": -10, "DAC 231": -11}, {"ADC 224 ch 0": 0.2, "ADC 225 ch 0": -0.2},
                                  [(d, a) for d in ("DAC 230", "DAC 231") for a in ("ADC 224 ch 0", "ADC 225 ch 0")])))
    assert ac.main(["--links", str(f)]) == 0
    assert "+0.20 dB" in capsys.readouterr().out


def test_unconnected_links_give_an_error_not_a_traceback(tmp_path, capsys):
    import json
    f = tmp_path / "a.json"
    f.write_text(json.dumps(links({"D2": -10, "D3": -11}, {"A0": 0, "A1": 0}, [("D2", "A0"), ("D3", "A1")])))
    assert ac.main(["--links", str(f)]) == 1
    assert "error: no shared DAC connects A0 to A1" in capsys.readouterr().out
