#!/bin/sh
# step 3: hook accepts (stage, close template, vars). Usage: close.sh <root> <stage> <vars-json>
: ${PY:?} ${PROFILE:?}; R=$1; W=$(mktemp -d); trap "rm -rf $W" EXIT; mkdir $W/.atm-bd
cat > $W/.atm-bd/phase-p.toml <<'EOF'
phase = "p"
team = "t"
phase-lead = "dev"
[plugin]
profile = "atm-bd-lite"
root = "phase-root"
repo = "owner/repo"
EOF
echo "$PY" > $W/.atm-bd/python  # the profile's registered task.close launcher reads it
jq -n --argjson v "$3" '{schema_version:"1.0.0",hook:"task.close",team:"t",phase:"p",caller:{identity:"dev",team:"t",host:null},custom:{},
 request:{home_dir:"/h",current_dir:"/r",caller_identity:"dev",caller_team:"t",to:null,
 message_source:{Template:{canonical_template_path:"c.j2",canonical_template_root:".",raw_file_bytes:[],var_file_values:{},explicit_values:$v,environment_values:{}}},
 requires_ack:false,task_id:"t-1",task_op:{op:"close",outcome:"completed"},dry_run:false}}' |
 (cd $W && PATH=$R/bin:$PATH STAGE=$2 ATM_IDENTITY=dev $PY $R/skills/$PROFILE/scripts/task.close.py)
