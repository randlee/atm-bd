//! ATM's task-hook wire: atm-core `hook/request.rs` HookRequest in, `hook/reply.rs` HookReply::parse out.
use serde::de::DeserializeOwned;
use serde::{Deserialize, Serialize, Serializer};
use serde_json::Value;

use crate::hook::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Outcome {
    Completed,
    Refused,
    Cancelled,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(tag = "op", rename_all = "snake_case")]
enum TaskOp {
    Start,
    Close {
        outcome: Outcome,
        #[serde(default, skip_serializing_if = "Option::is_none")]
        reason: Option<String>,
    },
}

#[derive(Clone, Debug, Deserialize)]
enum Source {
    Inline(String),
    File(Value),
    Template(Value),
}

#[derive(Clone, Debug, Serialize, Deserialize)]
struct Address {
    agent: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    chat_id: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    team: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    host: Option<String>,
}

/// The fields of ATM's task write request (`send::WriteRequest`) a hook reads or echoes.
#[derive(Clone, Debug, Deserialize)]
struct Body {
    home_dir: String,
    current_dir: String,
    caller_team: String,
    #[serde(default)]
    to: Option<Address>,
    message_source: Source,
    task_id: Option<String>,
    #[serde(default)]
    task_op: Option<TaskOp>,
    #[serde(default)]
    dry_run: bool,
}

#[derive(Deserialize)]
struct Caller {
    identity: String,
}

#[derive(Deserialize)]
struct Envelope {
    hook: String,
    phase: String,
    caller: Caller,
    request: Body,
}

#[derive(Clone, Debug)]
pub struct HookRequest {
    hook: Hook,
    phase: String,
    caller: String,
    task_id: String,
    body: Body,
}

pub(crate) fn invalid(field: &str) -> Refusal {
    Refusal::new(ErrorId::RequestInvalid).with("field", Ctx::One(field.to_owned()))
}
fn bad_verdict(cause: impl Into<String>) -> Refusal {
    Refusal::new(ErrorId::QaVerdict).with("cause", Ctx::One(cause.into()))
}
fn bad_fix(cause: impl Into<String>) -> Refusal {
    Refusal::new(ErrorId::FixEvidence).with("cause", Ctx::One(cause.into()))
}

enum Verdict {
    Pass(QaPass),
    Findings(QaFail),
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawVerdict {
    verdict: String,
    sha: String,
    #[serde(default)]
    findings: Vec<RawFinding>,
}

#[derive(Deserialize)]
#[serde(untagged)]
enum RawFix {
    Fixed(RawFixed),
    NotReproducible(RawNotReproducible),
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawFixed {
    fixed: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawNotReproducible {
    not_reproducible: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawMerged {
    merged: String,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawFinding {
    id: String,
    blocking: bool,
}

fn fenced_json<T: DeserializeOwned>(report: &str, label: &str) -> Result<T, String> {
    let mut errors = Vec::new();
    let mut blocks: Vec<T> = report
        .split("```")
        .skip(1)
        .step_by(2)
        .filter_map(|block| {
            match serde_json::from_str(block.strip_prefix("json").unwrap_or(block).trim()) {
                Ok(value) => Some(value),
                Err(error) => {
                    errors.push(error.to_string());
                    None
                }
            }
        })
        .collect();
    if blocks.len() != 1 {
        return Err(match (blocks.len(), errors.first()) {
            (0, Some(error)) => format!("no valid {label} block: {error}"),
            (0, None) => format!("no fenced {label} block"),
            (count, _) => format!("expected one {label} block, found {count}"),
        });
    }
    Ok(blocks.remove(0))
}

impl HookRequest {
    pub fn parse(stdin: &str) -> Result<Self, Refusal> {
        let env: Envelope = serde_json::from_str(stdin)
            .map_err(|error| invalid("request").with("cause", Ctx::One(error.to_string())))?;
        let hook = match env.hook.as_str() {
            "task.assign" => Hook::TaskAssign,
            "task.start" => Hook::TaskStart,
            "task.close" => Hook::TaskClose,
            _ => return Err(invalid("hook")),
        };
        let task_id = env
            .request
            .task_id
            .clone()
            .ok_or_else(|| invalid("task_id"))?;
        Ok(HookRequest {
            hook,
            phase: env.phase,
            caller: env.caller.identity,
            task_id,
            body: env.request,
        })
    }
    pub fn hook(&self) -> Hook {
        self.hook
    }
    /// ATM calls a hook only for a phase it is registered in.
    pub fn is_phase_task(&self) -> bool {
        !self.phase.is_empty()
    }
    pub fn phase(&self) -> &str {
        &self.phase
    }
    pub fn phase_config_path(&self) -> String {
        format!(".atm-bd/phase-{}.toml", self.phase)
    }
    pub fn caller(&self) -> &str {
        &self.caller
    }
    pub fn task_id(&self) -> &str {
        &self.task_id
    }
    pub fn assignee(&self) -> Option<&str> {
        self.body.to.as_ref().map(|a| a.agent.as_str())
    }
    pub fn outcome(&self) -> Option<Outcome> {
        match &self.body.task_op {
            Some(TaskOp::Close { outcome, .. }) => Some(*outcome),
            _ => None,
        }
    }
    pub fn inline(&self) -> Option<&str> {
        match &self.body.message_source {
            Source::Inline(t) if !t.trim().is_empty() => Some(t),
            _ => None,
        }
    }
    /// Values supplied to `atm task close --template --vars` are the report.
    fn close_values(&self) -> Option<Value> {
        match &self.body.message_source {
            Source::Template(source) => {
                let mut values = source.get("var_file_values")?.as_object()?.clone();
                if let Some(explicit) = source.get("explicit_values").and_then(Value::as_object) {
                    values.extend(explicit.clone());
                }
                Some(Value::Object(values))
            }
            _ => None,
        }
    }
    fn evidence_values(&self, fields: &[&str]) -> Option<Value> {
        let values = self.close_values()?;
        let source = values.as_object()?;
        let mut selected = serde_json::Map::new();
        for field in fields {
            if let Some(value) = source.get(*field) {
                selected.insert((*field).to_owned(), value.clone());
            }
        }
        Some(Value::Object(selected))
    }
    pub fn template_vars(&self) -> Option<String> {
        self.close_values().map(|values| values.to_string())
    }
    pub fn close_reason(&self) -> Option<&str> {
        match &self.body.task_op {
            Some(TaskOp::Close {
                reason: Some(r), ..
            }) if !r.trim().is_empty() => Some(r),
            _ => self.inline().or_else(|| match &self.body.message_source {
                Source::Template(source) => source
                    .get("var_file_values")
                    .and_then(|values| values.get("reason"))
                    .and_then(Value::as_str)
                    .filter(|reason| !reason.trim().is_empty())
                    .or_else(|| {
                        source
                            .get("explicit_values")
                            .and_then(|values| values.get("reason"))
                            .and_then(Value::as_str)
                            .filter(|reason| !reason.trim().is_empty())
                    }),
                _ => None,
            }),
        }
    }

    fn verdict(&self) -> Result<Verdict, Refusal> {
        let raw: RawVerdict = match self.evidence_values(&["verdict", "sha", "findings"]) {
            Some(values) => {
                serde_json::from_value(values).map_err(|e| bad_verdict(e.to_string()))?
            }
            None => fenced_json(self.inline().unwrap_or(""), "verdict").map_err(bad_verdict)?,
        };
        let sha = Sha::parse(&raw.sha).ok_or_else(|| bad_verdict("invalid verdict sha"))?;
        let findings = raw
            .findings
            .iter()
            .map(|f| {
                Some(Finding {
                    id: BeadId::new(f.id.clone())?,
                    blocking: f.blocking,
                })
            })
            .collect::<Option<Vec<_>>>()
            .ok_or_else(|| bad_verdict("invalid finding bead id"))?;
        match raw.verdict.as_str() {
            "PASS" => Ok(Verdict::Pass(QaPass { sha })),
            "FINDINGS" => Ok(Verdict::Findings(QaFail { sha, findings })),
            _ => Err(bad_verdict(format!("unknown verdict {:?}", raw.verdict))),
        }
    }

    pub fn fix_evidence(&self) -> Result<FixEvidence, Refusal> {
        let raw: RawFix = match self.evidence_values(&["fixed", "not_reproducible"]) {
            Some(values) => serde_json::from_value(values).map_err(|e| bad_fix(e.to_string()))?,
            None => fenced_json(self.inline().unwrap_or(""), "fix").map_err(bad_fix)?,
        };
        match raw {
            RawFix::Fixed(raw) => Sha::parse(&raw.fixed)
                .map(FixEvidence::Fixed)
                .ok_or_else(|| bad_fix("invalid fixed sha")),
            RawFix::NotReproducible(raw) => {
                if raw.not_reproducible.trim().is_empty() {
                    Err(bad_fix("not_reproducible must be non-empty text"))
                } else {
                    Ok(FixEvidence::NotReproducible(raw.not_reproducible.clone()))
                }
            }
        }
    }

    pub fn qa_pass(&self) -> Result<QaPass, Refusal> {
        match self.verdict()? {
            Verdict::Pass(p) => Ok(p),
            Verdict::Findings(_) => Err(bad_verdict("expected PASS, found FINDINGS")),
        }
    }
    pub fn qa_findings(&self) -> Result<QaFail, Refusal> {
        match self.verdict()? {
            Verdict::Findings(f) => Ok(f),
            Verdict::Pass(_) => Err(bad_verdict("expected FINDINGS, found PASS")),
        }
    }

    pub fn merged(&self) -> Result<Merged, Refusal> {
        let merged_values = self.close_values().map(|values| {
            let merged = values.get("merged").or_else(|| values.get("sha")).cloned();
            serde_json::json!({"merged": merged})
        });
        let raw: RawMerged = match merged_values {
            Some(values) => serde_json::from_value(values).map_err(|e| {
                Refusal::new(ErrorId::LandEvidence).with("cause", Ctx::One(e.to_string()))
            })?,
            None => fenced_json(self.inline().unwrap_or(""), "merged").map_err(|cause| {
                Refusal::new(ErrorId::LandEvidence).with("cause", Ctx::One(cause))
            })?,
        };
        let sha = Sha::parse(&raw.merged).ok_or_else(|| {
            Refusal::new(ErrorId::LandEvidence)
                .with("cause", Ctx::One("invalid merged sha".to_owned()))
        })?;
        Ok(Merged { sha })
    }
}

impl CloseTransition {
    /// outcome x stage (x verdict kind for QA).
    pub fn select(req: &HookRequest, bead: &Bead) -> Result<Self, Refusal> {
        match (req.outcome().ok_or_else(|| invalid("outcome"))?, bead.stage) {
            (Outcome::Refused | Outcome::Cancelled, _) => Ok(Self::GiveBack),
            (Outcome::Completed, Stage::Dev | Stage::Fix) => Ok(Self::WorkClose),
            (Outcome::Completed, Stage::Qa) => match req.verdict()? {
                Verdict::Pass(_) => Ok(Self::QaPass),
                Verdict::Findings(_) => Ok(Self::QaFindings),
            },
            (Outcome::Completed, Stage::Land) => Ok(Self::Land),
            (Outcome::Completed, Stage::Review | Stage::Stack | Stage::Other) => {
                Err(invalid("stage"))
            }
        }
    }
}

/// `--vars` of the close action: a layer, a sha, a sha plus finding ids, or the give-back reason.
#[derive(Clone, Debug, PartialEq, Eq, Serialize)]
#[serde(untagged)]
pub enum CloseVars {
    Layer(Layer),
    Sha { sha: Sha },
    ShaIds { sha: Sha, ids: Vec<String> },
    Reason { reason: String },
}

impl From<&Evidence> for CloseVars {
    fn from(e: &Evidence) -> Self {
        match e {
            Evidence::Layer(l) => CloseVars::Layer(l.clone()),
            Evidence::QaPass(p) => CloseVars::Sha { sha: p.sha.clone() },
            Evidence::QaFail(f) => CloseVars::ShaIds {
                sha: f.sha.clone(),
                ids: f.findings.iter().map(|x| x.id.to_string()).collect(),
            },
            Evidence::Merged(m) => CloseVars::Sha { sha: m.sha.clone() },
        }
    }
}

#[derive(Clone, Debug, Serialize)]
struct Empty {}

#[derive(Clone, Debug, Serialize)]
struct TemplateSource {
    canonical_template_path: String,
    canonical_template_root: String,
    raw_file_bytes: Vec<u8>,
    input_defaults: Empty,
    var_file_values: CloseVars,
    explicit_values: ExplicitValues,
    environment_values: Empty,
}

#[derive(Clone, Debug, Serialize)]
struct ExplicitValues {
    warning: String,
}

#[derive(Clone, Debug)]
enum MessageSource {
    Inline(String),
    File(Value),
    Template(TemplateSource),
    RawTemplate(Value),
}

impl From<Source> for MessageSource {
    fn from(source: Source) -> Self {
        match source {
            Source::Inline(text) => Self::Inline(text),
            Source::File(value) => Self::File(value),
            Source::Template(value) => Self::RawTemplate(value),
        }
    }
}

impl Serialize for MessageSource {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        match self {
            Self::Inline(text) => {
                serializer.serialize_newtype_variant("MessageSource", 0, "Inline", text)
            }
            Self::File(value) => {
                serializer.serialize_newtype_variant("MessageSource", 1, "File", value)
            }
            Self::Template(source) => {
                serializer.serialize_newtype_variant("MessageSource", 2, "Template", source)
            }
            Self::RawTemplate(value) => {
                serializer.serialize_newtype_variant("MessageSource", 2, "Template", value)
            }
        }
    }
}

/// ATM `task.close` write request: the caller's own close, re-sent with a template.
#[derive(Clone, Debug, Serialize)]
struct CloseBody {
    home_dir: String,
    current_dir: String,
    caller_identity: String,
    caller_team: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    to: Option<Address>,
    message_source: MessageSource,
    requires_ack: bool,
    task_id: String,
    task_op: TaskOp,
    dry_run: bool,
}

#[derive(Clone, Debug, Serialize)]
struct CronTriggerBody {
    phase: String,
    delay_secs: u32,
}

#[derive(Clone, Debug, Serialize)]
#[serde(untagged)]
enum HookActionRequest {
    Close(Box<CloseBody>),
    CronTrigger(CronTriggerBody),
}

/// One `atm-action` entry: `atm task close <task> <outcome> --template <t> --vars <vars>`.
#[derive(Clone, Debug, Serialize)]
pub struct HookAction {
    command: &'static str,
    request: HookActionRequest,
}

impl HookAction {
    pub fn close(
        req: &HookRequest,
        template: &TemplateFile,
        vars: CloseVars,
        warning: Option<String>,
    ) -> Result<Self, Refusal> {
        let outcome = req.outcome().ok_or_else(|| invalid("outcome"))?;
        let b = &req.body;
        let source = TemplateSource {
            canonical_template_path: template.path.clone(),
            canonical_template_root: template.root.clone(),
            raw_file_bytes: template.bytes.clone(),
            input_defaults: Empty {},
            var_file_values: vars,
            explicit_values: ExplicitValues {
                warning: warning.unwrap_or_default(),
            },
            environment_values: Empty {},
        };
        Ok(HookAction {
            command: "task.close",
            request: HookActionRequest::Close(Box::new(CloseBody {
                home_dir: b.home_dir.clone(),
                current_dir: b.current_dir.clone(),
                caller_identity: req.caller.clone(),
                caller_team: b.caller_team.clone(),
                to: b.to.clone(),
                message_source: MessageSource::Template(source),
                requires_ack: false,
                task_id: req.task_id.clone(),
                task_op: TaskOp::Close {
                    outcome,
                    reason: None,
                },
                dry_run: b.dry_run,
            })),
        })
    }

    /// Reissue the accepted task.close exactly as received, before its cron trigger.
    pub fn close_original(req: &HookRequest) -> Result<Self, Refusal> {
        let task_op = req
            .body
            .task_op
            .clone()
            .filter(|op| matches!(op, TaskOp::Close { .. }))
            .ok_or_else(|| invalid("outcome"))?;
        let body = &req.body;
        Ok(Self {
            command: "task.close",
            request: HookActionRequest::Close(Box::new(CloseBody {
                home_dir: body.home_dir.clone(),
                current_dir: body.current_dir.clone(),
                caller_identity: req.caller.clone(),
                caller_team: body.caller_team.clone(),
                to: body.to.clone(),
                message_source: body.message_source.clone().into(),
                requires_ack: false,
                task_id: req.task_id.clone(),
                task_op,
                dry_run: body.dry_run,
            })),
        })
    }

    /// Trigger the phase's cron after the preceding task.close action succeeds.
    pub fn cron_trigger(phase: &str) -> Self {
        Self {
            command: "cron.trigger",
            request: HookActionRequest::CronTrigger(CronTriggerBody {
                phase: phase.to_owned(),
                delay_secs: 0,
            }),
        }
    }
}

/// atm-core caps `atm-action` at 1..=32 entries.
pub const HOOK_ACTIONS_MAX: usize = 32;

#[derive(Clone, Debug)]
pub enum HookReply {
    NotApplicable,
    PassThrough,
    Refused(Refusal),
    Handled(Vec<HookAction>),
}

#[derive(Serialize)]
#[serde(tag = "result", rename_all = "kebab-case")]
enum Wire<'a> {
    Handled {
        #[serde(rename = "atm-action")]
        actions: &'a [HookAction],
    },
    PassThrough,
    NotApplicable,
    Refused {
        message: String,
    },
}

impl HookReply {
    /// Exactly one of the four objects `HookReply::parse` accepts; `hook` selects the fix table.
    pub fn to_json(&self, hook: Option<Hook>) -> String {
        let wire = match self {
            Self::NotApplicable => Wire::NotApplicable,
            Self::PassThrough => Wire::PassThrough,
            Self::Refused(r) => Wire::Refused {
                message: r.message(hook),
            },
            Self::Handled(a) if (1..=HOOK_ACTIONS_MAX).contains(&a.len()) => {
                Wire::Handled { actions: a }
            }
            Self::Handled(_) => Wire::Refused {
                message: invalid("atm-action").message(hook),
            },
        };
        serde_json::to_string(&wire).unwrap_or_else(|_| {
            r#"{"result":"refused","message":"REQUEST_INVALID: field=reply"}"#.to_owned()
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const SHA: &str = "0123456789abcdef0123456789abcdef01234567";

    fn close_request(report: &str) -> HookRequest {
        let stdin = serde_json::json!({
            "schema_version": "1.0.0", "hook": "task.close", "team": "t", "phase": "bo",
            "caller": {"identity": "qa", "team": "t", "host": null}, "custom": {},
            "request": {"home_dir": "/h", "current_dir": "/r", "caller_identity": "qa", "caller_team": "t",
                "to": {"agent":"lead", "chat_id":"chat", "team":"t", "host":"host"},
                "message_source": {"Inline": report}, "requires_ack": false, "task_id": "bo-3",
                "task_op": {"op": "close", "outcome": "completed"}, "dry_run": false}
        });
        HookRequest::parse(&stdin.to_string()).expect("fixture decodes")
    }

    fn template_close_request(values: Value) -> HookRequest {
        let stdin = serde_json::json!({
            "schema_version": "1.0.0", "hook": "task.close", "team": "t", "phase": "bo",
            "caller": {"identity": "qa", "team": "t", "host": null}, "custom": {},
            "request": {"home_dir": "/h", "current_dir": "/r", "caller_identity": "qa", "caller_team": "t",
                "to": {"agent":"lead", "chat_id":"chat", "team":"t", "host":"host"},
                "message_source": {"Template": {"canonical_template_path": "/r/templates/close.md.j2",
                    "canonical_template_root": "/r/templates", "raw_file_bytes": [],
                    "input_defaults": {}, "var_file_values": values, "explicit_values": {},
                    "environment_values": {}}},
                "requires_ack": false, "task_id": "bo-3",
                "task_op": {"op": "close", "outcome": "completed"}, "dry_run": false}
        });
        HookRequest::parse(&stdin.to_string()).expect("template fixture decodes")
    }

    #[test]
    fn close_template_vars_are_typed_evidence() {
        assert_eq!(
            template_close_request(serde_json::json!({"fixed": SHA}))
                .fix_evidence()
                .unwrap(),
            FixEvidence::Fixed(Sha::parse(SHA).unwrap())
        );
        assert_eq!(
            template_close_request(
                serde_json::json!({"verdict":"PASS", "sha":SHA, "warning":"reviewed"})
            )
            .qa_pass()
            .unwrap()
            .sha,
            Sha::parse(SHA).unwrap()
        );
        assert_eq!(
            template_close_request(serde_json::json!({"merged": SHA}))
                .merged()
                .unwrap()
                .sha,
            Sha::parse(SHA).unwrap()
        );
    }

    fn cause(refusal: &Refusal) -> &str {
        refusal
            .context
            .iter()
            .find_map(|(key, value)| match (key.as_str(), value) {
                ("cause", Ctx::One(text)) => Some(text.as_str()),
                _ => None,
            })
            .expect("refusal has cause")
    }

    #[test]
    fn request_parse_preserves_serde_error() {
        let refusal = HookRequest::parse("{").expect_err("invalid JSON");
        assert_eq!(refusal.id, ErrorId::RequestInvalid);
        assert_eq!(
            cause(&refusal),
            serde_json::from_str::<Envelope>("{")
                .err()
                .unwrap()
                .to_string()
        );
        assert!(refusal
            .context
            .contains(&("field".into(), Ctx::One("request".into()))));
    }

    #[test]
    fn verdict_refusals_identify_the_failure() {
        let malformed = close_request("```json\n{\n```").qa_pass().unwrap_err();
        assert_eq!(malformed.id, ErrorId::QaVerdict);
        assert!(cause(&malformed).starts_with("no valid verdict block: "));
        assert_eq!(
            cause(&close_request("no block").qa_pass().unwrap_err()),
            "no fenced verdict block"
        );
        let block = format!("```json\n{{\"verdict\":\"PASS\",\"sha\":\"{SHA}\"}}\n```");
        let two = format!("{block}\n{block}");
        assert_eq!(
            cause(&close_request(&two).qa_pass().unwrap_err()),
            "expected one verdict block, found 2"
        );
        let bad_sha = "```json\n{\"verdict\":\"PASS\",\"sha\":\"bad\"}\n```";
        assert_eq!(
            cause(&close_request(bad_sha).qa_pass().unwrap_err()),
            "invalid verdict sha"
        );
        let unknown = format!("```json\n{{\"verdict\":\"MAYBE\",\"sha\":\"{SHA}\"}}\n```");
        assert_eq!(
            cause(&close_request(&unknown).qa_pass().unwrap_err()),
            "unknown verdict \"MAYBE\""
        );
        assert_eq!(
            cause(&close_request(&block).qa_findings().unwrap_err()),
            "expected FINDINGS, found PASS"
        );
        let findings = format!("```json\n{{\"verdict\":\"FINDINGS\",\"sha\":\"{SHA}\"}}\n```");
        assert_eq!(
            cause(&close_request(&findings).qa_pass().unwrap_err()),
            "expected PASS, found FINDINGS"
        );
    }

    #[test]
    fn fix_evidence_requires_one_known_fix_block() {
        let fixed = format!("```json\n{{\"fixed\":\"{SHA}\"}}\n```");
        assert_eq!(
            close_request(&fixed).fix_evidence().unwrap(),
            FixEvidence::Fixed(Sha::parse(SHA).unwrap())
        );
        let not_reproducible = "```json\n{\"not_reproducible\":\"could not reproduce\"}\n```";
        assert_eq!(
            close_request(not_reproducible).fix_evidence().unwrap(),
            FixEvidence::NotReproducible("could not reproduce".into())
        );

        for report in [
            "no block".to_owned(),
            format!("{fixed}\n{fixed}"),
            format!("```json\n{{\"fixed\":\"{SHA}\",\"extra\":true}}\n```"),
            r#"```json
{"not_reproducible":"  "}
```"#
                .to_owned(),
        ] {
            assert_eq!(
                close_request(&report).fix_evidence().unwrap_err().id,
                ErrorId::FixEvidence
            );
        }
    }

    #[test]
    fn reply_pass_through() {
        assert_eq!(
            HookReply::PassThrough.to_json(None),
            r#"{"result":"pass-through"}"#
        );
    }

    #[test]
    fn reply_not_applicable() {
        assert_eq!(
            HookReply::NotApplicable.to_json(None),
            r#"{"result":"not-applicable"}"#
        );
    }

    #[test]
    fn reply_refused() {
        let r = Refusal::new(ErrorId::BeadNotReady)
            .with("bead", Ctx::One("bo-1".into()))
            .with("ids", Ctx::Many(vec!["bo-2".into(), "bo-3".into()]));
        assert_eq!(
            HookReply::Refused(r).to_json(Some(Hook::TaskStart)),
            r#"{"result":"refused","message":"BEAD_NOT_READY: bo-1 is blocked by bo-2, bo-3. Wait for the lead."}"#
        );
    }

    #[test]
    fn reply_handled() {
        let req = close_request(&format!(
            "done\n```json\n{{\"verdict\": \"PASS\", \"sha\": \"{SHA}\"}}\n```\n"
        ));
        let pass = req.qa_pass().expect("one PASS block");
        let t = TemplateFile {
            path: "/r/t/qa-pass.md.j2".into(),
            root: "/r/t".into(),
            bytes: b"ok".to_vec(),
        };
        let reply = HookReply::Handled(vec![HookAction::close(
            &req,
            &t,
            CloseVars::from(&Evidence::QaPass(pass)),
            None,
        )
        .expect("close request has an outcome")]);
        assert_eq!(
            reply.to_json(Some(req.hook())),
            format!(
                concat!(
                    r#"{{"result":"handled","atm-action":[{{"command":"task.close","request":{{"home_dir":"/h","current_dir":"/r","#,
                    r#""caller_identity":"qa","caller_team":"t","to":{{"agent":"lead","chat_id":"chat","team":"t","host":"host"}},"message_source":{{"Template":{{"canonical_template_path":"/r/t/qa-pass.md.j2","#,
                    r#""canonical_template_root":"/r/t","raw_file_bytes":[111,107],"input_defaults":{{}},"var_file_values":{{"sha":"{}"}},"#,
                    r#""explicit_values":{{"warning":""}},"environment_values":{{}}}}}},"requires_ack":false,"task_id":"bo-3","#,
                    r#""task_op":{{"op":"close","outcome":"completed"}},"dry_run":false}}}}]}}"#
                ),
                SHA
            )
        );
    }

    #[test]
    fn accepted_close_reply_echoes_close_before_zero_delay_cron_trigger() {
        let req = close_request("done");
        let reply = HookReply::Handled(vec![
            HookAction::close_original(&req).expect("request is a task.close"),
            HookAction::cron_trigger(req.phase()),
        ]);
        let wire: Value = serde_json::from_str(&reply.to_json(Some(req.hook()))).unwrap();
        let actions = wire["atm-action"].as_array().unwrap();

        assert_eq!(actions.len(), 2);
        assert_eq!(actions[0]["command"], "task.close");
        assert_eq!(actions[0]["request"]["task_id"], "bo-3");
        assert_eq!(actions[0]["request"]["task_op"]["outcome"], "completed");
        assert_eq!(actions[0]["request"]["message_source"]["Inline"], "done");
        assert_eq!(actions[1]["command"], "cron.trigger");
        assert_eq!(actions[1]["request"]["phase"], "bo");
        assert_eq!(actions[1]["request"]["delay_secs"], 0);
    }

    #[test]
    fn close_action_preserves_destination_for_atm_write() {
        // The ATM write pipeline requires a non-null `to` address.
        #[derive(Deserialize)]
        struct RequiredDestination {
            to: Address,
        }
        let req = close_request("done");
        let template = TemplateFile {
            path: "/r/t/dev-close.md.j2".into(),
            root: "/r/t".into(),
            bytes: b"ok".to_vec(),
        };
        let action = HookAction::close(
            &req,
            &template,
            CloseVars::Reason {
                reason: "done".into(),
            },
            None,
        )
        .expect("close request has an outcome");
        let body = serde_json::to_value(&action).unwrap()["request"].clone();
        let parsed: RequiredDestination = serde_json::from_value(body).unwrap();
        assert_eq!(parsed.to.agent, "lead");
        assert_eq!(parsed.to.chat_id.as_deref(), Some("chat"));
        assert_eq!(parsed.to.team.as_deref(), Some("t"));
        assert_eq!(parsed.to.host.as_deref(), Some("host"));
        assert!(
            serde_json::from_value::<RequiredDestination>(serde_json::json!({"to": null})).is_err()
        );
        assert!(serde_json::from_value::<RequiredDestination>(serde_json::json!({})).is_err());
    }

    #[test]
    fn close_action_requires_outcome() {
        let mut req = close_request("done");
        req.body.task_op = None;
        let template = TemplateFile {
            path: "close".into(),
            root: "/r".into(),
            bytes: b"ok".to_vec(),
        };

        let refusal = HookAction::close(
            &req,
            &template,
            CloseVars::Reason {
                reason: "done".into(),
            },
            None,
        )
        .expect_err("a missing outcome must not default to completed");
        assert_eq!(
            refusal,
            invalid("outcome"),
            "the missing outcome is a request-field refusal"
        );
    }

    #[test]
    fn land_select_and_merged_evidence_validate_report() {
        let req = close_request(&format!("done\n```json\n{{\"merged\":\"{SHA}\"}}\n```"));
        let bead = Bead {
            id: BeadId::new("bo-3").unwrap(),
            status: Status::InProgress,
            stage: Stage::Land,
            assignee: Some("qa".into()),
            open_blockers: vec![],
            blocks_ids: vec![],
            branch: None,
            worktree: None,
            base_commit: None,
            stack_bead: None,
            sprint: None,
            phase: None,
            checked_bead: None,
            stack: None,
        };
        assert_eq!(
            CloseTransition::select(&req, &bead),
            Ok(CloseTransition::Land)
        );
        let merged = req.merged().unwrap();
        let merged_sha: &Sha = &merged.sha;
        assert_eq!(merged_sha.as_str(), SHA);
        let template = TemplateFile {
            path: "land".into(),
            root: "/r".into(),
            bytes: b"ok".to_vec(),
        };
        let vars = CloseVars::from(&Evidence::Merged(merged));
        assert!(matches!(&vars, CloseVars::Sha { sha } if sha.as_str() == SHA));
        let action =
            HookAction::close(&req, &template, vars, None).expect("close request has an outcome");
        let body = serde_json::to_value(action).unwrap();
        assert_eq!(
            body["request"]["message_source"]["Template"]["var_file_values"]["sha"],
            SHA
        );
        let cause = close_request("missing").merged().unwrap_err();
        assert_eq!(cause.id, ErrorId::LandEvidence);
        assert!(cause.to_string().contains("cause=no fenced merged block"));
        for report in [
            "missing",
            "```json\n{\"merged\":\"bad\"}\n```",
            "```json\n{\"merged\":\"0123456789abcdef0123456789abcdef01234567\",\"extra\":1}\n```",
        ] {
            assert!(close_request(report).merged().is_err());
        }
    }
}
