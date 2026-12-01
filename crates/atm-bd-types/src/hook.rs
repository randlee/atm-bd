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
impl PatchKind {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Assign => "assign",
            Self::Start => "start",
            Self::Reopen => "reopen",
            Self::Close => "close",
        }
    }
}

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
    ($($id:ident = $code:literal),* $(,)?) => {
        /// One id per failure, both surfaces. Hook rows: hooks/*.md Errors tables; POLICY_BAD_PARAMS: policy load.
        #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
        pub enum ErrorId { $($id),* }
        impl ErrorId {
            pub const fn code(self) -> &'static str { match self { $(Self::$id => $code),* } }
        }
    };
}

error_ids! {
    RequestInvalid = "REQUEST_INVALID", PhaseUnreadable = "PHASE_UNREADABLE", ProfileMismatch = "PROFILE_MISMATCH",
    CacheUnavailable = "CACHE_UNAVAILABLE", BeadNotFound = "BEAD_NOT_FOUND", BeadNotReady = "BEAD_NOT_READY",
    BeadClosed = "BEAD_CLOSED", BeadRaced = "BEAD_RACED", AssignNotLead = "ASSIGN_NOT_LEAD",
    TaskNotAssignee = "TASK_NOT_ASSIGNEE", CloseReasonEmpty = "CLOSE_REASON_EMPTY",
    CloseReportNotInline = "CLOSE_REPORT_NOT_INLINE", StackNotRecorded = "STACK_NOT_RECORDED",
    QaVerdict = "QA_VERDICT", QaNotOnStack = "QA_NOT_ON_STACK", QaNothingToReview = "QA_NOTHING_TO_REVIEW",
    FindingsNotPoured = "FINDINGS_NOT_POURED", PolicyBadParams = "POLICY_BAD_PARAMS", LandEvidence = "LAND_EVIDENCE",
    BeadNotClosed = "BEAD_NOT_CLOSED", InboxNotClear = "INBOX_NOT_CLEAR", ParentCycle = "PARENT_CYCLE",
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
        (TaskClose, BeadClosed) => row(Dev, &["<bead> is already closed."]),
        (TaskClose, BeadNotReady) => row(Dev, &["<bead> is <status>; `atm task start` it first."]),
        (TaskClose, BeadNotClosed) => row(Dev, &["<bead> is not closed; close it first."]),
        (TaskClose, InboxNotClear) => row(Dev, &["Read and acknowledge your inbox, then close again."]),
        (TaskClose, ParentCycle) => row(Lead, &["fix the parent of <repeated id> in bd so the chain ends at a root"]),
        (TaskClose, QaVerdict) => row(Qa, &["End the report with one fenced block {\"verdict\": PASS or FINDINGS, \"sha\": …, \"findings\": [{\"id\": …, \"blocking\": true or false}]}."]),
        (TaskClose, LandEvidence) => row(Lead, &["Include one fenced JSON block with merged and a 40-hex merge SHA."]),
        (TaskClose, QaNotOnStack) => row(Qa, &["Your verdict is for <sha>; <branch> is at <head>. Review <head>, then close again."]),
        (TaskClose, FindingsNotPoured) => row(Qa, &["Findings <ids> are not poured or do not block <sprint>. Run the pour block, then close again."]),
        (TaskStart | TaskClose, _) => row(Lead, &["Not yours to fix: <what failed>. The lead has it."]),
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
        let failed = self
            .context
            .iter()
            .map(|(k, v)| format!("{k}={}", v.text()))
            .collect::<Vec<_>>()
            .join(", ");
        let Some(hook) = hook else {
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
            out.push_str(&if key == "what failed" {
                failed.to_owned()
            } else {
                self.context.iter().find(|(k, _)| k == key)?.1.text()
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
    use super::{Ctx, ErrorId, Refusal};

    #[test]
    fn refusal_implements_standard_error_and_displays_its_context() {
        fn assert_std_error<T: std::error::Error>() {}
        assert_std_error::<Refusal>();

        let refusal =
            Refusal::new(ErrorId::RequestInvalid).with("field", Ctx::One("outcome".to_owned()));
        assert_eq!(refusal.to_string(), "REQUEST_INVALID: field=outcome");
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
    pub parent_id: Option<BeadId>,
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

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Finding {
    pub id: BeadId,
    pub blocking: bool,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct QaPass {
    pub sha: Sha,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct QaFail {
    pub sha: Sha,
    pub findings: Vec<Finding>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Merged {
    pub sha: Sha,
}

/// What a close records on the bead (T-CLOSE-02..04).
#[derive(Clone, Debug, PartialEq, Eq)]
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
    pub profile: Option<String>,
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

/// The optional fields used to decide whether a task belongs to a phase.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PhaseOwnership {
    pub path: String,
    pub profile: Option<String>,
    pub root: Option<String>,
}

/// A controlled read or cycle failure encountered while deciding ownership.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ReadFailure {
    Bead { bead_id: String, refusal: Refusal },
    PhaseFile { path: String, refusal: Refusal },
    ParentCycle { bead_id: String },
}

impl ReadFailure {
    pub fn refusal(&self) -> Refusal {
        match self {
            Self::Bead { refusal, .. } | Self::PhaseFile { refusal, .. } => refusal.clone(),
            Self::ParentCycle { bead_id } => {
                Refusal::new(ErrorId::ParentCycle).with("repeated id", Ctx::One(bead_id.clone()))
            }
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum OwnershipDecision {
    NotApplicable,
    Owned,
    ChainRequired,
    Refused(ReadFailure),
}

/// Decide ownership from already-read data; this function performs no I/O.
pub fn decide_ownership(
    parent_chain: Option<Result<&[String], ReadFailure>>,
    phase_file: Result<&PhaseOwnership, ReadFailure>,
    declared_profiles: &[&str],
    task_id: &str,
) -> OwnershipDecision {
    let phase = match phase_file {
        Ok(phase) => phase,
        Err(failure) => return OwnershipDecision::Refused(failure),
    };
    let Some(profile) = phase.profile.as_deref() else {
        return OwnershipDecision::NotApplicable;
    };
    if !declared_profiles.contains(&profile) {
        return OwnershipDecision::NotApplicable;
    }
    let Some(parent_chain) = parent_chain else {
        return OwnershipDecision::ChainRequired;
    };
    let chain = match parent_chain {
        Ok(chain) => chain,
        Err(ReadFailure::Bead { bead_id, refusal })
            if bead_id == task_id && refusal.id == ErrorId::BeadNotFound =>
        {
            return OwnershipDecision::NotApplicable
        }
        Err(failure) => return OwnershipDecision::Refused(failure),
    };
    let Some(root) = phase.root.as_deref() else {
        return OwnershipDecision::Refused(ReadFailure::PhaseFile {
            path: phase.path.clone(),
            refusal: Refusal::new(ErrorId::PhaseUnreadable).with("key", Ctx::One("root".into())),
        });
    };
    if chain.iter().any(|bead| bead == root) {
        OwnershipDecision::Owned
    } else {
        OwnershipDecision::NotApplicable
    }
}

#[cfg(test)]
mod ownership_tests {
    use super::*;

    fn phase(profile: Option<&str>, root: Option<&str>) -> PhaseOwnership {
        PhaseOwnership {
            path: ".atm-bd/phase-x.toml".into(),
            profile: profile.map(str::to_owned),
            root: root.map(str::to_owned),
        }
    }

    #[test]
    fn ownership_checks_profile_before_chain_and_root_membership() {
        let cycle = ReadFailure::ParentCycle {
            bead_id: "b".into(),
        };
        assert_eq!(
            decide_ownership(
                Some(Err(cycle.clone())),
                Ok(&phase(None, None)),
                &["lite"],
                "task"
            ),
            OwnershipDecision::NotApplicable
        );
        assert_eq!(
            decide_ownership(
                Some(Err(cycle.clone())),
                Ok(&phase(Some("other"), None)),
                &["lite"],
                "task"
            ),
            OwnershipDecision::NotApplicable
        );
        assert_eq!(
            decide_ownership(
                Some(Err(cycle.clone())),
                Ok(&phase(Some("lite"), Some("root"))),
                &["lite"],
                "task"
            ),
            OwnershipDecision::Refused(cycle)
        );
        assert_eq!(
            decide_ownership(
                Some(Ok(&["task".into(), "root".into()])),
                Ok(&phase(Some("lite"), Some("root"))),
                &["lite"],
                "task"
            ),
            OwnershipDecision::Owned
        );
        assert_eq!(
            decide_ownership(
                Some(Ok(&["task".into()])),
                Ok(&phase(Some("lite"), Some("root"))),
                &["lite"],
                "task"
            ),
            OwnershipDecision::NotApplicable
        );
    }

    #[test]
    fn declared_profile_without_root_is_phase_file_refusal() {
        assert_eq!(
            decide_ownership(
                Some(Ok(&[])),
                Ok(&phase(Some("lite"), None)),
                &["lite"],
                "task"
            ),
            OwnershipDecision::Refused(ReadFailure::PhaseFile {
                path: ".atm-bd/phase-x.toml".into(),
                refusal: Refusal::new(ErrorId::PhaseUnreadable)
                    .with("key", Ctx::One("root".into())),
            })
        );
    }

    #[test]
    fn task_id_not_a_bead_is_not_applicable_but_parent_read_fails_closed() {
        let phase = phase(Some("lite"), Some("root"));
        let missing = ReadFailure::Bead {
            bead_id: "task".into(),
            refusal: Refusal::new(ErrorId::BeadNotFound),
        };
        assert_eq!(
            decide_ownership(Some(Err(missing)), Ok(&phase), &["lite"], "task"),
            OwnershipDecision::NotApplicable
        );
        let parent_failure = ReadFailure::Bead {
            bead_id: "parent".into(),
            refusal: Refusal::new(ErrorId::CacheUnavailable),
        };
        assert_eq!(
            decide_ownership(
                Some(Err(parent_failure.clone())),
                Ok(&phase),
                &["lite"],
                "task"
            ),
            OwnershipDecision::Refused(parent_failure)
        );
        let cycle = ReadFailure::ParentCycle {
            bead_id: "parent".into(),
        };
        assert_eq!(cycle.refusal().id, ErrorId::ParentCycle);
        assert_eq!(cycle.refusal().context[0].0, "repeated id");
        assert_eq!(cycle.refusal().context[0].1, Ctx::One("parent".into()));
    }

    #[test]
    fn shared_close_error_ids_have_fix_rows() {
        assert_eq!(ErrorId::BeadNotClosed.code(), "BEAD_NOT_CLOSED");
        assert_eq!(ErrorId::InboxNotClear.code(), "INBOX_NOT_CLEAR");
        assert!(fix(Hook::TaskClose, ErrorId::BeadNotClosed)
            .text
            .iter()
            .any(|text| text.contains("<bead>")));
        assert!(!fix(Hook::TaskClose, ErrorId::InboxNotClear).text.is_empty());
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

/// Loads the phase file without filtering its optional profile field.
/// Intentionally open: a plug-in may replace this hook port.
pub trait PhaseFiles {
    fn load(&self, path: &str) -> Result<PhaseFile, Refusal>;
}
