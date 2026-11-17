#!/usr/bin/env bash
# usage: run-suite.sh <name> <host>  -> fresh results dir per run; per-file pass/fail
name=$1; host=$2; out=/home/user/run/results/$name-$(date +%H%M%S); mkdir -p $out
uid="$(printf %05d $((RANDOM%100000)))"; i=0; pass=0; fail=0
for f in /home/user/run/rw-spec/specs/api/hurl/*.hurl; do
  b=$(basename $f .hurl)
  if hurl --test --continue-on-error --jobs 1 ${HURL_EXTRA:-} --variable host=$host --variable uid=${uid}$(printf %02d $((i++))) --report-json $out/json-$b "$f" > $out/$b.log 2>&1; then pass=$((pass+1)); else fail=$((fail+1)); fi
done
echo "== $name ($out): files $pass passed, $fail failed"
python3 /home/user/run/summarize.py $out
