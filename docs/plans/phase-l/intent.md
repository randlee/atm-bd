# Phase l (hotfix): queues reminder storm (#602)

Request (issue #602, arch-hex; ab-lead 01MA9MZ1B4Y44MJKNT1Z1P18CX, Rand's hotfix approval): the phase lead got 10 queues reminders in 39 s; the schedule is every 15 minutes. It blocks 0.26.2.

Cause (atm 1.7.2 cron.md:231-243): `atm cron trigger --phase <x>` and the `cron.trigger` action that lite close hooks return (close_common.py:12) tick every active schedule in phase x. The reminder is registered under phase x (profile.py:119), so it runs on every task close. The module is fine; the registration is wrong. Upstream context: randlee/atm-core#2726 (the tick envelope does not give its cause).

Base: integrate/phase-k be63ea5f. It carries phase k's queues_reminder.py and has not landed on develop yet.
