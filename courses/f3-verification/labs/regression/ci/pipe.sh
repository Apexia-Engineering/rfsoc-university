#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# Three ways to log a failing test. Which of them does CI notice?
cd "$(dirname "$0")/.." || exit 1
mkdir -p build
failing_test() { echo "seed 7 fails"; return 1; }

bash -e -c "$(declare -f failing_test); failing_test > build/pipe.log"
echo "test > file                     exit code $?"
bash -e -c "$(declare -f failing_test); failing_test | tee build/pipe.log > /dev/null"
echo "test | tee file                 exit code $?"
bash -eo pipefail -c "$(declare -f failing_test); failing_test | tee build/pipe.log > /dev/null"
echo "test | tee file, with pipefail  exit code $?"
