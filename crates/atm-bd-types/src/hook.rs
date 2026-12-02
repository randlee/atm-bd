//! Task-hook surface (hooks/task-*.md): beads, transitions, guarded writes, typed refusals.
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
    Blocked,
    Deferred,
    Closed,
}

/// The bead's `stage:` label; an unknown label decodes to `Other`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Stage {
    Dev,
    Fix,
    Qa,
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

wire_names!(Status { Open => "open", InProgress => "in_progress", Blocked => "blocked",
                     Deferred => "deferred", Closed => "closed" });
wire_names!(Stage { Dev => "dev", Fix => "fix", Qa => "qa", Land => "land", Stack => "stack", Other => "other" });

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
            TaskNotAssignee = "TASK_NOT_ASSIGNEE", BranchMissingBase = "BRANCH_MISSING_BASE", CloseReasonEmpty = "CLOSE_REASON_EMPTY",
            CloseReportNotInline = "CLOSE_REPORT_NOT_INLINE", StackNotRecorded = "STACK_NOT_RECORDED",
            QaVerdict = "QA_VERDICT", FixEvidence = "FIX_EVIDENCE", QaNotOnStack = "QA_NOT_ON_STACK", QaNothingToReview = "QA_NOTHING_TO_REVIEW",
            FindingsNotPoured = "FINDINGS_NOT_POURED", PolicyBadParams = "POLICY_BAD_PARAMS", LandEvidence = "LAND_EVIDENCE",
            BeadNotClosed = "BEAD_NOT_CLOSED", InboxNotClear = "INBOX_NOT_CLEAR",
            PhaseConfigInvalid = "PHASE_CONFIG_INVALID", PhaseBeadsInvalid = "PHASE_BEADS_INVALID",
            PluginUnavailable = "PLUGIN_UNAVAILABLE", PluginFindings = "PLUGIN_FINDINGS",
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
error_ids!(declare_error_ids);

/// A command which selects a start/stop error-fix table.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Command {
    Start,
    Stop,
}

impl Command {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Start => "atm-bd.start",
            Self::Stop => "atm-bd.stop",
        }
    }
}

/// The ATM task hook a request came from (selects the fix table); a profile registers one script per hook.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Deserialize)]
pub enum Hook {
    #[serde(rename = "task.assign")]
    TaskAssign,
    #[serde(rename = "task.start")]
    TaskStart,
    #[serde(rename = "task.close")]
    TaskClose,
}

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

/// The Errors tables of hooks/task-assign.md, task-start.md and task-close.md, verbatim.
pub fn fix(hook: Hook, id: ErrorId) -> Fix {
    use {ErrorId::*, Hook::*, Owner::*};
    match (hook, id) {
        (TaskAssign, AssignNotLead) => row(Lead, &["Only the lead (<lead>) assigns. Ask the lead."]),
        (TaskAssign, BeadNotReady) => row(Lead, &["<bead> is blocked by <ids>. Close the blockers first.", "<bead> is <status>. Close the blockers first."]),
        (TaskAssign, BeadClosed) => row(Lead, &["<bead> is closed. Nothing to assign."]),
        (TaskAssign, _) => row(Lead, &["<what failed>. Retry or fix the phase."]),
        (TaskStart, TaskNotAssignee) => row(Dev, &["<bead> is assigned to <agent>, not you. Start only your own task."]),
        (TaskStart, BeadNotReady) => row(Dev, &["<bead> is blocked by <ids>. Wait for the lead.", "<bead> is <status>. Wait for the lead."]),
        (TaskStart, BeadClosed) => row(Dev, &["<bead> is closed. Nothing to start."]),
        (TaskClose, StackNotRecorded) => row(Dev, &["<branch> is not on the ledger. Run the stack block in your task, then close again."]),
        (TaskClose, CloseReportNotInline | CloseReasonEmpty) => row(Dev, &["Run `atm task close <bead> <outcome> --stdin` with the report (or reason)."]),
        (TaskClose, TaskNotAssignee) => row(Dev, &["<bead> is assigned to <agent>, not you."]),
        (TaskClose, BranchMissingBase) => row(Dev, &["Rebase <branch> onto <base>, then close again."]),
        (TaskClose, BeadClosed) => row(Dev, &["<bead> is already closed."]),
        (TaskClose, BeadNotReady) => row(Dev, &["<bead> is <status>; `atm task start` it first."]),
        (TaskClose, BeadNotClosed) => row(Dev, &["<bead> is not closed; close it first."]),
        (TaskClose, InboxNotClear) => row(Dev, &["Read and acknowledge your inbox, then close again."]),
        (TaskClose, QaVerdict) => row(Qa, &["End the report with one fenced block {\"verdict\": PASS or FINDINGS, \"sha\": …, \"findings\": [{\"id\": …, \"blocking\": true or false}]}."]),
        (TaskClose, FixEvidence) => row(Dev, &["Close with `atm task close <bead> completed --stdin` and one fenced JSON block: {\"fixed\": \"<40-hex sha>\"} or {\"not_reproducible\": \"<text>\"}."]),
        (TaskClose, LandEvidence) => row(Lead, &["Include one fenced JSON block with merged and a 40-hex merge SHA."]),
        (TaskClose, QaNotOnStack) => row(Qa, &["Your verdict is for <sha>; <branch> is at <head>. Review <head>, then close again."]),
        (TaskClose, FindingsNotPoured) => row(Qa, &["Findings <ids> are not poured or do not block <sprint>. Run the pour block, then close again."]),
        (TaskStart | TaskClose, _) => row(Lead, &["Not yours to fix: <what failed>. The lead has it."]),
    }
}

/// The start/stop Errors-table rows. Stop rows are populated when stop failures are recorded.
pub fn fix_command(command: Command, id: ErrorId) -> Fix {
    use {Command::*, ErrorId::*, Owner::*};
    match (command, id) {
        (Start, PhaseConfigInvalid) => row(
            Dev,
            &["Invalid phase config (<cause>). Fix it, then run `atm-bd start` again."],
        ),
        (Start, PhaseBeadsInvalid) => row(
            Dev,
            &["Fix the phase's beads and retry `atm-bd start --phase <phase>`."],
        ),
        (Start, PluginUnavailable) => row(
            Dev,
            &["Install the configured plug-in package, then retry start."],
        ),
        (Start, PluginFindings) => row(Dev, &["Resolve the plug-in findings, then retry start."]),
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

    /// `<CODE>: <fix>` for a hook; `<CODE>: <what failed>` without one (request parse, monitor).
    pub fn message(&self, hook: Option<Hook>) -> String {
        self.message_for(hook, None)
    }

    /// `<CODE>: <fix>` using either a hook or command error table.
    pub fn message_for(&self, hook: Option<Hook>, command: Option<Command>) -> String {
        let failed = self
            .context
            .iter()
            .map(|(k, v)| format!("{k}={}", v.text()))
            .collect::<Vec<_>>()
            .join(", ");
        let Some(hook) = hook else {
            if let Some(command) = command {
                let alts = fix_command(command, self.id).text;
                let text = alts
                    .iter()
                    .find_map(|t| self.fill(t, &failed))
                    .unwrap_or_else(|| alts.last().map_or(String::new(), |t| (*t).to_owned()));
                return format!("{}: {text}", self.id.code());
            }
            return format!("{}: {}", self.id.code(), failed);
        };
        let alts = fix(hook, self.id).text;
        let text = alts
            .iter()
            .find_map(|t| self.fill(t, &failed))
            .unwrap_or_else(|| alts.last().map_or(String::new(), |t| (*t).to_owned()));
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
            if key == "what failed" {
                out.push_str(failed);
            } else if let Some((_, value)) = self.context.iter().find(|(name, _)| name == key) {
                out.push_str(&value.text());
            } else {
                out.push_str(&rest[i..=j]);
            }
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
    use super::{fix, fix_command, Command, Ctx, ErrorId, Hook, Owner, Refusal};

    #[test]
    fn refusal_implements_standard_error_and_displays_its_context() {
        fn assert_std_error<T: std::error::Error>() {}
        assert_std_error::<Refusal>();

        let refusal =
            Refusal::new(ErrorId::RequestInvalid).with("field", Ctx::One("outcome".to_owned()));
        assert_eq!(refusal.to_string(), "REQUEST_INVALID: field=outcome");
    }

    #[test]
    fn refusal_fill_keeps_unavailable_placeholders_and_substitutes_available_ones() {
        let refusal =
            Refusal::new(ErrorId::RequestInvalid).with("field", Ctx::One("team".to_owned()));
        assert_eq!(
            refusal.fill("bad <field>; expected <expected>", ""),
            Some("bad team; expected <expected>".to_owned())
        );
    }

    #[test]
    fn fix_evidence_has_a_task_close_fix_row() {
        let row = fix(Hook::TaskClose, ErrorId::FixEvidence);
        assert_eq!(row.owner, Owner::Dev);
        assert!(row.text[0].contains("--stdin"));
        assert!(row.text[0].contains("not_reproducible"));
    }

    #[test]
    fn start_error_ids_have_command_keyed_fix_rows() {
        for id in [
            ErrorId::PhaseConfigInvalid,
            ErrorId::PhaseBeadsInvalid,
            ErrorId::PluginUnavailable,
            ErrorId::PluginFindings,
        ] {
            let fix = fix_command(Command::Start, id);
            assert!(!fix.text.is_empty());
        }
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
            Status::Blocked | Status::Deferred => Self::AssignNotReady,
            Status::Open | Status::InProgress if assignee == Some(wanted) => Self::AssignSame,
            Status::Open | Status::InProgress => Self::Assign,
        }
    }
}

impl StartTransition {
    pub fn select(status: Status) -> Self {
        match status {
            Status::Open => Self::Start,
            Status::InProgress => Self::StartAgain,
            Status::Closed => Self::StartClosed,
            Status::Blocked | Status::Deferred => Self::StartNotReady,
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
    pub lead: String,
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

/// Reads and the one guarded write a hook makes. The beads-cache adapter implements it.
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
