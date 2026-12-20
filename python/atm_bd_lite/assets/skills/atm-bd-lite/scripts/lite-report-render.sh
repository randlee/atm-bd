#!/bin/sh
set -eu
input=$1
out=$2
mkdir -p "$out"
"${PYTHON:-python3}" -m atm_bd.phase_report_layout "$input" "$out/index.html"
