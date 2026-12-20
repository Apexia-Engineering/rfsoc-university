# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S4 backup drill (module 7). Runs on Linux and macOS with no board and no root.
#   make test     the drill must pass, and a damaged backup must be refused (CI runs it)
#   make drill    the drill once, with its output
#   make clean

.PHONY: test drill clean

test:
	bash drill.sh | tee build-drill.txt
	@# Module 7 quotes this line. If it changes, update the lesson.
	grep -q "^drill PASS$$" build-drill.txt
	@if bash drill.sh --damaged-backup; then echo "a damaged backup was restored"; exit 1; fi
	@echo "damaged backup refused, as it should be"
	@rm -f build-drill.txt

drill:
	bash drill.sh

clean:
	rm -rf build build-drill.txt
