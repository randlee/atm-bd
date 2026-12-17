//! Assembles the `.pyi` surface in contract order from the stub text each binding generates or carries.
//!
//! This module owns the exact static signatures for the protocols and aliases. The Python package keeps
//! runtime protocol objects in `atm_bd_types/__init__.py` ; `test_stubs.py`
//! checks those runtime surfaces against the generated `.pyi` files.
use super::enums::*;
use super::hook::*;
use super::records::*;

const PLUGIN_HEADER: &str = r#"# atm-bd-types 0.4.0 plug-in surface: what a profile plug-in imports. The names the lite hooks use, read-only facts,
# Params, the Actions the cron decide returns (Cron), the PhaseProfile contract, and the Profile manifest.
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
    "# ---- Cron: PhaseFacts -> decide -> Action. Times: unix seconds.\n\n";

const RECORD_DECORATOR: &str = r#"_T = typing.TypeVar("_T")

@typing.dataclass_transform(frozen_default=True)
def _record(cls: type[_T]) -> type[_T]:
    r"""Stub-only: a frozen Rust record whose constructor takes every field in order."""
"#;

const ACTION: &str = "Action: typing.TypeAlias = Assign | Report | Notify\n";

const CRON: &str = r#"class Cron(typing.Protocol):
    r"""The profile's cron script (a module): pure, no I/O, imports only atm_bd_types. Called once per tick with every fact."""
    def decide(self, facts: PhaseFacts, params: Params) -> list[Action]: ...
"#;

const PHASE_PROFILE: &str = r#"AtmCommand: typing.TypeAlias = list[str]
r"""One atm command as its argument list, e.g. ["atm", "task", "assign", ...]. The core runs it."""

@_record
class Queues:
    r"""The phase's open beads, each in exactly one group, and the commands the next cron tick would send."""
    ready: list[str]
    assigned: list[str]
    in_flight: list[str]
    blocked: list[str]
    next_actions: list[AtmCommand]

@_record
class PhaseContext:
    r"""What the core hands every profile method."""
    profile: str
    config: PhaseConfig | None
    plugin: dict[str, object]
    team: str
    identity: str
    beads_repo: pathlib.Path
    main_repo: pathlib.Path
    argv: list[str]

class PhaseProfile(typing.Protocol):
    r"""The one contract a profile implements: one method per atm-bd command. Subclass
    atm_bd.profile.CoreProfile for the core default of each and override only what differs."""
    def hook_adapters(self) -> dict[str, typing.Callable[[dict[str, str]], dict]]:
        r"""Hook specification paths and their controlled adapters."""
    def install(self, ctx: PhaseContext) -> list[str]:
        r"""Install the profile and return agent instruction blocks."""
    def upgrade(self, ctx: PhaseContext, *, from_version: str, to_version: str) -> list[str]:
        r"""Upgrade between major profile versions and return agent instruction blocks."""
    def start(self, ctx: PhaseContext) -> list[AtmCommand]:
        r"""`atm-bd start --phase <x>`: register the profile's hook scripts and the cron with atm."""
    def stop(self, ctx: PhaseContext) -> list[AtmCommand]:
        r"""`atm-bd stop --phase <x>`: unregister them; the last step of the phase-ending process."""
    def cancel(self, ctx: PhaseContext, reason: str) -> None:
        r"""`atm-bd cancel --phase <x> --reason <reason>`: cancel the phase work."""
    def validate(self, ctx: PhaseContext) -> list[Finding]:
        r"""`atm-bd verify --phase <x>`: findings; a blocking one refuses `atm-bd start`."""
    def cron(self, ctx: PhaseContext) -> list[AtmCommand]:
        r"""`atm-bd cron --phase <x>`: one tick; the commands it sends."""
    def queues(self, ctx: PhaseContext) -> Queues:
        r"""`atm-bd queues --phase <x>`."""
    def console(self, ctx: PhaseContext) -> int:
        r"""`atm-bd console --phase <x>`: the exit status."""
    def session_context(self, ctx: PhaseContext, role: str) -> list[str]:
        r"""`atm-bd instructions`: the lines an agent with `role` gets for this phase; the core default reads the profile's installed roles.toml and returns `<profile> active on phase <phase>; read <path>`."""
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
        PyOutcome::stub(),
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
        PyPlugin::stub(),
        PyPhaseConfig::stub(),
        "def load_phase_config(path: str, *, allow_missing_phase_lead: bool = False) -> PhaseConfig | Refusal: ...\n".to_owned(),
        BEAD_PATCH_STUB.to_owned(),
        HOOK_REQUEST_STUB.to_owned(),
        HOOK_ACTION_STUB.to_owned(),
        HOOK_REPLY_STUB.to_owned(),
        BEAD_STORE.to_owned(),
        PHASE_FILES.to_owned(),
        format!("{PLUGIN_RECORD_HEADER}{RECORD_DECORATOR}\n"),
        PyHook::stub(),
        PyFactKind::stub(),
        PyTaskState::stub(),
        PyCheckState::stub(),
        PyTaskFact::stub(),
        PyTaskEvents::stub(),
        PyRemoteBranch::stub(),
        PyStackFact::stub(),
        PyPrBase::stub(),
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
        CRON.to_owned(),
        PHASE_PROFILE.to_owned(),
        PyRoute::stub(),
        PyProfile::stub(),
        "def same_agent(assignee: str | None, agent: str, agent_team: str, hook_team: str) -> bool: ...\n".to_owned(),
    ]
    .join("\n")
}
