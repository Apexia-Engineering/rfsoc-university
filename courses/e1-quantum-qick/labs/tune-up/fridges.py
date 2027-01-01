# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The simulated devices of module 5. To keep the exercise fair, measure fridge B before you read its line here."""
from simboard.chip import Qubit

FRIDGES = {
    "A": Qubit(),
    "B": Qubit(f_q=4388.6, f_r=5931.2, chi2=-1.4, kappa=1.8, t1=23.0, t2=19.0, p_th=0.07, rabi=31.0),
}
