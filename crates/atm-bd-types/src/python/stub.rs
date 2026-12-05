//! Assembles the two `.pyi` surfaces in contract order from the stub text each binding generates or carries.
//!
//! This module owns the exact static signatures for the protocols and aliases. The Python package keeps
//! runtime protocol objects in `atm_bd_types/__init__.py` and `atm_bd_types/_core.py`; `test_stubs.py`
//! checks those runtime surfaces against the generated `.pyi` files.
use super::enums::*;
use super::hook::*;
use super::records::*;

const PLUGIN_HEADER: &str = r#"# atm-bd-types 0.4.0 plug-in surface: what a profile plug-in imports. The names the lite hooks use, read-only facts,
# Params, the Actions the cron decide returns, the PhaseProfile contract, and the Profile manifest. Framework names: atm_bd_core.pyi.
import builtins
import enum
import pathlib
import typing

Sha: typing.TypeAlias = str
r"""40-hex commit id (Rust `Sha`)."""
"#;

const BEAD_STORE: &str = r#"class BeadStore(typing.Protocol):
    def refresh(self, bead_ids: list[str | None]) -> Refusal | None: ...
    def show(self, bead_id: str | None) -> Bead | Refusal: ...
    def target_layer(self, checked_bead: Bead) -> Layer | Refusal:
        r"""The ledger layer for the supplied checked bead's branch."""
    def update(self, patch: BeadPatch, actor: str) -> Refusal | None: ...
"#;

const PHASE_FILES: &str = "class PhaseFiles(typing.Protocol):
    def load(self, path: str, profile: str) -> PhaseFile | Refusal: ...
";

const PLUGIN_RECORD_HEADER: &str =
    "# ---- Decide: PhaseFacts -> decide -> Action. Times: unix seconds.\n\n";

const RECORD_DECORATOR: &str = r#"_T = typing.TypeVar("_T")

@typing.dataclass_transform(frozen_default=True)
def _record(cls: type[_T]) -> type[_T]:
    r"""Stub-only: a frozen Rust record whose constructor takes every field in order."""
"#;

const ACTION: &str = "Action: typing.TypeAlias = Assign | Report | Notify\n";

const PHASE_PROFILE: &str = r#"@_record
class PhaseContext:
    r"""Resolved shared inputs passed to the profile's phase methods."""
    config: PhaseConfig
    plugin: dict[str, object]
    team: str
    beads_repo: pathlib.Path
    main_repo: pathlib.Path

class PhaseProfile(typing.Protocol):
    r"""The one contract a profile plug-in implements: every extension point the shared core calls."""
    def name(self) -> str:
        r"""The profile name its profile.toml and phase files carry, e.g. `lite`."""
    def skill(self) -> str:
        r"""The installed skill directory under .claude/skills, e.g. `atm-bd-lite`."""
    def assets(self) -> pathlib.Path:
        r"""The directory holding the optional skills, agents, references and formulas to install."""
    def roles(self) -> dict[str, str]:
        r"""Role -> its instruction file, relative to assets(): the startup context each roster role gets."""
    def languages(self) -> list[str]:
        r"""Marketplace language packages installed with the profile, e.g. `rust`."""
    def hooks(self) -> list[PhaseHook]:
        r"""The ATM task hooks `atm-bd start` registers when the phase file declares none."""
    def crons(self) -> list[PhaseCron]:
        r"""The cron schedules `atm-bd start` registers when the phase file declares none."""
    def validate(self, ctx: PhaseContext) -> list[Finding]:
        r"""Findings shown by `atm-bd validate` and `atm-bd start`; a blocking one refuses the start."""
    def start(self, ctx: PhaseContext) -> None: ...
    def stop(self, ctx: PhaseContext) -> None: ...
    def install(self, repo: pathlib.Path) -> Refusal | None:
        r"""Runs in `atm-bd install` after the asset copy."""
    def verify_dev_evidence(self, ctx: PhaseContext, req: HookRequest, bead: Bead) -> Refusal | None:
        r"""The profile's check of a dev or fix close's evidence in the shared task.close flow."""
    def decide(self, facts: PhaseFacts, params: Params) -> list[Action]:
        r"""The cron decision. Called once per tick with every fact."""
    def commands(self) -> list[tuple[str, str]]:
        r"""(name, one-line summary) of each subcommand the profile mounts under `atm-bd`."""
    def run_command(self, name: str, argv: list[str]) -> int:
        r"""Runs one of commands() and returns its exit status."""
"#;

const FRAMEWORK_HEADER: &str = r#"# atm-bd-types 0.4.0 framework surface: the same for every profile. Policy loading, decision record, view,
# executor outcomes, ports. The framework executes the Actions a plug-in decides; plug-ins never import this.
import builtins
import enum
import typing

from atm_bd_types import (Action, Bead, BeadStore, CheckState, CollectError, Layer, Merged, Params, PhaseFacts, QaFail, QaPass, Refusal, Stack, Stage, Status,
                          TaskState)
"#;

const COMMAND_RUNNER: &str = r#"class CommandRunner(typing.Protocol):
    r"""The only process port: collectors read through it, the executor writes through it."""
    def run(self, argv: list[str], stdin: str | None) -> CommandResult: ...
"#;

const BEADS_CACHE: &str = r#"class BeadsCache(BeadStore, typing.Protocol):
    r"""show() from BeadStore plus the phase's listed and ready beads."""
    def list(self, phase: str) -> builtins.list[Bead] | Refusal: ...
    def ready(self, phase: str) -> builtins.list[Bead] | Refusal: ...
"#;

/// `atm_bd_types.pyi`, the plug-in surface.
pub(crate) fn plugin() -> String {
    [
        PLUGIN_HEADER.to_owned(),
        PyStatus::stub(),
        PyStage::stub(),
        PyPatchKind::stub(),
        PyAssignTransition::stub(),
        PyStartTransition::stub(),
        format!("{}\n", PyCloseTransition::stub()),
        PyTemplate::stub(),
        PyErrorId::stub(),
        REFUSAL_STUB.to_owned(),
        format!("{}\n", PyLayer::stub()),
        format!("{}\n", PyStack::stub()),
        format!("{}\n", PyFinding::stub()),
        format!("{}\n", PyQaPass::stub()),
        FIX_EVIDENCE_STUB.to_owned(),
        format!("{}\n", PyQaFail::stub()),
        format!("{}\n", PyBead::stub()),
        PHASE_FILE_STUB.to_owned(),
        PyPhaseHook::stub(),
        PyPhaseCron::stub(),
        PyPluginEntryPoint::stub(),
        PyPlugin::stub(),
        PyPhaseConfig::stub(),
        "def load_phase_config(path: str, *, allow_missing_phase_lead: bool = False) -> PhaseConfig | Refusal: ...\n".to_owned(),
        BEAD_PATCH_STUB.to_owned(),
        HOOK_REQUEST_STUB.to_owned(),
        HOOK_ACTION_STUB.to_owned(),
        HOOK_REPLY_STUB.to_owned(),
        BEAD_STORE.to_owned(),
        PHASE_FILES.to_owned(),
        PHASE_FILES_CLI_STUB.to_owned(),
        CACHE_STORE_STUB.to_owned(),
        format!("{PLUGIN_RECORD_HEADER}{RECORD_DECORATOR}\n"),
        PyHook::stub(),
        PyFactKind::stub(),
        PyTaskState::stub(),
        PyCheckState::stub(),
        PyTaskFact::stub(),
        PyTaskEvents::stub(),
        PyRemoteBranch::stub(),
        PyStackFact::stub(),
        PyTopChecks::stub(),
        PyPrBase::stub(),
        PyDispatchGate::stub(),
        PyCollectError::stub(),
        PyPhaseFacts::stub(),
        PyReviewTarget::stub(),
        PyMerged::stub(),
        PyAssignVars::stub(),
        PyAssign::stub(),
        PyReport::stub(),
        PyNotify::stub(),
        ACTION.to_owned(),
        PARAMS_STUB.to_owned(),
        PHASE_PROFILE.to_owned(),
        PyProfile::stub(),
    ]
    .join("\n")
}

/// `atm_bd_core.pyi`, the framework surface.
pub(crate) fn framework() -> String {
    [
        FRAMEWORK_HEADER.to_owned(),
        RECORD_DECORATOR.to_owned(),
        PyActionKind::stub(),
        PyOutcomeKind::stub(),
        PyPolicy::stub(),
        PyViewRow::stub(),
        PyDecision::stub(),
        PyViewStep::stub(),
        PyViewSprint::stub(),
        PyViewTask::stub(),
        PyViewAction::stub(),
        PyPhaseView::stub(),
        PyActionOutcome::stub(),
        PyTickResult::stub(),
        PyCommandResult::stub(),
        COMMAND_RUNNER.to_owned(),
        BEADS_CACHE.to_owned(),
        PyPorts::stub(),
        "def stack_of(bead: Bead) -> Stack | None: ...\n".to_owned(),
        "def encode_evidence(evidence: Layer | QaPass | QaFail | Merged) -> str: ...\n".to_owned(),
    ]
    .join("\n")
}
