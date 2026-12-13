//! Task-hook surface (plugins/atm-bd-lite/diagrams/task-*.d2): beads, transitions, guarded writes, typed refusals.
use std::fmt;

use serde::{Deserialize, Serialize};

macro_rules! string_id {
    ($name:ident, $doc:literal) => {
        #[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize)]
        #[serde(transparent)]
        #[doc = $doc]
        pub struct $name(String);

        impl $name {
            pub fn new(value: impl Into<String>) -> Option<Self> {
                let value = value.into();
                (!value.is_empty()).then_some(Self(value))
            }

            pub fn as_str(&self) -> &str {
                &self.0
            }
        }

        impl std::fmt::Display for $name {
            fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
                f.write_str(self.as_str())
            }
        }
    };
}

string_id!(
    BeadId,
    "A bead's stable identity. Empty strings are not valid identifiers."
);

string_id!(
    BranchName,
    "A Git branch name. Empty strings are not valid branch names."
);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Status {
    Open,
    InProgress,
    Hooked,
    Blocked,
    Deferred,
    Pinned,
    Closed,
}

/// The bead's `stage:` label; an unknown label decodes to `Other`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stage {
    Dev,
    Fix,
    Qa,
    Review,
    Land,
    Stack,
    Other,
}

// Define each wire spelling once for both reading and writing.
macro_rules! wire_names {
    ($kind:ident { $($variant:ident => $text:literal),+ $(,)? }) => {
        impl $kind {
            fn parse_name(value: &str) -> Option<Self> {
                match value { $($text => Some(Self::$variant),)+ _ => None }
            }
            pub const fn as_str(self) -> &'static str {
                match self { $(Self::$variant => $text,)+ }
            }
        }
    };
    ($kind:ident, as_str { $($variant:ident => $text:literal),+ $(,)? }) => {
        impl $kind {
            pub const fn as_str(self) -> &'static str {
                match self { $(Self::$variant => $text,)+ }
            }
        }
    };
}

wire_names!(Status { Open => "open", InProgress => "in_progress", Hooked => "hooked", Blocked => "blocked",
                     Deferred => "deferred", Pinned => "pinned", Closed => "closed" });
wire_names!(Stage { Dev => "dev", Fix => "fix", Qa => "qa", Review => "review", Land => "land", Stack => "stack", Other => "other" });

impl Status {
    pub fn parse(value: &str) -> Option<Self> {
        Self::parse_name(value)
    }
}
impl Stage {
    pub fn parse(value: &str) -> Self {
        Self::parse_name(value).unwrap_or(Self::Other)
    }
}

/// The operation selected by a guarded patch.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PatchKind {
    Assign,
    Start,
    Reopen,
    Close,
}
wire_names!(PatchKind, as_str { Assign => "assign", Start => "start", Reopen => "reopen", Close => "close" });

/// A 40-hex commit id.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(transparent)]
pub struct Sha(String);

impl Sha {
    pub fn parse(text: &str) -> Option<Sha> {
        (text.len() == 40 && text.bytes().all(|b| b.is_ascii_hexdigit()))
            .then(|| Sha(text.to_owned()))
    }
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

macro_rules! error_ids {
    ($callback:ident) => {
        $callback! {
            RequestInvalid = "REQUEST_INVALID", PhaseUnreadable = "PHASE_UNREADABLE", ProfileMismatch = "PROFILE_MISMATCH",
            CacheUnavailable = "CACHE_UNAVAILABLE", BeadNotFound = "BEAD_NOT_FOUND", BeadNotReady = "BEAD_NOT_READY",
            BeadClosed = "BEAD_CLOSED", BeadRaced = "BEAD_RACED", AssignNotLead = "ASSIGN_NOT_LEAD",
            TaskNotAssignee = "TASK_NOT_ASSIGNEE", BeadStillClaimed = "BEAD_STILL_CLAIMED", CloseReasonEmpty = "CLOSE_REASON_EMPTY",
            CloseReportNotInline = "CLOSE_REPORT_NOT_INLINE", StackNotRecorded = "STACK_NOT_RECORDED",
            QaVerdict = "QA_VERDICT", FixEvidence = "FIX_EVIDENCE", QaNotOnStack = "QA_NOT_ON_STACK", QaNothingToReview = "QA_NOTHING_TO_REVIEW",
            FindingsNotPoured = "FINDINGS_NOT_POURED", FindingsIdsInvalid = "FINDINGS_IDS_INVALID", PolicyBadParams = "POLICY_BAD_PARAMS", LandEvidence = "LAND_EVIDENCE",
            BeadNotClosed = "BEAD_NOT_CLOSED", InboxNotClear = "INBOX_NOT_CLEAR",
            PhaseConfigInvalid = "PHASE_CONFIG_INVALID", PhaseBeadsInvalid = "PHASE_BEADS_INVALID",
            ProfileDowngrade = "PROFILE_DOWNGRADE", ProfileVersionInvalid = "PROFILE_VERSION_INVALID",
            PhaseLeadNotOnTeam = "PHASE_LEAD_NOT_ON_TEAM",
            PluginUnavailable = "PLUGIN_UNAVAILABLE", PluginFindings = "PLUGIN_FINDINGS",
            AtmBdVersionMismatch = "ATM_BD_VERSION_MISMATCH", AtmUnavailable = "ATM_UNAVAILABLE",
            GitUnavailable = "GIT_UNAVAILABLE",
            ComposeFailed = "COMPOSE_FAILED", ComposeTimeout = "COMPOSE_TIMEOUT",
            ComposeTemplateOutsideRepo = "COMPOSE_TEMPLATE_OUTSIDE_REPO",
            MarketplaceUnavailable = "MARKETPLACE_UNAVAILABLE", MarketplaceInvalid = "MARKETPLACE_INVALID",
            LanguageUnavailable = "LANGUAGE_UNAVAILABLE",
        }
    };
}
#[cfg(feature = "python")]
pub(crate) use error_ids;

macro_rules! declare_error_ids {
    ($($id:ident = $code:literal),* $(,)?) => {
        /// One id per failure, both surfaces. Hook rows: hooks/*.md Errors tables; start/stop command rows: atm-bd.
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
        pub enum ErrorId { $($id),* }
        impl ErrorId {
            pub const fn code(self) -> &'static str { match self { $(Self::$id => $code),* } }
        }
    };
}

error_ids!(declare_error_ids);

/// A task hook or atm-bd command; selects the corresponding fix table.
macro_rules! hook_wire_names {
    ($($variant:ident => $wire:literal),+ $(,)?) => {
        #[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Deserialize)]
        pub enum Hook {
            $(#[serde(rename = $wire)] $variant),+
        }

        impl Hook {
            pub const fn as_str(self) -> &'static str {
                match self { $(Self::$variant => $wire),+ }
            }
        }
    };
}

hook_wire_names!(
    TaskAssign => "task.assign",
    TaskStart => "task.start",
    TaskClose => "task.close",
    Start => "atm-bd.start",
    Stop => "atm-bd.stop",
);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Owner {
    Dev,
    Qa,
    Lead,
}

/// One Errors-table row: owner and fix text; alternatives are tried in order (first fully filled wins).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Fix {
    pub owner: Owner,
    pub text: &'static [&'static str],
}

const fn row(owner: Owner, text: &'static [&'static str]) -> Fix {
    Fix { owner, text }
}

/// The Errors tables of task hooks and atm-bd start/stop commands.
pub fn fix(hook: Hook, id: ErrorId) -> Fix {
    use {ErrorId::*, Hook::*, Owner::*};
    match (hook, id) {
        (TaskAssign, AssignNotLead) => row(Lead, &["Only the lead (<lead>) assigns. Ask the lead."]),
        (TaskAssign, BeadNotReady) => row(Lead, &["<bead> is blocked by <ids>. Close the blockers first.", "<bead> is <status>. Close the blockers first."]),
        (TaskAssign, BeadClosed) => row(Lead, &["<bead> is closed. Nothing to assign."]),
        (TaskAssign, TaskNotAssignee) => row(Lead, &["<bead> is assigned to <agent>, not the task recipient. Update the bead assignee to match the recipient, then retry."]),
        (TaskAssign, _) => row(Lead, &["<what failed>. Inspect the failure, correct the bead or phase configuration, then retry."]),
        (TaskStart, TaskNotAssignee) => row(Dev, &["<bead> is assigned to <agent>, not you. Start only your own task."]),
        (TaskStart, BeadNotReady) => row(Dev, &["<bead> is blocked by <ids>. Wait for the lead.", "<bead> is <status>. Wait for the lead."]),
        (TaskStart, BeadClosed) => row(Dev, &["<bead> is closed. Nothing to start."]),
        (TaskClose, StackNotRecorded) => row(Dev, &["<branch> is not on the ledger. Run the stack block in your task, then close again with one fenced JSON layer block: {\"layer\": 1, \"base\": \"main\", \"head\": \"0123456789abcdef0123456789abcdef01234567\"}."]),
        (TaskClose, CacheUnavailable) => row(Dev, &["<phase> data is unavailable (<reason>). Retry the close hook."]),
        (TaskClose, GitUnavailable) => row(Dev, &["Git data is unavailable (<reason>). Retry the close hook."]),
        (TaskClose, CloseReportNotInline | CloseReasonEmpty) => row(Dev, &["Run `atm task close <bead> <outcome> --stdin` with the report (or reason)."]),
        (TaskClose, TaskNotAssignee) => row(Dev, &["<bead> is assigned to <agent>, not you."]),
        (TaskClose, BeadStillClaimed) => row(Dev, &["Return <bead> to open with `bd update <bead> --status open`, then close again."]),
        (TaskClose, BeadClosed) => row(Dev, &["<bead> is already closed."]),
        (TaskClose, BeadNotReady) => row(Dev, &["<bead> is <status>; `atm task start` it first."]),
        (TaskClose, BeadNotClosed) => row(Dev, &["<bead> is not closed; close it first."]),
        (TaskClose, InboxNotClear) => row(Dev, &["Read and acknowledge your inbox, then close again."]),
        (TaskClose, QaVerdict) => row(Qa, &["End the report with one fenced block {\"verdict\": PASS or FINDINGS, \"sha\": …, \"findings\": [{\"id\": …, \"blocking\": true or false}]}."]),
        (TaskClose, FixEvidence) => row(Dev, &["Close with `atm task close <bead> completed --stdin` and one fenced JSON block: {\"fixed\": \"<40-hex sha>\"} or {\"not_reproducible\": \"<text>\"}."]),
        (TaskClose, LandEvidence) => row(Lead, &["Include one fenced JSON block with merged and a 40-hex merge SHA."]),
        (TaskClose, QaNotOnStack) => row(Qa, &["Your verdict is for <sha>; <branch> is at <head>. Review <head>, then close again."]),
        (TaskClose, FindingsNotPoured) => row(Qa, &["Findings <ids> are not poured or do not block <sprint>. Run the pour block, then close again."]),
        (TaskClose, FindingsIdsInvalid) => row(Qa, &[r#"QA finding ids must be a JSON array of bead IDs. Build FINDINGS_VARS with `jq --argjson ids "$IDS"` and retry the close."#]),
        (TaskStart | TaskClose, _) => row(Lead, &["Not yours to fix: <what failed>. The lead has it."]),
        (Start, ProfileDowngrade) => row(Dev, &["Profile <profile> cannot downgrade from <old> to <incoming>. Install a profile with major version <major> or higher, then retry."]),
        (Start, ProfileVersionInvalid) => row(Dev, &["Profile <profile> version is invalid (<cause>). Correct the version in <record> or the installed profile.toml, then retry."]),
        (Start, PhaseConfigInvalid) => row(Dev, &["Invalid phase config (<cause>). Fix it, then run atm-bd start again."]),
        (Start, PhaseLeadNotOnTeam) => row(Dev, &["phase-lead <agent> is not on team <team>. Add the agent to that team or set phase-lead to a team member in .atm-bd/phase-<phase>.toml, then run atm-bd start --phase <phase> again."]),
        (Start, PhaseBeadsInvalid) => row(Dev, &["Fix the phase's beads and retry atm-bd start --phase <phase>." ]),
        (Start, PluginUnavailable) => row(Dev, &["Install the configured plug-in package, then retry start."]),
        (Start, PluginFindings) => row(Dev, &["Resolve the plug-in findings, then retry start."]),
        (Start, AtmBdVersionMismatch) => row(Dev, &["This repo's atm-bd record is <installed>, but the machine has <current>. Run `atm-bd install <plugin> --repo <repo>`."]),
        (Start | Stop, AtmUnavailable) => row(Dev, &["ATM is unavailable (<reason>). Check that the ATM CLI and daemon are available, then retry."]),
        (Start, _) => row(Lead, &["Ask the lead to resolve this start failure."]),
        (Stop, _) => row(Lead, &["Ask the lead to resolve this stop failure."]),
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Ctx {
    One(String),
    Many(Vec<String>),
}

impl Ctx {
    fn text(&self) -> String {
        match self {
            Ctx::One(s) => s.clone(),
            Ctx::Many(v) => v.join(", "),
        }
    }
}

/// A typed refusal: an id plus the named values its fix text fills (`<bead>`, `<ids>`, ...).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Refusal {
    pub id: ErrorId,
    /// Dynamic placeholder values matching the Python constructor's keyword arguments.
    pub context: Vec<(String, Ctx)>,
}

impl Refusal {
    pub fn new(id: ErrorId) -> Self {
        Refusal {
            id,
            context: Vec::new(),
        }
    }
    pub fn with(mut self, key: &str, value: Ctx) -> Self {
        self.context.push((key.to_owned(), value));
        self
    }

    /// `<CODE>: <fix>` for the hook or command; `<CODE>: <what failed>` without one.
    pub fn message(&self, hook: Option<Hook>) -> String {
        let failed = self
            .context
            .iter()
            .map(|(k, v)| format!("{k}={}", v.text()))
            .collect::<Vec<_>>()
            .join(", ");
        let Some(hook) = hook else {
            return format!("{}: {}", self.id.code(), failed);
        };
        let text = if hook == Hook::Start && self.id == ErrorId::PhaseConfigInvalid {
            self.context
                .iter()
                .any(|(name, _)| name == "phase_lead_remedy")
                .then(|| {
                    self.fill(
                        "Invalid phase config (<cause>). <phase_lead_remedy>",
                        &failed,
                    )
                })
                .flatten()
        } else {
            None
        }
        .unwrap_or_else(|| {
            let alts = fix(hook, self.id).text;
            alts.iter()
                .find_map(|text| self.fill(text, &failed))
                .unwrap_or_else(|| alts.last().map_or(String::new(), |text| (*text).to_owned()))
        });
        format!("{}: {text}", self.id.code())
    }

    fn fill(&self, text: &str, failed: &str) -> Option<String> {
        let (mut out, mut rest) = (String::new(), text);
        while let Some((i, j)) = rest
            .find('<')
            .and_then(|i| rest[i..].find('>').map(|j| (i, i + j)))
        {
            let key = &rest[i + 1..j];
            out.push_str(&rest[..i]);
            out.push_str(&if key == "what failed" {
                failed.to_owned()
            } else {
                self.context.iter().find(|(name, _)| name == key)?.1.text()
            });
            rest = &rest[j + 1..];
        }
        out.push_str(rest);
        Some(out)
    }
}

impl fmt::Display for Refusal {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.message(None))
    }
}

impl std::error::Error for Refusal {}

#[cfg(test)]
mod refusal_error_tests {
    use super::{fix, Ctx, ErrorId, Hook, Owner, Refusal};

    #[test]
    fn refusal_implements_standard_error_and_displays_its_context() {
        fn assert_std_error<T: std::error::Error>() {}
        assert_std_error::<Refusal>();

        let refusal =
            Refusal::new(ErrorId::RequestInvalid).with("field", Ctx::One("outcome".to_owned()));
        assert_eq!(refusal.to_string(), "REQUEST_INVALID: field=outcome");
    }

    #[test]
    fn fix_evidence_has_a_task_close_fix_row() {
        let row = fix(Hook::TaskClose, ErrorId::FixEvidence);
        assert_eq!(row.owner, Owner::Dev);
        assert!(row.text[0].contains("--stdin"));
        assert!(row.text[0].contains("not_reproducible"));
    }

    #[test]
    fn start_error_ids_have_hook_fix_rows() {
        for id in [
            ErrorId::PhaseConfigInvalid,
            ErrorId::PhaseBeadsInvalid,
            ErrorId::ProfileDowngrade,
            ErrorId::ProfileVersionInvalid,
            ErrorId::PluginUnavailable,
            ErrorId::PluginFindings,
            ErrorId::AtmBdVersionMismatch,
            ErrorId::AtmUnavailable,
        ] {
            let fix = fix(Hook::Start, id);
            assert!(!fix.text.is_empty());
        }
    }

    #[test]
    fn invalid_qa_finding_ids_have_a_typed_fix_row() {
        let row = fix(Hook::TaskClose, ErrorId::FindingsIdsInvalid);
        assert_eq!(row.owner, Owner::Qa);
        assert!(row.text[0].contains("JSON array"));
        assert!(row.text[0].contains("--argjson ids"));
    }

    #[test]
    fn git_unavailable_has_a_task_close_fix_row() {
        let row = fix(Hook::TaskClose, ErrorId::GitUnavailable);
        assert_eq!(row.owner, Owner::Dev);
        assert!(row.text[0].contains("Git data is unavailable"));
    }
}

/// One stack ledger layer; also the WORK_CLOSE evidence.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Layer {
    pub branch: Option<BranchName>,
    pub head: Sha,
    pub pr: u64,
    pub base: Option<BranchName>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Stack {
    pub layers: Vec<Layer>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Bead {
    pub id: BeadId,
    pub status: Status,
    pub stage: Stage,
    pub assignee: Option<String>,
    pub open_blockers: Vec<BeadId>,
    /// Ids of the beads this bead blocks.
    pub blocks_ids: Vec<BeadId>,
    pub branch: Option<BranchName>,
    pub worktree: Option<String>,
    pub base_commit: Option<String>,
    pub stack_bead: Option<BeadId>,
    pub sprint: Option<String>,
    pub phase: Option<String>,
    pub checked_bead: Option<BeadId>,
    /// Set on the stage:stack bead only.
    pub stack: Option<Stack>,
}

impl Bead {
    pub fn blocks(&self, bead_id: Option<&BeadId>) -> bool {
        bead_id.is_some_and(|bead_id| self.blocks_ids.iter().any(|b| b == bead_id))
    }
    pub fn layer_for(&self, branch: &BranchName) -> Option<&Layer> {
        self.stack
            .as_ref()?
            .layers
            .iter()
            .find(|l| l.branch.as_ref() == Some(branch))
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Finding {
    pub id: BeadId,
    pub blocking: bool,
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct QaPass {
    pub sha: Sha,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum FixEvidence {
    Fixed(Sha),
    NotReproducible(String),
}
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct QaFail {
    pub sha: Sha,
    pub findings: Vec<Finding>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
pub struct Merged {
    pub sha: Sha,
}

/// What a close records on the bead (T-CLOSE-02..04).
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Evidence {
    Layer(Layer),
    QaPass(QaPass),
    QaFail(QaFail),
    Merged(Merged),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AssignTransition {
    AssignSame,
    Assign,
    AssignClosed,
    AssignNotReady,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum StartTransition {
    Start,
    StartAgain,
    StartClosed,
    StartNotReady,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CloseTransition {
    GiveBack,
    WorkClose,
    QaPass,
    QaFindings,
    Land,
}

impl AssignTransition {
    pub fn select(status: Status, assignee: Option<&str>, wanted: &str) -> Self {
        match status {
            Status::Closed => Self::AssignClosed,
            Status::Blocked | Status::Deferred | Status::Pinned => Self::AssignNotReady,
            Status::Open | Status::InProgress | Status::Hooked if assignee == Some(wanted) => {
                Self::AssignSame
            }
            Status::Open | Status::InProgress | Status::Hooked => Self::Assign,
        }
    }
}

impl StartTransition {
    pub fn select(status: Status) -> Self {
        match status {
            Status::Open => Self::Start,
            Status::InProgress | Status::Hooked => Self::StartAgain,
            Status::Closed => Self::StartClosed,
            Status::Blocked | Status::Deferred | Status::Pinned => Self::StartNotReady,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Template {
    Refuse,
    DevClose,
    QaPass,
    QaFindings,
    LandClose,
}

/// A template the phase file names, read at load (the daemon renders from these bytes).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TemplateFile {
    pub path: String,
    pub root: String,
    pub bytes: Vec<u8>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PhaseFile {
    pub profile: String,
    pub phase_lead: String,
    /// Indexed by `Template as usize`.
    pub templates: [TemplateFile; 5],
    /// Other top-level string keys (`root`, `integration_branch`, keys a policy param names).
    pub keys: Vec<(String, String)>,
}

impl PhaseFile {
    pub fn template(&self, which: Template) -> &TemplateFile {
        &self.templates[which as usize]
    }
    pub fn key(&self, name: &str) -> Option<&str> {
        self.keys
            .iter()
            .find(|(k, _)| k == name)
            .map(|(_, v)| v.as_str())
    }
}

/// The snapshot a guarded write compares: applied only if status and assignee are unchanged, else BEAD_RACED.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Guard {
    pub bead_id: BeadId,
    pub status: Status,
    pub assignee: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum BeadPatch {
    Assign { guard: Guard, agent: String },
    Start { guard: Guard },
    Reopen { guard: Guard },
    Close { guard: Guard, evidence: Evidence },
}

impl BeadPatch {
    pub fn kind(&self) -> PatchKind {
        match self {
            Self::Assign { .. } => PatchKind::Assign,
            Self::Start { .. } => PatchKind::Start,
            Self::Reopen { .. } => PatchKind::Reopen,
            Self::Close { .. } => PatchKind::Close,
        }
    }
    pub fn snapshot(&self) -> &Guard {
        match self {
            Self::Assign { guard, .. }
            | Self::Start { guard }
            | Self::Reopen { guard }
            | Self::Close { guard, .. } => guard,
        }
    }
    fn guard(b: &Bead) -> Guard {
        Guard {
            bead_id: b.id.clone(),
            status: b.status,
            assignee: b.assignee.clone(),
        }
    }
    pub fn assign(snapshot: &Bead, agent: &str) -> Self {
        Self::Assign {
            guard: Self::guard(snapshot),
            agent: agent.to_owned(),
        }
    }
    pub fn start(snapshot: &Bead) -> Self {
        Self::Start {
            guard: Self::guard(snapshot),
        }
    }
    pub fn reopen(snapshot: &Bead) -> Self {
        Self::Reopen {
            guard: Self::guard(snapshot),
        }
    }
    pub fn close(snapshot: &Bead, evidence: Evidence) -> Self {
        Self::Close {
            guard: Self::guard(snapshot),
            evidence,
        }
    }
}

/// Reads and the one guarded write a hook makes.
/// Intentionally open: a plug-in may replace this hook port.
pub trait BeadStore {
    fn refresh(&self, bead_ids: &[Option<BeadId>]) -> Result<(), Refusal>;
    fn show(&self, bead_id: Option<&BeadId>) -> Result<Bead, Refusal>;
    /// The ledger layer for the supplied checked bead's branch.
    fn target_layer(&self, checked_bead: &Bead) -> Result<Layer, Refusal>;
    fn update(&self, patch: &BeadPatch, actor: &str) -> Result<(), Refusal>;
}

/// Loads `.atm-bd/phase-<x>.toml`; PHASE_UNREADABLE, or PROFILE_MISMATCH when `profile` differs.
/// Intentionally open: a plug-in may replace this hook port.
pub trait PhaseFiles {
    fn load(&self, path: &str, profile: &str) -> Result<PhaseFile, Refusal>;
}
