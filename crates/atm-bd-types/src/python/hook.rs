//! Python classes for the task-hook surface: refusals, beads, phase files, guarded writes, the ATM wire.
//!
//! Every method delegates to the contract type it wraps; each class carries its stub text beside it.
use pyo3::exceptions::PyTypeError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use pyo3::IntoPyObjectExt;

use super::conv::conv_wrapper;
use super::either;
use super::enums::{PyErrorId, PyHook, PyPatchKind, PyStage, PyStatus, PyTemplate};
use super::records::PyMerged;
use crate::plugin::{
    Bead, BeadId, BeadPatch, BranchName, CloseVars, Ctx, ErrorId, Evidence, Finding, HookAction,
    HookReply, HookRequest, Layer, PhaseFile, QaFail, QaPass, Refusal, Stack, Template,
    TemplateFile,
};

conv_wrapper! {
    Refusal => PyRefusal as "Refusal",
    Layer => PyLayer as "Layer",
    Stack => PyStack as "Stack",
    Finding => PyFinding as "Finding",
    Bead => PyBead as "Bead",
    PhaseFile => PyPhaseFile as "PhaseFile",
}

/// A typed refusal: an `ErrorId` and the named values its fix text fills.
#[pyclass(eq, frozen, from_py_object, name = "Refusal", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyRefusal(pub(crate) Refusal);

#[pyclass(
    eq,
    frozen,
    from_py_object,
    name = "ReadFailure",
    module = "atm_bd_types"
)]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyReadFailure(pub(crate) crate::hook::ReadFailure);

pub(crate) const READ_FAILURE_STUB: &str = r#"@typing.final
class ReadFailure:
    @staticmethod
    def bead(bead_id: str, refusal: Refusal) -> ReadFailure: ...
    @staticmethod
    def phase_file(path: str, refusal: Refusal) -> ReadFailure: ...
    @staticmethod
    def parent_cycle(bead_id: str) -> ReadFailure: ...
    @property
    def refusal(self) -> Refusal: ...
"#;

#[pymethods]
impl PyReadFailure {
    #[staticmethod]
    fn bead(bead_id: String, refusal: PyRefusal) -> Self {
        Self(crate::hook::ReadFailure::Bead {
            bead_id,
            refusal: refusal.0.clone(),
        })
    }
    #[staticmethod]
    fn phase_file(path: String, refusal: PyRefusal) -> Self {
        Self(crate::hook::ReadFailure::PhaseFile {
            path,
            refusal: refusal.0.clone(),
        })
    }
    #[staticmethod]
    fn parent_cycle(bead_id: String) -> Self {
        Self(crate::hook::ReadFailure::ParentCycle { bead_id })
    }
    #[getter]
    fn refusal(&self) -> PyRefusal {
        PyRefusal(self.0.refusal())
    }
}

#[pyclass(
    eq,
    frozen,
    from_py_object,
    name = "OwnershipDecision",
    module = "atm_bd_types"
)]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyOwnershipDecision(pub(crate) crate::hook::OwnershipDecision);

pub(crate) const OWNERSHIP_DECISION_STUB: &str = r#"@typing.final
class OwnershipDecision:
    @property
    def owned(self) -> bool: ...
    @property
    def not_applicable(self) -> bool: ...
    @property
    def chain_required(self) -> bool: ...
    @property
    def failure(self) -> ReadFailure | None: ...
"#;

#[pymethods]
impl PyOwnershipDecision {
    #[getter]
    fn owned(&self) -> bool {
        matches!(self.0, crate::hook::OwnershipDecision::Owned)
    }
    #[getter]
    fn not_applicable(&self) -> bool {
        matches!(self.0, crate::hook::OwnershipDecision::NotApplicable)
    }
    #[getter]
    fn chain_required(&self) -> bool {
        matches!(self.0, crate::hook::OwnershipDecision::ChainRequired)
    }
    #[getter]
    fn failure(&self) -> Option<PyReadFailure> {
        match &self.0 {
            crate::hook::OwnershipDecision::Refused(failure) => {
                Some(PyReadFailure(failure.clone()))
            }
            _ => None,
        }
    }
}

pub(crate) const REFUSAL_STUB: &str = "@typing.final
class Refusal:
    def __new__(cls, id: ErrorId, **context: str | list[str]) -> Refusal: ...
    @property
    def id(self) -> ErrorId: ...
";

fn ctx(key: &str, value: &Bound<'_, PyAny>) -> PyResult<Ctx> {
    if let Ok(one) = value.extract::<String>() {
        return Ok(Ctx::One(one));
    }
    value.extract::<Vec<String>>().map(Ctx::Many).map_err(|_| {
        PyTypeError::new_err(format!("Refusal context {key:?} must be str or list[str]"))
    })
}

#[pymethods]
impl PyRefusal {
    #[new]
    #[pyo3(signature = (id, **context))]
    fn new(id: PyErrorId, context: Option<&Bound<'_, PyDict>>) -> PyResult<Self> {
        let mut refusal = Refusal::new(id.into());
        for (key, value) in context.into_iter().flat_map(|c| c.iter()) {
            let key: String = key.extract()?;
            let value = ctx(&key, &value)?;
            refusal = refusal.with(&key, value);
        }
        Ok(PyRefusal(refusal))
    }

    #[getter]
    fn id(&self) -> PyErrorId {
        self.0.id.into()
    }

    fn __repr__(&self) -> String {
        format!("Refusal({})", self.0.message(None))
    }
}

/// One stack ledger layer.
#[pyclass(eq, frozen, from_py_object, name = "Layer", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyLayer(pub(crate) Layer);

pub(crate) const LAYER_STUB: &str = "@typing.final
class Layer:
    @property
    def branch(self) -> str | None: ...
    @property
    def head(self) -> Sha: ...
    @property
    def pr(self) -> int: ...
    @property
    def base(self) -> str | None: ...
";

#[pymethods]
impl PyLayer {
    #[getter]
    fn branch(&self) -> Option<&str> {
        self.0.branch.as_ref().map(BranchName::as_str)
    }
    #[getter]
    fn head(&self) -> &str {
        self.0.head.as_str()
    }
    #[getter]
    fn pr(&self) -> u64 {
        self.0.pr
    }
    #[getter]
    fn base(&self) -> Option<&str> {
        self.0.base.as_ref().map(BranchName::as_str)
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// The stage:stack bead's ledger.
#[pyclass(eq, frozen, from_py_object, name = "Stack", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyStack(pub(crate) Stack);

pub(crate) const STACK_STUB: &str = "@typing.final
class Stack:
    @property
    def layers(self) -> list[Layer]: ...
";

#[pymethods]
impl PyStack {
    #[getter]
    fn layers(&self) -> Vec<PyLayer> {
        self.0.layers.iter().cloned().map(PyLayer).collect()
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// One QA finding.
#[pyclass(eq, frozen, from_py_object, name = "Finding", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyFinding(pub(crate) Finding);

pub(crate) const FINDING_STUB: &str = "@typing.final
class Finding:
    @property
    def id(self) -> str: ...
    @property
    def blocking(self) -> bool: ...
";

#[pymethods]
impl PyFinding {
    #[getter]
    fn id(&self) -> &str {
        self.0.id.as_str()
    }
    #[getter]
    fn blocking(&self) -> bool {
        self.0.blocking
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// A QA PASS verdict.
#[pyclass(eq, frozen, from_py_object, name = "QaPass", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyQaPass(pub(crate) QaPass);

pub(crate) const QA_PASS_STUB: &str = "@typing.final
class QaPass:
    @property
    def sha(self) -> str: ...
";

#[pymethods]
impl PyQaPass {
    #[getter]
    fn sha(&self) -> &str {
        self.0.sha.as_str()
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// A QA FINDINGS verdict.
#[pyclass(eq, frozen, from_py_object, name = "QaFail", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyQaFail(pub(crate) QaFail);

pub(crate) const QA_FAIL_STUB: &str = "@typing.final
class QaFail:
    @property
    def sha(self) -> str: ...
    @property
    def findings(self) -> list[Finding]: ...
";

#[pymethods]
impl PyQaFail {
    #[getter]
    fn sha(&self) -> &str {
        self.0.sha.as_str()
    }
    #[getter]
    fn findings(&self) -> Vec<PyFinding> {
        self.0.findings.iter().cloned().map(PyFinding).collect()
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// A bead as the hooks read it.
#[pyclass(eq, frozen, from_py_object, name = "Bead", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyBead(pub(crate) Bead);

pub(crate) const BEAD_STUB: &str = r#"@typing.final
class Bead:
    @property
    def id(self) -> str: ...
    @property
    def parent_id(self) -> str | None: ...
    @property
    def status(self) -> Status: ...
    @property
    def stage(self) -> Stage: ...
    @property
    def assignee(self) -> str | None: ...
    @property
    def open_blockers(self) -> list[str]: ...
    @property
    def branch(self) -> str | None: ...
    @property
    def stack_bead(self) -> str | None: ...
    @property
    def sprint(self) -> str | None: ...
    @property
    def phase(self) -> str | None: ...
    @property
    def checked_bead(self) -> str | None: ...
    def blocks(self, bead_id: str | None) -> bool: ...
    def layer_for(self, branch: str | None) -> Layer | None:
        r"""On a stack bead: its ledger layer for `branch`."""
"#;

#[pymethods]
impl PyBead {
    #[getter]
    fn id(&self) -> &str {
        self.0.id.as_str()
    }
    #[getter]
    fn parent_id(&self) -> Option<&str> {
        self.0.parent_id.as_ref().map(BeadId::as_str)
    }
    #[getter]
    fn status(&self) -> PyStatus {
        self.0.status.into()
    }
    #[getter]
    fn stage(&self) -> PyStage {
        self.0.stage.into()
    }
    #[getter]
    fn assignee(&self) -> Option<&str> {
        self.0.assignee.as_deref()
    }
    #[getter]
    fn open_blockers(&self) -> Vec<String> {
        self.0
            .open_blockers
            .iter()
            .map(ToString::to_string)
            .collect()
    }
    #[getter]
    fn branch(&self) -> Option<&str> {
        self.0.branch.as_ref().map(BranchName::as_str)
    }
    #[getter]
    fn stack_bead(&self) -> Option<&str> {
        self.0.stack_bead.as_ref().map(BeadId::as_str)
    }
    #[getter]
    fn sprint(&self) -> Option<&str> {
        self.0.sprint.as_deref()
    }
    #[getter]
    fn phase(&self) -> Option<&str> {
        self.0.phase.as_deref()
    }
    #[getter]
    fn checked_bead(&self) -> Option<&str> {
        self.0.checked_bead.as_ref().map(BeadId::as_str)
    }
    fn blocks(&self, bead_id: Option<&str>) -> bool {
        bead_id
            .and_then(BeadId::new)
            .is_some_and(|bead_id| self.0.blocks(Some(&bead_id)))
    }
    fn layer_for(&self, branch: Option<&str>) -> Option<PyLayer> {
        let branch = BranchName::new(branch?)?;
        self.0.layer_for(&branch).cloned().map(PyLayer)
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// A loaded `.atm-bd/phase-<x>.toml`.
#[pyclass(
    eq,
    frozen,
    from_py_object,
    name = "PhaseFile",
    module = "atm_bd_types"
)]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyPhaseFile(pub(crate) PhaseFile);

pub(crate) const PHASE_FILE_STUB: &str = r#"@typing.final
class PhaseFile:
    @property
    def profile(self) -> str | None: ...
    @property
    def lead(self) -> str: ...
    def template(self, which: Template) -> str: ...
    def key(self, name: str) -> str | None:
        r"""Another top-level string key: root, integration_branch, keys a policy param names."""
"#;

pub(crate) const OWNERSHIP_FUNCTION_STUB: &str = "def decide_ownership(parent_chain: list[str] | None, phase_path: str, profile: str | None, root: str | None, declared_profiles: list[str], task_id: str, failure: ReadFailure | None = None) -> OwnershipDecision: ...\n";

#[pymethods]
impl PyPhaseFile {
    #[getter]
    fn profile(&self) -> Option<&str> {
        self.0.profile.as_deref()
    }
    #[getter]
    fn lead(&self) -> &str {
        &self.0.lead
    }
    /// The template path; close resolves it within this phase file.
    fn template(&self, which: PyTemplate) -> String {
        self.0.template(Template::from(which)).path.clone()
    }
    fn key(&self, name: &str) -> Option<&str> {
        self.0.key(name)
    }
    fn __repr__(&self) -> String {
        format!(
            "PhaseFile(profile={:?}, lead={:?})",
            self.0.profile, self.0.lead
        )
    }
}

/// One guarded bead write.
#[pyclass(
    eq,
    frozen,
    from_py_object,
    name = "BeadPatch",
    module = "atm_bd_types"
)]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyBeadPatch(pub(crate) BeadPatch);

pub(crate) const BEAD_PATCH_STUB: &str = r#"@typing.final
class BeadPatch:
    r"""One guarded write: applied only if status and assignee still equal the snapshot's, else BEAD_RACED."""
    @staticmethod
    def assign(snapshot: Bead, agent: str) -> BeadPatch: ...
    @staticmethod
    def start(snapshot: Bead) -> BeadPatch: ...
    @staticmethod
    def reopen(snapshot: Bead) -> BeadPatch: ...
    @staticmethod
    def close(snapshot: Bead, evidence: Layer | QaPass | QaFail | Merged) -> BeadPatch: ...
    @property
    def kind(self) -> PatchKind: ...
    @property
    def bead_id(self) -> str: ...
    @property
    def expected_status(self) -> Status: ...
    @property
    def expected_assignee(self) -> str | None: ...
    @property
    def agent(self) -> str | None: ...
    @property
    def evidence(self) -> Layer | QaPass | QaFail | Merged | None: ...
"#;

/// `Layer | QaPass | QaFail` as `Evidence`; `None` for any other value.
fn evidence(value: &Bound<'_, PyAny>) -> Option<Evidence> {
    if let Ok(merged) = value.extract::<PyMerged>() {
        return Some(Evidence::Merged(merged.0));
    }
    if let Ok(layer) = value.extract::<PyLayer>() {
        return Some(Evidence::Layer(layer.0));
    }
    if let Ok(pass) = value.extract::<PyQaPass>() {
        return Some(Evidence::QaPass(pass.0));
    }
    value
        .extract::<PyQaFail>()
        .ok()
        .map(|fail| Evidence::QaFail(fail.0))
}

#[pymethods]
impl PyBeadPatch {
    #[staticmethod]
    fn assign(snapshot: PyRef<'_, PyBead>, agent: &str) -> Self {
        PyBeadPatch(BeadPatch::assign(&snapshot.0, agent))
    }
    #[staticmethod]
    fn start(snapshot: PyRef<'_, PyBead>) -> Self {
        PyBeadPatch(BeadPatch::start(&snapshot.0))
    }
    #[staticmethod]
    fn reopen(snapshot: PyRef<'_, PyBead>) -> Self {
        PyBeadPatch(BeadPatch::reopen(&snapshot.0))
    }
    #[staticmethod]
    fn close(snapshot: PyRef<'_, PyBead>, evidence: &Bound<'_, PyAny>) -> PyResult<Self> {
        let evidence = self::evidence(evidence).ok_or_else(|| {
            PyTypeError::new_err("BeadPatch.close evidence must be Layer, QaPass or QaFail")
        })?;
        Ok(PyBeadPatch(BeadPatch::close(&snapshot.0, evidence)))
    }
    #[getter]
    fn kind(&self) -> PyPatchKind {
        self.0.kind().into()
    }
    #[getter]
    fn bead_id(&self) -> &str {
        self.0.snapshot().bead_id.as_str()
    }
    #[getter]
    fn expected_status(&self) -> PyStatus {
        self.0.snapshot().status.into()
    }
    #[getter]
    fn expected_assignee(&self) -> Option<&str> {
        self.0.snapshot().assignee.as_deref()
    }
    #[getter]
    fn agent(&self) -> Option<&str> {
        match &self.0 {
            BeadPatch::Assign { agent, .. } => Some(agent),
            _ => None,
        }
    }
    #[getter]
    fn evidence<'py>(&self, py: Python<'py>) -> PyResult<Option<Bound<'py, PyAny>>> {
        let BeadPatch::Close { evidence, .. } = &self.0 else {
            return Ok(None);
        };
        let value = match evidence {
            Evidence::Layer(value) => PyLayer(value.clone()).into_bound_py_any(py)?,
            Evidence::QaPass(value) => PyQaPass(value.clone()).into_bound_py_any(py)?,
            Evidence::QaFail(value) => PyQaFail(value.clone()).into_bound_py_any(py)?,
            Evidence::Merged(value) => PyMerged(value.clone()).into_bound_py_any(py)?,
        };
        Ok(Some(value))
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// ATM's task-hook request.
#[pyclass(frozen, name = "HookRequest", module = "atm_bd_types")]
#[derive(Clone, Debug)]
pub(crate) struct PyHookRequest(pub(crate) HookRequest);

pub(crate) const HOOK_REQUEST_STUB: &str = "@typing.final
class HookRequest:
    @staticmethod
    def parse(stdin: str) -> HookRequest | Refusal: ...
    def is_phase_task(self) -> bool: ...
    @property
    def phase(self) -> str: ...
    @property
    def phase_config_path(self) -> str: ...
    @property
    def caller(self) -> str: ...
    @property
    def task_id(self) -> str: ...
    @property
    def assignee(self) -> str | None: ...
    @property
    def close_report(self) -> str | None: ...
    @property
    def close_reason(self) -> str | None: ...
    def qa_pass(self) -> QaPass | Refusal: ...
    def qa_findings(self) -> QaFail | Refusal: ...
    def merged(self) -> Merged | Refusal: ...
";

#[pymethods]
impl PyHookRequest {
    /// Parse an independent request.
    #[staticmethod]
    fn parse<'py>(py: Python<'py>, stdin: &str) -> PyResult<Bound<'py, PyAny>> {
        either(py, HookRequest::parse(stdin).map(PyHookRequest))
    }
    fn is_phase_task(&self) -> bool {
        self.0.is_phase_task()
    }
    #[getter]
    fn phase(&self) -> &str {
        self.0.phase()
    }
    #[getter]
    fn phase_config_path(&self) -> String {
        self.0.phase_config_path()
    }
    #[getter]
    fn caller(&self) -> &str {
        self.0.caller()
    }
    #[getter]
    fn task_id(&self) -> &str {
        self.0.task_id()
    }
    #[getter]
    fn assignee(&self) -> Option<&str> {
        self.0.assignee()
    }
    #[getter]
    fn close_report(&self) -> Option<&str> {
        self.0.close_report()
    }
    #[getter]
    fn close_reason(&self) -> Option<&str> {
        self.0.close_reason()
    }
    fn qa_pass<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        either(py, self.0.qa_pass().map(PyQaPass))
    }
    fn qa_findings<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        either(py, self.0.qa_findings().map(PyQaFail))
    }
    fn merged<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        either(py, self.0.merged().map(PyMerged))
    }
    fn __repr__(&self) -> String {
        format!(
            "HookRequest(hook={:?}, phase={:?}, task_id={:?})",
            self.0.hook(),
            self.0.phase(),
            self.0.task_id()
        )
    }
}

/// One `atm-action` close, or the refusal that it could not be built.
#[pyclass(frozen, from_py_object, name = "HookAction", module = "atm_bd_types")]
#[derive(Clone, Debug)]
pub(crate) struct PyHookAction(pub(crate) Result<HookAction, Refusal>);

pub(crate) const HOOK_ACTION_STUB: &str = r#"@typing.final
class HookAction:
    @staticmethod
    def close(request: HookRequest, phase: PhaseFile, template: str, vars: Layer | QaPass | QaFail | Merged | str) -> HookAction:
        r"""atm task close --template <template> --vars <vars>; str is the give-back reason."""
"#;

fn invalid(field: &str) -> Refusal {
    Refusal::new(ErrorId::RequestInvalid).with("field", Ctx::One(field.to_owned()))
}

#[pymethods]
impl PyHookAction {
    /// Build a close action using only the supplied request and phase template.
    #[staticmethod]
    fn close(
        request: PyRef<'_, PyHookRequest>,
        phase: PyRef<'_, PyPhaseFile>,
        template: &str,
        vars: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        let vars = match vars.extract::<String>() {
            Ok(reason) => CloseVars::Reason { reason },
            Err(_) => evidence(vars).map(|e| CloseVars::from(&e)).ok_or_else(|| {
                PyTypeError::new_err("HookAction.close vars must be Layer, QaPass, QaFail or str")
            })?,
        };
        let action = phase
            .0
            .templates
            .iter()
            .find(|file| file.path == template)
            .ok_or_else(|| invalid("template"))
            .and_then(|file| HookAction::close(&request.0, file, vars));
        Ok(PyHookAction(action))
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

/// The hook's reply to ATM.
#[pyclass(frozen, name = "HookReply", module = "atm_bd_types")]
#[derive(Clone, Debug)]
pub(crate) struct PyHookReply(pub(crate) HookReply);

pub(crate) const HOOK_REPLY_STUB: &str = "@typing.final
class HookReply:
    @staticmethod
    def not_applicable() -> HookReply: ...
    @staticmethod
    def pass_through() -> HookReply: ...
    @staticmethod
    def refused(refusal: Refusal) -> HookReply: ...
    @staticmethod
    def handled(actions: list[HookAction]) -> HookReply: ...
    def to_json(self, hook: Hook | None) -> str: ...
";

#[pymethods]
impl PyHookReply {
    #[staticmethod]
    fn not_applicable() -> Self {
        PyHookReply(HookReply::not_applicable())
    }
    #[staticmethod]
    fn pass_through() -> Self {
        PyHookReply(HookReply::pass_through())
    }
    #[staticmethod]
    fn refused(refusal: PyRefusal) -> Self {
        PyHookReply(HookReply::refused(refusal.0))
    }
    /// `HookReply::handled`; an action that could not be built refuses the whole reply with its refusal.
    #[staticmethod]
    fn handled(actions: Vec<PyHookAction>) -> Self {
        match actions
            .into_iter()
            .map(|a| a.0)
            .collect::<Result<Vec<_>, _>>()
        {
            Ok(actions) => PyHookReply(HookReply::handled(actions)),
            Err(refusal) => PyHookReply(HookReply::refused(refusal)),
        }
    }
    /// Serialize with the explicitly selected hook fix table.
    fn to_json(&self, hook: Option<PyHook>) -> String {
        self.0.to_json(hook.map(Into::into))
    }
    fn __repr__(&self) -> String {
        format!("{:?}", self.0)
    }
}

pub(crate) const PHASE_FILES_CLI_STUB: &str = "@typing.final
class PhaseFilesCli(PhaseFiles):
    def __new__(cls) -> PhaseFilesCli: ...
    def load(self, path: str) -> PhaseFile | Refusal: ...
";

pub(crate) const CACHE_STORE_STUB: &str = r#"@typing.final
class CacheStore(BeadStore):
    r"""The beads-cache adapter the hooks' entry points construct; the framework's BeadsCache port."""
    def __init__(self, store: typing.Any) -> None: ...
    @staticmethod
    def for_phase(phase: str) -> CacheStore | Refusal: ...
    def refresh(self, bead_ids: builtins.list[str | None]) -> Refusal | None: ...
    def show(self, bead_id: str | None) -> Bead | Refusal: ...
    def target_layer(self, checked_bead: Bead) -> Layer | Refusal: ...
    def update(self, patch: BeadPatch, actor: str) -> Refusal | None: ...
    def list(self, phase: str) -> builtins.list[Bead] | Refusal: ...
    def ready(self, phase: str) -> builtins.list[Bead] | Refusal: ...
"#;

/// The framework's read-only view of a stack bead's ledger.
#[pyfunction]
pub(crate) fn stack_of(bead: PyRef<'_, PyBead>) -> Option<PyStack> {
    bead.0.stack.clone().map(PyStack)
}

/// Pure shared ownership policy over already-read parent ids and phase fields.
#[pyfunction]
#[pyo3(signature = (parent_chain, phase_path, profile, root, declared_profiles, task_id, failure=None))]
pub(crate) fn decide_ownership(
    parent_chain: Option<Vec<String>>,
    phase_path: String,
    profile: Option<String>,
    root: Option<String>,
    declared_profiles: Vec<String>,
    task_id: String,
    failure: Option<PyReadFailure>,
) -> PyOwnershipDecision {
    let phase = crate::hook::PhaseOwnership {
        path: phase_path,
        profile,
        root,
    };
    let declared = declared_profiles
        .iter()
        .map(String::as_str)
        .collect::<Vec<_>>();
    let chain = match (parent_chain.as_deref(), failure) {
        (Some(chain), _) => Some(Ok(chain)),
        (None, Some(failure)) => Some(Err(failure.0)),
        (None, None) => None,
    };
    PyOwnershipDecision(crate::hook::decide_ownership(
        chain,
        Ok(&phase),
        &declared,
        &task_id,
    ))
}

/// Encode typed close evidence at the framework's journal boundary.
#[pyfunction]
pub(crate) fn encode_evidence(evidence: &Bound<'_, PyAny>) -> PyResult<String> {
    let evidence = self::evidence(evidence)
        .ok_or_else(|| PyTypeError::new_err("evidence must be Layer, QaPass, QaFail or Merged"))?;
    Ok(crate::framework::encode_evidence(&evidence))
}

/// Framework-only constructors for ledger snapshots.
#[pyfunction]
pub(crate) fn _layer(
    branch: String,
    head: &str,
    pr: u64,
    base: Option<String>,
) -> PyResult<PyLayer> {
    let head = crate::plugin::Sha::parse(head)
        .ok_or_else(|| PyTypeError::new_err("invalid layer head"))?;
    Ok(PyLayer(Layer {
        branch: optional_non_empty(
            (!branch.is_empty()).then_some(branch),
            BranchName::new,
            "empty layer branch",
        )?,
        head,
        pr,
        base: optional_non_empty(base, BranchName::new, "empty layer base")?,
    }))
}

fn non_empty_string(value: String) -> Option<String> {
    (!value.is_empty()).then_some(value)
}

fn optional_non_empty<T>(
    value: Option<String>,
    wrap: fn(String) -> Option<T>,
    error: &'static str,
) -> PyResult<Option<T>> {
    value
        .map(|value| wrap(value).ok_or_else(|| PyTypeError::new_err(error)))
        .transpose()
}

#[pyfunction]
pub(crate) fn _stack(layers: Vec<PyLayer>) -> PyStack {
    PyStack(Stack {
        layers: layers.into_iter().map(|layer| layer.0).collect(),
    })
}

/// Framework-side constructor for a `PhaseFile` (not on the plug-in surface): templates in `Template` order.
#[pyfunction]
#[pyo3(name = "_phase_file", signature = (profile, lead, templates, keys))]
pub(crate) fn phase_file(
    profile: Option<String>,
    lead: String,
    templates: [(String, String, Vec<u8>); 5],
    keys: Vec<(String, String)>,
) -> PyPhaseFile {
    let templates = templates.map(|(path, root, bytes)| TemplateFile { path, root, bytes });
    PyPhaseFile(PhaseFile {
        profile,
        lead,
        templates,
        keys,
    })
}

/// Framework-side constructor for a `Bead` (not on the plug-in surface).
///
/// `fields` sets the rest by name: `open_blockers` and `blocks_ids` take `list[str]`; `branch`, `stack_bead`,
/// `sprint`, `phase`, `checked_bead` take `str | None`; `stack` takes `Stack | None`.
#[pyfunction]
#[pyo3(name = "_bead", signature = (id, status, stage, assignee=None, **fields))]
pub(crate) fn bead(
    id: String,
    status: PyStatus,
    stage: PyStage,
    assignee: Option<String>,
    fields: Option<&Bound<'_, PyDict>>,
) -> PyResult<PyBead> {
    let id = BeadId::new(id).ok_or_else(|| PyTypeError::new_err("empty bead id"))?;
    let mut bead = Bead {
        id,
        parent_id: None,
        status: status.into(),
        stage: stage.into(),
        assignee,
        open_blockers: Vec::new(),
        blocks_ids: Vec::new(),
        branch: None,
        stack_bead: None,
        sprint: None,
        phase: None,
        checked_bead: None,
        stack: None,
    };
    for (key, value) in fields.into_iter().flat_map(|f| f.iter()) {
        match key.extract::<String>()?.as_str() {
            "open_blockers" => {
                bead.open_blockers = value
                    .extract::<Vec<String>>()?
                    .into_iter()
                    .map(BeadId::new)
                    .collect::<Option<Vec<_>>>()
                    .ok_or_else(|| PyTypeError::new_err("empty blocker bead id"))?;
            }
            "parent_id" => {
                bead.parent_id =
                    optional_non_empty(value.extract()?, BeadId::new, "empty parent bead id")?
            }
            "blocks_ids" => {
                bead.blocks_ids = value
                    .extract::<Vec<String>>()?
                    .into_iter()
                    .map(BeadId::new)
                    .collect::<Option<Vec<_>>>()
                    .ok_or_else(|| PyTypeError::new_err("empty blocked bead id"))?;
            }
            "branch" => {
                bead.branch = optional_non_empty(value.extract()?, BranchName::new, "empty branch")?
            }
            "stack_bead" => {
                bead.stack_bead =
                    optional_non_empty(value.extract()?, BeadId::new, "empty stack bead id")?
            }
            "sprint" => {
                bead.sprint =
                    optional_non_empty(value.extract()?, non_empty_string, "empty sprint id")?
            }
            "phase" => {
                bead.phase =
                    optional_non_empty(value.extract()?, non_empty_string, "empty phase id")?
            }
            "checked_bead" => {
                bead.checked_bead =
                    optional_non_empty(value.extract()?, BeadId::new, "empty checked bead id")?
            }
            "stack" => bead.stack = value.extract::<Option<PyStack>>()?.map(|s| s.0),
            other => {
                return Err(PyTypeError::new_err(format!(
                    "_bead() got an unexpected field {other:?}"
                )))
            }
        }
    }
    Ok(PyBead(bead))
}
