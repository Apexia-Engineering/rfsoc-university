# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The temperature conversion on a pretend sysfs, and the verdicts."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import health  # noqa: E402

# What Linux's xilinx-ams driver reports: 509.314 K full scale over 16 bits, and 280.23 K of offset.
SCALE = 509314 / 65536
OFFSET = -36058


def raw_for(celsius):
    return round(celsius * 1000 / SCALE - OFFSET)


def sysfs(tmp_path, readings, labels=True):
    d = tmp_path / "iio:device0"
    d.mkdir()
    for i, (name, c) in enumerate(readings.items()):
        (d / f"in_temp{i}_raw").write_text(f"{raw_for(c)}\n")
        (d / f"in_temp{i}_scale").write_text(f"{SCALE:.9f}\n")
        (d / f"in_temp{i}_offset").write_text(f"{OFFSET}\n")
        if labels:
            (d / f"in_temp{i}_label").write_text(name + "\n")
    return str(tmp_path)


def test_conversion_round_trips(tmp_path):
    want = {"Temp_LPD": 41.3, "Temp_FPD": 42.0, "Temp_PL": 47.8}
    got = health.temperatures(sysfs(tmp_path, want))
    assert got.keys() == want.keys()
    for k in want:
        assert got[k] == pytest.approx(want[k], abs=0.01)


def test_raw_code_against_the_monitor_guide(tmp_path):
    # UG580: T = code x 509.314 / 65536 - 280.23. Code 42000 is 46.18 C.
    d = tmp_path / "iio:device0"
    d.mkdir()
    for k, v in (("raw", 42000), ("scale", SCALE), ("offset", OFFSET)):
        (d / f"in_temp0_{k}").write_text(str(v))
    assert health.temperatures(str(tmp_path))["in_temp0"] == pytest.approx(42000 * 509.314 / 65536 - 280.23, abs=0.02)


def test_no_sensor_is_not_a_failure(tmp_path, capsys):
    assert health.main([], root=str(tmp_path)) == 0
    assert "no temperature sensor" in capsys.readouterr().out


@pytest.mark.parametrize("c,verdict", [(-10, "wrong"), (16, "wrong"), (18, "normal"), (45, "normal"), (70, "normal"),
                                       (90, "check"), (97, "wrong"), (110, "wrong")])
def test_temperature_verdicts(c, verdict):
    assert health.judge_temperature(c)[0] == verdict


def test_room_temperature_moves_the_floor():
    assert health.judge_temperature(24, room_c=30)[0] == "wrong"


def tile(state=15, pll=1, enabled=1):
    return {"IsEnabled": enabled, "TileState": state, "PLLState": pll}


def test_tiles_all_good():
    assert health.judge_tiles({"ADCTileStatus": [tile()] * 4, "DACTileStatus": [tile()] * 4}) == []


def test_tiles_name_the_bad_one():
    bad = health.judge_tiles({"ADCTileStatus": [tile(), tile(6, 0), tile(0, 0, 0), tile()],
                              "DACTileStatus": [tile(), tile(), tile(13), tile(15, 0)]})
    assert len(bad) == 3
    assert "ADC tile 225 stopped at state 6" in bad[0] and "no clock" in bad[0]
    assert "DAC tile 230 stopped at state 13" in bad[1] and "no clock" not in bad[1]
    assert "DAC tile 231 is running but its PLL is not locked" in bad[2]


def test_waiting_for_the_stream_reset_is_not_running():
    bad = health.judge_tiles({"ADCTileStatus": [tile(14)], "DACTileStatus": [tile()]})
    assert bad == ["ADC tile 224 stopped at state 14 of 15"]


def test_exit_code_follows_the_temperature(tmp_path):
    assert health.main([], root=sysfs(tmp_path, {"Temp_PL": 50})) == 0


def test_exit_code_when_too_hot(tmp_path):
    assert health.main([], root=sysfs(tmp_path, {"Temp_PL": 99})) == 1
