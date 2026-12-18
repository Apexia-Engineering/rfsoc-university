#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# Test the migrations on a scratch Postgres database: stub, every migration in order, then the checks.
# Usage: PGHOST=... PGPORT=... PGUSER=postgres supabase/tests/run.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
db="rfsocu_test_$$"
createdb "$db"
trap 'dropdb --if-exists "$db"' EXIT
psql -q -v ON_ERROR_STOP=1 -d "$db" -f "$here/00_supabase_stub.sql"
for m in "$here"/../migrations/*.sql; do psql -q -v ON_ERROR_STOP=1 -d "$db" -f "$m"; done
psql -q -v ON_ERROR_STOP=1 -d "$db" -f "$here/10_rls_test.sql"
