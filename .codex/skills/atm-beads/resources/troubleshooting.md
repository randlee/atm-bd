# Troubleshooting

## Identity

`ATM_IDENTITY` and `BEADS_ACTOR` are set by the session launcher. Check them
when a bead is claimed or closed by the wrong actor, or `bd ready -a <agent>`
misses work that is assigned to that agent:

```bash
echo "ATM_IDENTITY=[$ATM_IDENTITY] BEADS_ACTOR=[$BEADS_ACTOR] ATM_TEAM=[$ATM_TEAM]"
```

| Symptom | Cause | Fix |
| --- | --- | --- |
| `BEADS_ACTOR=[]` | the pane was started without it | restart the pane from the launcher. Until then, pass `--actor "$ATM_IDENTITY"` to every `bd` write; bd would otherwise record the git `user.name` |
| `BEADS_ACTOR` differs from `ATM_IDENTITY` | stale or hand-set value | restart the pane; stop `bd` writes until they match |
| value is an alias (`{{ bead_prefix }}-lead`) or model class (`terra`) | wrong launcher entry | fix the pane entry to the bare identity, then restart |
| `bd ready -a <agent>` is empty but work is assigned | bead assignee differs from the identity | `bd update <bead> -a <identity>` |

When `BEADS_ACTOR` holds a wrong value, do not claim, close or create beads
until it is fixed: the actor recorded on the bead would be wrong.

## Stale phase hooks

For every phase that is not running, run `atm-bd stop --phase <phase>` to deactivate its hooks.
Check `atm doctor` under Hooks and `atm hook list` for inactive rows.

Stopped or finished phase hooks are stale and must be removed. Today, `atm-bd stop` only disables
them, leaving inactive rows, because ATM has no remove command. See
[atm-core#2720](https://github.com/randlee/atm-core/issues/2720).
