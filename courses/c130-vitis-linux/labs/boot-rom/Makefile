# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 11: what the boot ROM does with your card, and an update that survives a power cut.
#   make demo                        six example cards, good and bad
#   make look CARD=/media/me/BOOT    your own card
#   make test                        your app/install.py, with the plug pulled at every step
#   make solution                    the same tests on the reference answer
#   make check                       CI: the solution passes and the starter fails
#   make clean

PYTHON ?= python3
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: demo look test solution check clean

demo:
	$(PYTHON) make_cards.py build/cards
	@for c in build/cards/*/; do echo; echo "$$ python3 bootsim.py $$c"; $(PYTHON) bootsim.py $$c; done; true

look:
	$(PYTHON) bootsim.py "$(CARD)"

test:
	SRC=app $(PYTEST) tests

solution:
	SRC=solution $(PYTEST) tests

check: solution
	@mkdir -p build
	@if SRC=app $(PYTEST) -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ app/__pycache__ solution/__pycache__ tests/__pycache__ .pytest_cache
