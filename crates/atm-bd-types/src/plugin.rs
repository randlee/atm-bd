//! The plug-in surface: task-hook types, read-only facts, `Params`, `Action`, `PhaseProfile`, `Profile`.
//! A plug-in decides; it does no I/O. Times are unix seconds.
use std::collections::BTreeMap;
use std::path::PathBuf;

use serde::{Deserialize, Serialize};

pub use crate::hook::{
    AssignTransition, Bead, BeadId, BeadPatch, BeadStore, BranchName, CloseTransition, Ctx,
    ErrorId, Evidence, Finding, FixEvidence, Guard, Hook, Layer, Merged, PatchKind, PhaseFile,
    PhaseFiles, QaFail, QaPass, Refusal, Sha, Stack, Stage, StartTransition, Status, Template,
    TemplateFile,
};
pub use crate::phase_config::{load_phase_config, PhaseConfig, Plugin, PluginSettings};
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
    #[serde(default)]
    pub close_types: Vec<String>,
}

/// Optional per-skill requirements, read from the adjacent `requires.toml`.
#[derive(Clone, Debug, Default, Deserialize, Serialize)]
#[serde(default)]
pub struct SkillRequirements {
    pub file: Vec<RequiredFile>,
    pub skill: Vec<RequiredSkill>,
    pub runtime: Vec<RuntimePath>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct RequiredFile {
    pub path: String,
    pub why: String,
    pub reference: Option<String>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct RequiredSkill {
    pub name: String,
    pub install: String,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct RuntimePath {
    pub path: String,
}

/// Load and validate a skill's optional requirements table.
pub fn load_skill_requirements(path: &std::path::Path) -> Result<SkillRequirements, String> {
    let invalid = |detail: &str| {
        format!(
            "REQUIREMENTS_INVALID: {}: {detail}; fix the skill's requires.toml",
            path.display()
        )
    };
    if !path.exists() {
        return Ok(SkillRequirements::default());
    }
    let requirements: SkillRequirements = sc_config::Layers::new()
        .push(sc_config::FileSource::new(path))
        .load()
        .map_err(|error| invalid(&error.to_string()))?;
    for file in &requirements.file {
        if file.path.is_empty() || file.why.is_empty() {
            return Err(invalid("invalid [[file]]"));
        }
        if let Some(reference) = &file.reference {
            if reference.starts_with('/') || reference.split('/').any(|part| part == "..") {
                return Err(invalid("invalid reference; use a skill-relative path"));
            }
        }
    }
    for skill in &requirements.skill {
        if skill.name.is_empty()
            || skill.name == "."
            || skill.name == ".."
            || skill.name.contains('/')
            || skill.install.is_empty()
        {
            return Err(invalid(
                "invalid [[skill]]; use a skill directory name and install command",
            ));
        }
    }
    if requirements.runtime.iter().any(|item| item.path.is_empty()) {
        return Err(invalid("invalid [[runtime]]"));
    }
    Ok(requirements)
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
    pub pr_bases: Option<Vec<PrBase>>,
    pub errors: Vec<CollectError>,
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
    pub worktree_path: String,
    pub base_commit: String,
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

/// One `atm` command as its argument list, e.g. `["atm", "task", "assign", ...]`. The core runs it.
pub type AtmCommand = Vec<String>;

/// The phase's open beads, each in exactly one group, and the commands the next cron tick would send.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Queues {
    pub ready: Vec<String>,
    pub assigned: Vec<String>,
    pub in_flight: Vec<String>,
    pub blocked: Vec<String>,
    pub next_actions: Vec<AtmCommand>,
}

/// What the core hands every profile method.
#[derive(Clone, Debug, PartialEq)]
pub struct PhaseContext {
    /// The installed profile's name, as the phase file's `profile = "<name>"` carries it.
    pub profile: String,
    /// The phase file; `None` only in `install`, which runs before any phase exists.
    pub config: Option<PhaseConfig>,
    pub plugin: PluginSettings,
    pub team: String,
    /// The ATM identity of the agent the command runs for.
    pub identity: String,
    pub beads_repo: PathBuf,
    pub main_repo: PathBuf,
    /// The command-line words the core did not parse.
    pub argv: Vec<String>,
}

/// The one contract a profile implements: one method per `atm-bd` command. Every method has a
/// default, so a profile overrides only what differs; the working defaults are the core's
/// (`atm_bd.profile.CoreProfile` in the wheel). Hooks are not methods: a profile ships them as files.
pub trait PhaseProfile {
    /// `atm-bd install <profile>`: copy the profile's skill and templates into the repo; its role files stay in the installed package.
    fn install(&self, _ctx: &PhaseContext) -> Vec<AtmCommand> {
        Vec::new()
    }
    /// `atm-bd start --phase <x>`: register the profile's hook scripts and the cron with atm.
    fn start(&self, _ctx: &PhaseContext) -> Vec<AtmCommand> {
        Vec::new()
    }
    /// `atm-bd stop --phase <x>`: unregister them; the last step of the phase-ending process.
    fn stop(&self, _ctx: &PhaseContext) -> Vec<AtmCommand> {
        Vec::new()
    }
    /// `atm-bd verify --phase <x>`: findings on the phase file and bead graph; a blocking one refuses `start`.
    fn validate(&self, _ctx: &PhaseContext) -> Vec<Finding> {
        Vec::new()
    }
    /// `atm-bd cron --phase <x>`: one tick; the commands it sends.
    fn cron(&self, _ctx: &PhaseContext) -> Vec<AtmCommand> {
        Vec::new()
    }
    /// `atm-bd queues --phase <x>`.
    fn queues(&self, _ctx: &PhaseContext) -> Queues {
        Queues::default()
    }
    /// `atm-bd console --phase <x>`: the exit status. The default is "not implemented".
    fn console(&self, _ctx: &PhaseContext) -> i32 {
        1
    }
    /// `atm-bd instructions`: the lines one agent with `role` gets for this phase. The Python core default
    /// reads the profile's installed `roles.toml` and returns `<profile> active on phase <phase>; read <path>`.
    fn session_context(&self, _ctx: &PhaseContext, _role: &str) -> Vec<String> {
        Vec::new()
    }
}

#[cfg(test)]
mod tests {
    use std::path::Path;

    use super::*;

    #[test]
    fn skill_requirements_are_optional_typed_and_validated() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("requires.toml");
        assert!(load_skill_requirements(&path).unwrap().file.is_empty());
        std::fs::write(&path, "[[file]]\npath = 'docs/a.md'\nwhy = 'context'\nreference = 'resources/a.md'\n[[skill]]\nname = 'dep'\ninstall = 'install <harness>'\n[[runtime]]\npath = '.atm-bd/*.db'\n").unwrap();
        let table = load_skill_requirements(&path).unwrap();
        assert_eq!(table.file[0].reference.as_deref(), Some("resources/a.md"));
        assert_eq!(table.skill[0].name, "dep");
        assert_eq!(table.runtime[0].path, ".atm-bd/*.db");
        for invalid in [
            "[[file]",
            "[[file]]\npath = ''\nwhy = 'x'",
            "[[file]]\npath = 'x'\nwhy = 'x'\nreference = '../x'",
            "[[skill]]\nname = '../x'\ninstall = 'x'",
            "[[runtime]]\npath = ''",
        ] {
            std::fs::write(&path, invalid).unwrap();
            let error = load_skill_requirements(&path).unwrap_err();
            assert!(
                error.contains("REQUIREMENTS_INVALID:")
                    && error.contains("fix the skill's requires.toml"),
                "{error}"
            );
        }
    }

    #[test]
    fn a_profile_overriding_nothing_has_all_eight_methods() {
        struct Plain;
        impl PhaseProfile for Plain {}
        let ctx = PhaseContext {
            profile: "plain".to_owned(),
            config: None,
            plugin: PluginSettings(BTreeMap::new()),
            team: "t".to_owned(),
            identity: "a".to_owned(),
            beads_repo: PathBuf::new(),
            main_repo: PathBuf::new(),
            argv: Vec::new(),
        };
        let none: Vec<AtmCommand> = Vec::new();
        assert_eq!(Plain.install(&ctx), none);
        assert_eq!(Plain.start(&ctx), none);
        assert_eq!(Plain.stop(&ctx), none);
        assert!(Plain.validate(&ctx).is_empty());
        assert_eq!(Plain.cron(&ctx), none);
        assert_eq!(Plain.queues(&ctx), Queues::default());
        assert_eq!(Plain.console(&ctx), 1);
        assert!(Plain.session_context(&ctx, "dev").is_empty());
    }

    #[test]
    fn lite_profile_parses_and_its_scripts_exist() {
        let dir = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../plugins/atm-bd-lite");
        let path = dir.join("profile.toml");
        let profile: Profile = sc_config::Layers::new()
            .push(sc_config::FileSource::new(&path))
            .load()
            .expect("profile.toml parses");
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
