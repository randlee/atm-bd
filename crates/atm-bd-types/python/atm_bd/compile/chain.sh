#!/bin/sh
# Alignment compiler (scratch). Every path pour -> assign -> close -> hook -> reply, plus every diagram edge.
# Usage: PY=<python> PYTEST=<pytest cmd> PROFILE=<name> chain.sh <plugin root>. Exit 1 on any FAIL.
: ${PY:?} ${PYTEST:?}; R=$1; H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); trap 'rm -rf $T' EXIT
for tool in atm sc-compose jq uvx; do command -v "$tool" >/dev/null || { echo "FAIL tools: $tool not found"; exit 1; }; done
atm api spec > "$T/atm-openapi.yaml" || { echo "FAIL atm: cannot read API spec"; exit 1; }  # live contract
echo '{"$schema":"https://json-schema.org/draft/2020-12/schema","$ref":"atm-openapi.yaml#/components/schemas/WriteRequest"}' > $T/WriteRequest.json
C="sc-compose validate --root $R --check-render --strict"
{
for F in "$R"/formulas/*.formula.toml.j2; do
  [ -f "$F" ] || { echo "FAIL formulas: no formula templates in $R/formulas"; break; }
  f=$(basename "$F" .formula.toml.j2)
  if [ "$(head -n 1 "$F")" != "---" ]; then
    echo "FAIL $f: no examples frontmatter"
    printf 'WORKFLOW\t'; jq -nc --arg f "$f" '["FAIL","formula",$f,"—","—","—","—","no examples frontmatter","—"]'
    continue
  fi
  sed -n '2,/^---$/p' $F | sed '$d' | uvx -q yq '.examples' > $T/in.json
  sc-compose render --root $R --strict --file $F --var-file $T/in.json --output $T/f.toml >/dev/null || { echo "FAIL $f: formula"; continue; }
  uvx -q --from yq tomlq -c '.steps[] | {stage: (first(.labels[] | select(startswith("stage:")) | .[6:]) // "NONE"), vars: (.metadata + {task_id: .id})}' "$T/f.toml" > "$T/steps" || { echo "FAIL $f: cannot parse formula"; continue; }
  while read -r s; do
    st=$(echo "$s" | jq -r .stage); echo "$s" | jq .vars > $T/a.json; a=$(jq -r .template $T/a.json); id=$(jq -r .task_id $T/a.json)
    [ "$st" = NONE ] && { echo "FAIL $f/$id: no stage label"; continue; }
    $C --file $R/$a --var-file $T/a.json >/dev/null || { echo "FAIL $f/$id: $a"; continue; }
    sc-compose render --root "$R" --strict --file "$R/$a" --var-file "$T/a.json" > "$T/task" || { echo "FAIL $f/$id: render $a"; continue; }
    jq -Rsrc -f "$H/closes.jq" "$T/task" > "$T/closes" || { echo "FAIL $f/$id: parse $a"; continue; }
    [ -s $T/closes ] || echo "FAIL $f/$id: $a has no close command"
    while read -r c; do
      t=$(echo "$c" | jq -r '.[0]'); echo "$c" | jq '.[1]' > $T/c.json
      $C --file $R/$t --var-file $T/c.json >/dev/null || { echo "FAIL $f/$id: close $t"; continue; }
      r=$($H/close.sh $R $st "$(cat $T/c.json)")
      k=ok; echo "$r" | jq -e '.result == "handled" or .result == "not-applicable"' >/dev/null || k=FAIL
      for b in $(echo "$r" | jq -c '.["atm-action"][]? | select(.command == "send") | .request'); do
        echo "$b" > $T/b.json; uvx -q check-jsonschema --schemafile $T/WriteRequest.json $T/b.json >/dev/null || k=FAIL
      done
      hook_result=$(echo "$r" | jq -r '.result // "invalid hook response"')
      actions=$(echo "$r" | jq -r '((.["atm-action"] // []) | map(.command) | join(","))')
      echo "$k $f/$id [$st] $a -> $t -> $hook_result $actions"
      printf 'WORKFLOW\t'; jq -nc --arg k "$k" --arg f "$f" --arg id "$id" --arg st "$st" --arg a "$a" --arg t "$t" --arg res "$hook_result" --arg actions "$actions" '[$k,"formula",($f + "/" + $id + " [" + $st + "]"),$a,"not executed",$id,$t,$res,$actions]'
    done < $T/closes
  done < "$T/steps"
done
# Enumerate cron decision paths from the source diagram; these describe paths, not executed hooks.
if [ -f "$R/diagrams/cron.yaml" ]; then
  "$PY" - "$R/diagrams/cron.yaml" <<'PYCRON' || echo "FAIL cron: unable to read diagram"
import json, sys, yaml
with open(sys.argv[1]) as source:
    graph = yaml.safe_load(source)
decisions = {d["id"]: d for d in graph.get("decisions", [])}
def walk(node, path, seen):
    if node in seen:
        print("FAIL cron: cycle at " + node)
        return
    if node not in decisions:
        outcome = graph.get("outcomes", {}).get(node, {})
        row = ["described", "cron", " → ".join(path + [node]), "—", "—", "—", "—", outcome.get("result", "unknown"), ", ".join(outcome.get("actions", []))]
        print("CRON\t" + json.dumps(row))
        return
    for edge in decisions[node].get("edges", []):
        walk(edge["to"], path + [edge["id"]], seen | {node})
walk(graph["start"], [], set())
PYCRON
fi
# every diagram edge has a passing test in the test file that loads that diagram
(cd "$R" && $PYTEST -q -rA tests > "$T/tests" 2>&1) || echo "FAIL tests: pytest failed"
sed -n 's/^PASSED //p' "$T/tests" > "$T/passed"
for y in $R/diagrams/*.yaml; do
  [ -f "$y" ] || continue
  n=$(basename "$y" .yaml); files=$(grep -l "diagrams/$n.yaml" $R/tests/*.py | xargs -n1 basename)
  [ -n "$files" ] || { echo "FAIL diagram $n: no test file loads it"; continue; }
  uvx -q yq -r '.decisions[].edges[].id' "$y" > "$T/edges" || { echo "FAIL diagram $n: cannot parse edges"; continue; }
  for e in $(cat "$T/edges"); do
    for x in $files; do grep -qF "tests/$x::" $T/passed && grep "tests/$x::" $T/passed | grep -qF "[$e]" && break; x=; done
    [ -n "$x" ] && echo "ok edge $n/$e ($x)" || echo "FAIL edge $n/$e: no passing test"
  done
done
} | tee $T/out
! grep -q '^FAIL' $T/out
