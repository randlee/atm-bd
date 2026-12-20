from importlib import import_module


def test_stable_modules_import():
    modules = (
        "atm_bd.atm",
        "atm_bd.bd",
        "atm_bd.cli",
        "atm_bd.cron_collect",
        "atm_bd.cron_errors",
        "atm_bd.hook_protocol",
        "atm_bd.models",
        "atm_bd.nag",
        "atm_bd.phase",
        "atm_bd.phase_report",
        "atm_bd.phase_report_layout",
        "atm_bd.plan_graph",
        "atm_bd.plugins",
        "atm_bd.profile",
        "atm_bd.relations",
        "atm_bd.route_hook",
        "atm_bd.routes",
        "atm_bd.site_build",
        "atm_bd.venvs",
        "atm_bd.qa",
        "atm_bd.orchestration",
        "atm_bd_types",
    )

    for module in modules:
        import_module(module)
