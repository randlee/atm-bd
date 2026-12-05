//! The plug-in surface: task-hook types, read-only facts, `Params`, `Action`, `PhaseProfile`, `Profile`.
//! A plug-in decides; it does no I/O. Times are unix seconds.
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

use serde::Deserialize;

pub use crate::hook::{
    AssignTransition, Bead, BeadId, BeadPatch, BeadStore, BranchName, CloseTransition, Ctx,
    ErrorId, Evidence, Finding, FixEvidence, Guard, Hook, Layer, Merged, PatchKind, PhaseFile,
    PhaseFiles, QaFail, QaPass, Refusal, Sha, Stack, Stage, StartTransition, Status, Template,
    TemplateFile,
};
pub use crate::phase_config::{
    load_phase_config, PhaseConfig, PhaseCron, PhaseHook, Plugin, PluginEntryPoint, PluginSettings,
};
pub use crate::wire::{CloseVars, HookAction, HookReply, HookRequest, Outcome};

/// A profile plug-in's manifest (`profile.toml`). Paths are relative to the manifest's directory.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Profile {
    pub name: String,
    /// The team pipeline in order: which stage follows which.
    pub stages: Vec<String>,
    /// ATM hook -> the script ATM runs for it.
    pub hooks: BTreeMap<Hook, String>,
    pub templates: BTreeMap<Template, String>,
    /// Holds the cron's `params` table.
    pub policy: String,
    /// The script whose `decide` the framework calls each tick (`Cron`); none: the cron decides nothing.
    #[serde(default)]
    pub cron: Option<String>,
    /// Policy agent parameter -> startup-message parameter.
    #[serde(default)]
    pub startup: BTreeMap<String, String>,
}

/// One member per collector.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum FactKind {
    Tasks,
    TaskEvents,
    ReportedKeys,
    RemoteBranches,
    Beads,
    Ready,
    Stack,
    TopChecks,
    PrBases,
}

/// ATM task state.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TaskState {
    Assigned,
    Active,
    Complete,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TaskFact {
    pub task_id: String,
    pub assignee: String,
    pub state: TaskState,
    pub bead_id: Option<String>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TaskEvents {
    pub task_id: String,
    pub reminders_since_start: u32,
    pub last_start: Option<i64>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RemoteBranch {
    pub name: String,
    pub head: Sha,
}
/// The stage:stack bead, its ledger, trunk, and since when its assignee holds it.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct StackFact {
    pub bead: Bead,
    pub stack: Stack,
    pub trunk: String,
    pub since: Option<i64>,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CheckState {
    Passing,
    Failing,
    Pending,
    None,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TopChecks {
    pub head: Sha,
    pub state: CheckState,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PrBase {
    pub pr: u64,
    pub base: String,
}

/// A read that failed: its fact is `None` this tick.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct CollectError {
    pub kind: FactKind,
    pub argv: Vec<String>,
    pub message: String,
    pub fix: String,
}

/// Git observations for one bead; `error` preserves a failed collection as a refusal.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct DispatchGate {
    pub branch_on_origin: bool,
    pub worktree_exists: bool,
    pub base_branch_exists: bool,
    pub conflicting_files: Vec<String>,
    pub error: Option<Refusal>,
}

/// One optional field per kind; `None` when its read failed this tick (see `errors`).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PhaseFacts {
    pub phase: String,
    pub now: i64,
    pub phase_file: PhaseFile,
    pub tasks: Option<Vec<TaskFact>>,
    pub task_events: Option<Vec<TaskEvents>>,
    pub reported_keys: Option<Vec<String>>,
    pub remote_branches: Option<Vec<RemoteBranch>>,
    pub beads: Option<Vec<Bead>>,
    pub ready: Option<Vec<Bead>>,
    pub stack: Option<StackFact>,
    pub top_checks: Option<TopChecks>,
    pub pr_bases: Option<Vec<PrBase>>,
    pub errors: Vec<CollectError>,
    pub closed_ids: Vec<String>,
    pub agent_roles: BTreeMap<String, String>,
    pub dispatch_gates: BTreeMap<String, DispatchGate>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ReviewTarget {
    pub repo: String,
    pub pr_number: u64,
    pub branch: String,
    pub commit: String,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AssignVars {
    pub task_id: String,
    pub phase: String,
    pub profile: String,
    pub review: Option<ReviewTarget>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Assign {
    pub key: String,
    pub to: String,
    pub bead_id: String,
    pub template: String,
    pub vars: AssignVars,
}

/// `key` dedupes: a Report whose key is in REPORTED_KEYS stays a view row only.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Report {
    pub key: String,
    pub queue: String,
    pub bead_id: Option<String>,
    pub text: String,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Notify {
    pub to: String,
    pub keys: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Action {
    Assign(Assign),
    Report(Report),
    Notify(Notify),
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ParamValue {
    Int(i64),
    Text(String),
}

/// The `params` table of the profile's policy.toml.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Params {
    pub values: Vec<(String, ParamValue)>,
}

impl Params {
    pub fn int(&self, name: &str) -> Option<i64> {
        self.values.iter().find_map(|(k, v)| match v {
            ParamValue::Int(i) if k == name => Some(*i),
            _ => None,
        })
    }
    pub fn text(&self, name: &str) -> Option<&str> {
        self.values.iter().find_map(|(k, v)| match v {
            ParamValue::Text(t) if k == name => Some(t.as_str()),
            _ => None,
        })
    }
}

/// Resolved shared inputs passed to the profile's phase methods.
#[derive(Clone, Debug, PartialEq)]
pub struct PhaseContext {
    pub config: PhaseConfig,
    pub plugin: PluginSettings,
    pub team: String,
    pub beads_repo: PathBuf,
    pub main_repo: PathBuf,
}

/// The one contract a profile plug-in implements: every extension point the shared core calls.
/// The `atm_bd.plugins` entry point names the implementing class; the shared core calls nothing else
/// on a profile. Intentionally open: each plug-in supplies its own implementation.
pub trait PhaseProfile {
    /// The profile name its `profile.toml` and phase files carry, e.g. `lite`.
    fn name(&self) -> String;
    /// The installed skill directory under `.claude/skills`, e.g. `atm-bd-lite`.
    fn skill(&self) -> String;
    /// The directory holding the optional `skills`, `agents`, `references` and `formulas` to install.
    fn assets(&self) -> PathBuf;
    /// Role -> its instruction file, relative to `assets()`: the startup context each roster role gets.
    fn roles(&self) -> BTreeMap<String, String>;
    /// Marketplace language packages installed with the profile, e.g. `rust`.
    fn languages(&self) -> Vec<String>;
    /// The ATM task hooks `atm-bd start` registers when the phase file declares none.
    fn hooks(&self) -> Vec<PhaseHook>;
    /// The cron schedules `atm-bd start` registers when the phase file declares none.
    fn crons(&self) -> Vec<PhaseCron>;

    /// Findings shown by `atm-bd validate` and `atm-bd start`; a blocking one refuses the start.
    fn validate(&self, ctx: &PhaseContext) -> Vec<Finding>;
    fn start(&self, ctx: &PhaseContext);
    fn stop(&self, ctx: &PhaseContext);

    /// Runs in `atm-bd install` after the asset copy.
    fn install(&self, repo: &Path) -> Result<(), Refusal>;

    /// The profile's check of a dev or fix close's evidence in the shared `task.close` flow.
    fn verify_dev_evidence(
        &self,
        ctx: &PhaseContext,
        req: &HookRequest,
        bead: &Bead,
    ) -> Result<(), Refusal>;

    /// The cron decision: pure, no I/O. The framework collects every fact, calls `decide` once per
    /// tick, then dedupes and executes the returned actions.
    fn decide(&self, facts: &PhaseFacts, params: &Params) -> Vec<Action>;

    /// `(name, one-line summary)` of each subcommand the profile mounts under `atm-bd`.
    fn commands(&self) -> Vec<(String, String)>;
    /// Runs one of `commands()` and returns its exit status.
    fn run_command(&self, name: &str, argv: &[String]) -> i32;
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;

    #[test]
    fn lite_profile_parses_and_its_scripts_exist() {
        let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/profile.toml");
        let profile: Profile = sc_config::Layers::new()
            .push(sc_config::FileSource::new(&path))
            .load()
            .expect("profile.toml parses");
        let dir = path.parent().expect("profile dir");
        assert_eq!(profile.hooks.len(), 3, "one script per ATM task hook");
        let cron = profile.cron.as_ref().expect("profile names a cron script");
        for script in profile.hooks.values().chain([cron]) {
            assert!(
                dir.join(script).is_file(),
                "{script} named by profile.toml does not exist"
            );
        }
    }
}
