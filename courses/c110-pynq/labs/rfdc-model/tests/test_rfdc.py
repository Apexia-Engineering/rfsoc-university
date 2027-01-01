# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The model keeps the driver's rules, and the health report reads them correctly."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import health  # noqa: E402
import rfdc_model as rm  # noqa: E402

TONE = [(1000.0, 0.5)]


@pytest.fixture
def rf():
    return health.model(491.52)


def read(block, nco):
    return rm.peak_mhz(block.capture(TONE), nco, 2457.6)[0]


def test_stored_is_not_applied(rf):
    b = rf.adc_tiles[2].blocks[1]
    b.MixerSettings["Freq"] = -1600.0
    assert b.MixerSettings["Freq"] == -1600.0, "the setting reads back"
    assert read(b, 1228.8) == pytest.approx(1000, abs=0.6), "the hardware has not moved"
    b.UpdateEvent(rm.EVENT_MIXER)
    assert read(b, 1600) == pytest.approx(1000, abs=0.6)


def test_a_tile_event_applies_every_block(rf):
    a, b = rf.adc_tiles[2].blocks[:2]
    other = rf.adc_tiles[0].blocks[0]
    for x, f in ((a, -900.0), (b, -1500.0), (other, -700.0)):
        x.MixerSettings["Freq"] = f
    a.UpdateEvent(rm.EVENT_MIXER)
    assert (a.running_mixer["Freq"], b.running_mixer["Freq"]) == (-900.0, -1500.0)
    assert other.running_mixer["Freq"] == -1228.8, "another tile needs its own event"


@pytest.mark.parametrize("source", [rm.EVNT_SRC_IMMEDIATE, rm.EVNT_SRC_SLICE])
def test_dual_adc_refuses_immediate_and_slice(rf, source):
    with pytest.raises(RuntimeError, match="SetMixerSettings"):
        rf.adc_tiles[0].blocks[0].MixerSettings["EventSource"] = source
    d = rf.dac_tiles[0].blocks[0]
    d.MixerSettings["EventSource"] = rm.EVNT_SRC_IMMEDIATE
    d.MixerSettings["Freq"] = 500.0
    assert d.running_mixer["Freq"] == 500.0


def test_zone_2_mirrors_unless_the_sign_follows(rf):
    """3000 MHz aliases to 1915.2, mirrored. A positive NCO above fs/2 keeps it the right way round."""
    b = rf.adc_tiles[2].blocks[1]
    b.NyquistZone = 2
    for freq, slope in ((3000.0, 1), (-1915.2, -1)):
        b.MixerSettings["Freq"] = freq
        b.UpdateEvent(rm.EVENT_MIXER)
        at = [rm.peak_mhz(b.capture([(f, 0.5)]), 0, 2457.6)[0] for f in (3000.0, 3100.0)]
        assert at[0] == pytest.approx(0, abs=0.6) and at[1] == pytest.approx(slope * 100, abs=0.6)


def test_the_zone_must_be_set_before_the_frequency(rf):
    b = rf.adc_tiles[2].blocks[1]
    b.MixerSettings["Freq"] = 3000.0            # folded while the block still says zone 1
    b.NyquistZone = 2
    b.UpdateEvent(rm.EVENT_MIXER)
    assert b.running_nco == pytest.approx(-1915.2)
    b.MixerSettings["Freq"] = 3000.0            # the same words again, now in zone 2
    b.UpdateEvent(rm.EVENT_MIXER)
    assert b.running_nco == pytest.approx(1915.2)


def test_startup_keeps_and_reset_forgets(rf):
    t = rf.adc_tiles[2]
    b = t.blocks[1]
    b.CalibrationMode = 1
    assert b._cal_running == 2
    t.StartUp()
    assert b._cal_running == 1 and b.MixerSettings["Freq"] == -1228.8
    t.Reset()
    assert b.MixerSettings["Freq"] == 0.0 and b.CalibrationMode == 2


def test_lock_says_nothing_about_the_rate():
    right, wrong = health.model(491.52), rm.Rfdc(500.0)
    t = wrong.adc_tiles[2]
    assert t.PLLLockStatus == right.adc_tiles[2].PLLLockStatus == rm.LOCKED
    assert t.blocks[0].BlockStatus["SamplingFreq"] == 4.9152 and t.true_gsps == pytest.approx(5.0)
    assert rm.Rfdc(245.76).adc_tiles[2].PLLLockStatus == rm.UNLOCKED
    ext = rm.Rfdc(0)
    ext.adc_tiles[0].source = rm.CLK_SRC_EXT
    assert ext.adc_tiles[0].PLLLockStatus == rm.LOCKED, "a bypassed PLL always reads locked"


def levels(rf, **kw):
    return [x for level, x in health.report(rf, **kw) if level == "BAD"]


def test_report(rf):
    assert levels(rf) == []
    assert any("calls for mode 1" in x for _, x in health.report(rf, signal_mhz=2100))
    assert not any("calls for" in x for _, x in health.report(rf, signal_mhz=1000))
    dead = levels(rm.Rfdc(0))
    assert any("waiting for a clock" in x for x in dead) and any("not locked" in x for x in dead)
    rf.adc_tiles[2].blocks[1].DecimationFactor = 4
    assert levels(rf) == ["ADC tile 226 block 1: 1228.8 MSPS complex after x4, needs a 153.6 MHz stream clock, "
                          "but the fabric runs at 307.2 MHz"]
    rf.fabric_reset_released = False
    assert rf.IPStatus["ADCTileStatus"][0]["TileState"] != 15


def test_dac_words_count_i_and_q(rf):
    """The driver counts 16-bit words, and a DAC takes I and Q on one stream: 16 words, 8 samples."""
    dac = [x for _, x in health.report(rf) if "DAC tile" in x and "stream clock" in x]
    assert rf.dac_tiles[0].blocks[0].FabWrVldWords == 16
    assert len(dac) == 2 and all("needs a 307.2 MHz stream clock" in x for x in dac)


def test_status_has_the_drivers_order(rf):
    """XRFdc_TileStatus in the C driver: what a printed IPStatus looks like."""
    want = ["IsEnabled", "TileState", "BlockStatusMask", "PowerUpState", "PLLState"]
    assert list(rf.IPStatus["ADCTileStatus"][0]) == want


def test_stages():
    assert [health.stage(k) for k in (0, 6, 12, 14, 15)] == [health.STAGES[i][1] for i in (0, 2, 3, 4, 5)]
    assert np.all([health.cal_mode_for(f, 4915.2) == m for f, m in ((1000, 2), (1966, 2), (1967, 1), (2900, 1), (3000, 2))])
