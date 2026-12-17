//! Python classes for the task-hook surface: refusals, beads, phase files, guarded writes, the ATM wire.
//!
//! Every method delegates to the contract type it wraps; each class carries its stub text beside it.
use pyo3::exceptions::PyTypeError;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use pyo3::IntoPyObjectExt;

use super::conv::conv_wrapper;
use super::either;
use super::enums::{PyErrorId, PyHook, PyOutcome, PyPatchKind, PyStatus, PyTemplate};
use super::records::{PyBead, PyLayer, PyMerged, PyQaFail, PyQaPass, PyStack};
use crate::plugin::{
    BeadPatch, CloseVars, Ctx, ErrorId, Evidence, FixEvidence, HookAction, HookReply, HookRequest,
    PhaseFile, Refusal, Template, TemplateFile,
};
use crate::wire::invalid;

conv_wrapper! {
    Refusal => PyRefusal as "Refusal",
    PhaseFile => PyPhaseFile as "PhaseFile",
}

/// A typed refusal: an `ErrorId` and the named values its fix text fills.
#[pyclass(eq, frozen, from_py_object, name = "Refusal", module = "atm_bd_types")]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyRefusal(pub(crate) Refusal);

pub(crate) const REFUSAL_STUB: &str = "@typing.final
class Refusal:
    def __new__(cls, id: ErrorId, **context: str | list[str]) -> Refusal: ...
    @property
    def id(self) -> ErrorId: ...
    def message(self, hook: Hook | None = None) -> str: ...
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

    #[pyo3(signature = (hook=None))]
    fn message(&self, hook: Option<PyHook>) -> String {
        self.0.message(hook.map(Into::into))
    }

    fn __repr__(&self) -> String {
        format!("Refusal({})", self.0.message(None))
    }
}

/// Evidence that a dev or fix bead's issue is fixed or could not be reproduced.
#[pyclass(
    eq,
    frozen,
    from_py_object,
    name = "FixEvidence",
    module = "atm_bd_types"
)]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyFixEvidence(pub(crate) FixEvidence);

pub(crate) const FIX_EVIDENCE_STUB: &str = "@typing.final
class FixEvidence:
    @property
    def sha(self) -> str | None: ...
    @property
    def not_reproducible(self) -> str | None: ...
";

#[pymethods]
impl PyFixEvidence {
    #[getter]
    fn sha(&self) -> Option<&str> {
        match &self.0 {
            FixEvidence::Fixed(sha) => Some(sha.as_str()),
            FixEvidence::NotReproducible(_) => None,
        }
    }
    #[getter]
    fn not_reproducible(&self) -> Option<&str> {
        match &self.0 {
            FixEvidence::Fixed(_) => None,
            FixEvidence::NotReproducible(text) => Some(text),
        }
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
    def profile(self) -> str: ...
    @property
    def phase_lead(self) -> str: ...
    def template(self, which: Template) -> str: ...
    def key(self, name: str) -> str | None:
        r"""Another top-level string key: root, integration_branch, keys a policy param names."""
"#;

#[pymethods]
impl PyPhaseFile {
    #[getter]
    fn profile(&self) -> &str {
        &self.0.profile
    }
    #[getter]
    fn phase_lead(&self) -> &str {
        &self.0.phase_lead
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
            "PhaseFile(profile={:?}, phase_lead={:?})",
            self.0.profile, self.0.phase_lead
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
    @property
    def hook(self) -> str: ...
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
    def team(self) -> str: ...
    @property
    def caller_team(self) -> str: ...
    @property
    def assignee(self) -> str | None: ...
    @property
    def assignee_team(self) -> str | None: ...
    @property
    def outcome(self) -> Outcome | None: ...
    def template_type(self) -> str | None: ...
    def template_vars(self) -> dict[str, object] | None: ...
    @property
    def close_report(self) -> str | None: ...
    @property
    def close_reason(self) -> str | None: ...
    def qa_pass(self) -> QaPass | Refusal: ...
    def qa_findings(self) -> QaFail | Refusal: ...
    def fix_evidence(self) -> FixEvidence | Refusal: ...
    def merged(self) -> Merged | Refusal: ...
";

#[pymethods]
impl PyHookRequest {
    /// Parse an independent request.
    #[staticmethod]
    fn parse<'py>(py: Python<'py>, stdin: &str) -> PyResult<Bound<'py, PyAny>> {
        either(py, HookRequest::parse(stdin).map(PyHookRequest))
    }
    #[getter]
    fn hook(&self) -> &'static str {
        self.0.hook().as_str()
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
    fn team(&self) -> &str {
        self.0.team()
    }
    #[getter]
    fn caller_team(&self) -> &str {
        self.0.caller_team()
    }
    #[getter]
    fn assignee(&self) -> Option<&str> {
        self.0.assignee()
    }
    #[getter]
    fn assignee_team(&self) -> Option<&str> {
        self.0.assignee_team()
    }
    #[getter]
    fn outcome(&self) -> Option<PyOutcome> {
        self.0.outcome().map(Into::into)
    }
    fn template_type(&self) -> Option<String> {
        self.0.template_type()
    }
    fn template_vars<'py>(&self, py: Python<'py>) -> PyResult<Option<Py<PyAny>>> {
        Ok(self
            .0
            .template_vars()
            .map(|vars| pythonize::pythonize(py, &vars).map(Bound::unbind))
            .transpose()?)
    }
    #[getter]
    fn close_report(&self) -> Option<&str> {
        self.0.inline()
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
    fn fix_evidence<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        either(py, self.0.fix_evidence().map(PyFixEvidence))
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

/// One `atm-action` close or cron trigger, or the refusal that it could not be built.
#[pyclass(frozen, from_py_object, name = "HookAction", module = "atm_bd_types")]
#[derive(Clone, Debug)]
pub(crate) struct PyHookAction(pub(crate) Result<HookAction, Refusal>);

pub(crate) const HOOK_ACTION_STUB: &str = r#"@typing.final
class HookAction:
    @staticmethod
    def close(request: HookRequest, phase: PhaseFile, template: str, vars: Layer | QaPass | QaFail | Merged | str, warning: str | None = None) -> HookAction:
        r"""atm task close --template <template> --vars <vars>; str is the give-back reason."""
    @staticmethod
    def close_original(request: HookRequest) -> HookAction: ...
    @staticmethod
    def cron_trigger(phase: str) -> HookAction: ...
"#;

#[pymethods]
impl PyHookAction {
    /// Build a close action using only the supplied request and phase template.
    #[staticmethod]
    #[pyo3(signature = (request, phase, template, vars, warning=None))]
    fn close(
        request: PyRef<'_, PyHookRequest>,
        phase: PyRef<'_, PyPhaseFile>,
        template: &str,
        vars: &Bound<'_, PyAny>,
        warning: Option<&str>,
    ) -> PyResult<Self> {
        let vars = match vars.extract::<String>() {
            Ok(reason) => CloseVars::Reason { reason },
            Err(_) => evidence(vars).map(|e| CloseVars::from(&e)).ok_or_else(|| {
                PyTypeError::new_err("HookAction.close vars must be Layer, QaPass, QaFail or str")
            })?,
        };
        if template.is_empty() {
            return Ok(PyHookAction(Err(unlisted_template(&phase.0.profile))));
        }
        let action = phase
            .0
            .templates
            .iter()
            .find(|file| file.path == template)
            .ok_or_else(|| invalid("template"))
            .and_then(|file| HookAction::close(&request.0, file, vars, warning.map(str::to_owned)));
        Ok(PyHookAction(action))
    }
    /// Reissue the original task close so ATM can validate it before cron.trigger.
    #[staticmethod]
    fn close_original(request: PyRef<'_, PyHookRequest>) -> Self {
        PyHookAction(HookAction::close_original(&request.0))
    }
    /// Build the zero-delay trigger for a registered phase cron.
    #[staticmethod]
    fn cron_trigger(phase: &str) -> Self {
        PyHookAction(Ok(HookAction::cron_trigger(phase)))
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
        PyHookReply(HookReply::NotApplicable)
    }
    #[staticmethod]
    fn pass_through() -> Self {
        PyHookReply(HookReply::PassThrough)
    }
    #[staticmethod]
    fn refused(refusal: PyRefusal) -> Self {
        PyHookReply(HookReply::Refused(refusal.0))
    }
    /// `HookReply::handled`; an action that could not be built refuses the whole reply with its refusal.
    #[staticmethod]
    fn handled(actions: Vec<PyHookAction>) -> Self {
        match actions
            .into_iter()
            .map(|a| a.0)
            .collect::<Result<Vec<_>, _>>()
        {
            Ok(actions) => PyHookReply(HookReply::Handled(actions)),
            Err(refusal) => PyHookReply(HookReply::Refused(refusal)),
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

/// The framework's read-only view of a stack bead's ledger.
#[pyfunction]
pub(crate) fn stack_of(bead: PyRef<'_, PyBead>) -> Option<PyStack> {
    bead.0.stack.clone().map(PyStack)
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
    PyLayer::from_values(
        (!branch.is_empty()).then_some(branch),
        head.to_owned(),
        pr,
        base,
    )
}

/// The refusal for a close that asks for a template the profile's `profile.toml` does not list (an empty slot).
fn unlisted_template(profile: &str) -> Refusal {
    let reason = "profile.toml lists no template for this close; add it under [templates], run atm-bd install, then retry";
    Refusal::new(ErrorId::PhaseUnreadable)
        .with("profile", Ctx::One(profile.to_owned()))
        .with("reason", Ctx::One(reason.to_owned()))
}

/// Framework-side constructor for a `PhaseFile` (not on the plug-in surface): templates in `Template` order.
#[pyfunction]
#[pyo3(name = "_phase_file", signature = (profile, phase_lead, templates, keys))]
pub(crate) fn phase_file(
    profile: String,
    phase_lead: String,
    templates: [(String, String, Vec<u8>); 5],
    keys: Vec<(String, String)>,
) -> PyPhaseFile {
    let templates = templates.map(|(path, root, bytes)| TemplateFile { path, root, bytes });
    PyPhaseFile(PhaseFile {
        profile,
        phase_lead,
        templates,
        keys,
    })
}
