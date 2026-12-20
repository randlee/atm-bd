# Phase m (hotfix): queues on a closed phase

Request (Rand 12-20, relayed by ab-lead 01MAA7KQ1VA99G5CPH6H92WR9P and 01MAA7M4T7T9ZV3PDP3T823T39): `atm-bd queues --phase e` on a closed phase prints "bd list: root bead abd-phase-e is closed, missing, or lacks phase-e: restore the open phase root" and exits non-zero. Rand: "that is not what should be shown if the phase is closed", and "if the phase is closed, it should display 'phase <x> is closed', it should also display useful info from the phase".

Not in scope: #609 (partial results when bd fails), which Rand has sc-compose root-causing first.

Base: develop 145cfd6d.
