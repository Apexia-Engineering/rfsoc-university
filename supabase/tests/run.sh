#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# Test the migrations on a scratch Postgres database: stub, every migration in order, then the checks.
# Usage: PGHOST=... PGPORT=... PGUSER=postgres supabase/tests/run.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
# Run twice: as a new project (tables not granted to the API roles automatically)
# and as an older one (everything granted). The migration must be safe on both.
for mode in fresh auto_grant; do
  db="rfsocu_test_${mode}_$$"
  createdb "$db"
  trap "dropdb --if-exists $db 2>/dev/null" EXIT
  extra=()
  [ "$mode" = auto_grant ] && extra=(-v auto_grant=1)
  echo "== $mode"
  psql -q -v ON_ERROR_STOP=1 "${extra[@]}" -d "$db" -f "$here/00_supabase_stub.sql"
  for m in "$here"/../migrations/*.sql; do psql -q -v ON_ERROR_STOP=1 -d "$db" -f "$m"; done
  psql -q -v ON_ERROR_STOP=1 -d "$db" -f "$here/10_rls_test.sql"
  dropdb "$db"
done
