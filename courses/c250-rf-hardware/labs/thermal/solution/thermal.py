# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A junction temperature budget for a chip in a box.

    python3 solution/thermal.py                 one chip, estimated four ways
    python3 solution/thermal.py --altitude 3000
    python3 solution/thermal.py --flow          die temperature against airflow
"""
import math
import sys

# AMD UG1075, XCZU48DR in FFVG1517 (lid). JEDEC test values: for comparing parts and for a first guess
THETA_JC, THETA_JB = 0.16, 1.93
# This example's own assumptions. Yours come from the heatsink maker, the board and the power estimate
CHIP_DYNAMIC_W, CHIP_STATIC_25_W, BOARD_W = 38.0, 5.0, 40.0
THETA_TIM, THETA_BOARD_AIR = 0.05, 1.0
STATIC_DOUBLES_EVERY_C = 40.0
CFM = 4.719474e-4                       # cubic metres per second in one cubic foot per minute


def air_density(altitude_m=0.0):
    """kg per cubic metre at 25 C. The standard atmosphere's pressure, below 11 km."""
    return 1.184 * (1 - 2.25577e-5 * altitude_m) ** 5.25588


def air_rise_c(watts, cfm, altitude_m=0.0):
    """How much warmer the air leaves than it came in. 1007 J to warm 1 kg by 1 C."""
    return watts / (air_density(altitude_m) * 1007 * cfm * CFM)


def fan_point(pressure_max, cfm_max, k):
    """The flow where a fan meets a box, in CFM.

    fan: pressure falls in a straight line from pressure_max at no flow to 0 at cfm_max
    box: pressure = k * cfm^2
    """
    b = pressure_max / cfm_max
    return (-b + math.sqrt(b * b + 4 * k * pressure_max)) / (2 * k)


def two_paths(chip_w, board_w, air_c, theta_top, theta_jb=THETA_JB, theta_ba=THETA_BOARD_AIR):
    """(junction C, board C, watts that leave through the top).

    Two balances: chip_w  = (Tj - air)/theta_top + (Tj - Tb)/theta_jb
                  board_w = (Tb - air)/theta_ba  - (Tj - Tb)/theta_jb
    """
    a, b, c = 1 / theta_top, 1 / theta_jb, 1 / theta_ba
    det = (a + b) * (b + c) - b * b
    tj = (chip_w * (b + c) + board_w * b) / det
    tb = (board_w * (a + b) + chip_w * b) / det
    return air_c + tj, air_c + tb, tj * a


def settle(temperature_for, dynamic_w, static_25_w, doubles_every=STATIC_DOUBLES_EVERY_C, limit_c=150.0):
    """Leakage heats the die, and heat raises leakage. Go round until it stops moving.

    temperature_for(watts) gives the junction temperature. Returns (C, W), or None if it runs away.
    """
    t = 25.0
    for _ in range(500):
        w = dynamic_w + static_25_w * 2 ** ((t - 25) / doubles_every)
        new = temperature_for(w)
        if new > limit_c:
            return None
        if abs(new - t) < 1e-6:
            return new, w
        t = new
    return None


# ---- given
def heatsink(cfm):
    """An example fan-cooled heatsink, C/W: part is fixed conduction, the rest shrinks as flow^-0.8."""
    return 0.15 + 0.55 * (20 / cfm) ** 0.8


def estimates(room=25.0, cfm=14.0, altitude=0.0):
    density = air_density(altitude) / air_density()
    top = THETA_JC + THETA_TIM + heatsink(cfm * density)
    watts = CHIP_DYNAMIC_W + CHIP_STATIC_25_W
    warm = room + air_rise_c(BOARD_W, cfm, altitude)
    rows = [("top path only, room air", room + watts * top),
            ("+ air already warmed by the board", warm + watts * top),
            ("+ the board as a second path", two_paths(watts, BOARD_W, warm, top)[0])]
    end = settle(lambda w: two_paths(w, BOARD_W, warm, top)[0], CHIP_DYNAMIC_W, CHIP_STATIC_25_W)
    rows.append(("+ leakage at the real temperature", end and end[0]))
    return rows


def show(room, cfm, altitude):
    print(f"room {room:g} C, {cfm:g} CFM, {altitude:g} m: chip {CHIP_DYNAMIC_W + CHIP_STATIC_25_W:g} W at 25 C, rest of the board {BOARD_W:g} W")
    for name, t in estimates(room, cfm, altitude):
        print(f"  {name:36s}" + ("runs away" if t is None else f"{t:6.1f} C"))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["--flow"]:
        print("   CFM    die at 25 C room   die at 45 C room")
        for q in (6, 10, 14, 20, 30, 40):
            print(f"{q:6d}" + "".join(f"{'runs away':>19s}" if (t := estimates(r, q)[-1][1]) is None else f"{t:17.1f} C" for r in (25, 45)))
    else:
        show(25.0, 14.0, float(a[1]) if a[:1] == ["--altitude"] else 0.0)
