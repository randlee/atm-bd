#!/bin/sh
# Alignment compiler (scratch). Every path pour -> assign -> close -> hook -> reply, plus every diagram edge.
# Usage: PY=<python> PYTEST=<pytest cmd> PROFILE=<name> chain.sh <plugin root>. Exit 1 on any FAIL.
: ${PY:?} ${PYTEST:?}; R=$1; H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); trap 'rm -rf $T' EXIT
atm api spec > $T/atm-openapi.yaml || exit 1  # the installed atm's live contract, never stored
echo '{"$schema":"https://json-schema.org/draft/2020-12/schema","$ref":"atm-openapi.yaml#/components/schemas/WriteRequest"}' > $T/WriteRequest.json
C="sc-compose validate --root $R --check-render --strict"
{
for F in $R/formulas/*.formula.toml.j2; do
  f=$(basename $F .formula.toml.j2)
  sed -n '2,/^---$/p' $F | sed '$d' | uvx -q yq '.examples' > $T/in.json
  sc-compose render --root $R --strict --file $F --var-file $T/in.json --output $T/f.toml >/dev/null || { echo "FAIL $f: formula"; continue; }
  uvx -q --from yq tomlq -c '.steps[] | {stage: (first(.labels[] | select(startswith("stage:")) | .[6:]) // "NONE"), vars: (.metadata + {task_id: .id})}' $T/f.toml |
  while read -r s; do
    st=$(echo "$s" | jq -r .stage); echo "$s" | jq .vars > $T/a.json; a=$(jq -r .template $T/a.json); id=$(jq -r .task_id $T/a.json)
    [ "$st" = NONE ] && { echo "FAIL $f/$id: no stage label"; continue; }
    $C --file $R/$a --var-file $T/a.json >/dev/null || { echo "FAIL $f/$id: $a"; continue; }
    sc-compose render --root $R --strict --file $R/$a --var-file $T/a.json |
      jq -Rsrc -f $H/closes.jq > $T/closes
    [ -s $T/closes ] || echo "FAIL $f/$id: $a has no close command"
    while read -r c; do
      t=$(echo "$c" | jq -r '.[0]'); echo "$c" | jq '.[1]' > $T/c.json
      $C --file $R/$t --var-file $T/c.json >/dev/null || { echo "FAIL $f/$id: close $t"; continue; }
      PATH=$R/bin:$PATH PY=$PY PROFILE=$PROFILE sh $H/close.sh $R $st "$(cat $T/c.json)" > $T/reply.json
      k=ok; jq -e '.result == "handled" or .result == "not-applicable" or (.result == "pass-through" and (."atm-action" | length) > 0)' $T/reply.json >/dev/null || k=FAIL
      jq -c '.["atm-action"][]? | select(.command == "send") | .request' $T/reply.json > $T/send-requests
      while IFS= read -r b; do
        echo "$b" > $T/b.json; uvx -q check-jsonschema --schemafile $T/WriteRequest.json $T/b.json >/dev/null || k=FAIL
      done < $T/send-requests
      jq -c '.["atm-action"][]? | select(.command == "task.assign")' $T/reply.json > $T/assign-actions
      while IFS= read -r b; do
        echo "$b" | jq -e '(.as | type == "string" and length > 0) and (.request.to.agent | type == "string" and length > 0) and (.request.message_source.Template | type == "object")' >/dev/null || k=FAIL
      done < $T/assign-actions
      echo "$k $f/$id [$st] $a -> $t -> $(jq -rc '.result + " " + ((.["atm-action"] // []) | map(.command) | join(",")) + (.message // "" | .[0:60])' $T/reply.json)"
    done < $T/closes
  done
done
# every diagram edge has a passing test in the test file that loads that diagram
(cd $R && $PYTEST -q -rA tests 2>/dev/null) | sed -n 's/^PASSED //p' > $T/passed
for y in $R/diagrams/*.yaml; do
  n=$(basename $y .yaml); files=$(grep -l "diagrams/$n.yaml" $R/tests/*.py | xargs -n1 basename)
  [ -n "$files" ] || { echo "FAIL diagram $n: no test file loads it"; continue; }
  for e in $(uvx -q yq -r '.decisions[].edges[].id' $y); do
    for x in $files; do grep -qF "tests/$x::" $T/passed && grep "tests/$x::" $T/passed | grep -qF "[$e]" && break; x=; done
    [ -n "$x" ] && echo "ok edge $n/$e ($x)" || echo "FAIL edge $n/$e: no passing test"
  done
done
} | tee $T/out
! grep -q '^FAIL' $T/out
