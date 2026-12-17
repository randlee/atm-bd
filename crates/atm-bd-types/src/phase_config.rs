//! Phase config loader and validator for the shared fields of `.atm-bd/phase-<phase>.toml`.
use std::collections::BTreeMap;
use std::path::Path;

use serde::Deserialize;
use serde_json::Value;

use crate::hook::{Ctx, ErrorId, Refusal};

/// The opaque remainder of the `[plugin]` table.
#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(transparent)]
pub struct PluginSettings(pub BTreeMap<String, Value>);

/// The `[plugin]` table: the installed profile's name, and the profile's own settings.
#[derive(Clone, Debug, PartialEq, Deserialize)]
pub struct Plugin {
    /// `profile = "<name>"`, e.g. `atm-bd-lite` (ANC-013).
    pub profile: String,
    #[serde(flatten)]
    pub settings: PluginSettings,
}

/// Validated atm-bd-owned fields plus opaque plug-in settings.
#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PhaseConfig {
    pub phase: String,
    pub team: String,
    #[serde(rename = "phase-lead")]
    pub phase_lead: String,
    #[serde(default)]
    pub external_repo: Option<String>,
    #[serde(default)]
    pub integration_branch: Option<String>,
    /// Repository-relative exported plan index for consumers.
    #[serde(default)]
    pub plan: Option<String>,
    #[serde(default)]
    pub root: Option<String>,
    #[serde(default, rename = "match")]
    pub match_patterns: Option<Vec<String>>,
    #[serde(default)]
    pub lead: Option<String>,
    pub plugin: Plugin,
    /// The shared `[provider]` table (gh/az commands); `None` keeps the built-in gh settings.
    #[serde(default)]
    pub provider: Option<PluginSettings>,
}

impl PhaseConfig {
    /// Parse and validate shared fields. No filesystem or process access occurs.
    pub fn parse(input: Value) -> Result<Self, Refusal> {
        validate_integration_branch(&input)?;
        validate_console_fields(&input)?;
        if input
            .get("plan")
            .is_some_and(|value| !value.as_str().is_some_and(|path| !path.trim().is_empty()))
        {
            return Err(invalid("plan must be a non-empty repository-relative path"));
        }
        let phase_lead = input.get("phase-lead").and_then(Value::as_str);
        if input.get("phase-lead").is_none() {
            return Err(phase_lead_invalid(
                &input,
                "missing required field phase-lead",
            ));
        }
        if phase_lead.is_some_and(|value| value.trim().is_empty()) {
            return Err(phase_lead_invalid(
                &input,
                "phase-lead must be a non-empty agent name",
            ));
        }
        serde_json::from_value(input).map_err(|error| invalid(error.to_string()))
    }

    /// Parse a legacy phase only for operations that must remain available during upgrades.
    pub fn parse_legacy(input: Value) -> Result<Self, Refusal> {
        validate_integration_branch(&input)?;
        validate_console_fields(&input)?;
        if input
            .get("plan")
            .is_some_and(|value| !value.as_str().is_some_and(|path| !path.trim().is_empty()))
        {
            return Err(invalid("plan must be a non-empty repository-relative path"));
        }
        let mut input = input;
        if let Some(object) = input.as_object_mut() {
            object
                .entry("phase-lead")
                .or_insert_with(|| Value::String(String::new()));
        }
        serde_json::from_value(input).map_err(|error| invalid(error.to_string()))
    }
}

fn validate_console_fields(input: &Value) -> Result<(), Refusal> {
    for name in ["root", "lead"] {
        if input
            .get(name)
            .is_some_and(|v| !v.as_str().is_some_and(|s| !s.trim().is_empty()))
        {
            return Err(invalid(format!("{name} must be a non-empty string")));
        }
    }
    if let (Some(lead), Some(phase_lead)) = (input.get("lead"), input.get("phase-lead")) {
        if lead != phase_lead {
            return Err(invalid("lead must match phase-lead"));
        }
    }
    if let (Some(root), Some(plugin_root)) = (
        input.get("root"),
        input.get("plugin").and_then(|p| p.get("root")),
    ) {
        if root != plugin_root {
            return Err(invalid("root must match plugin.root"));
        }
    }
    Ok(())
}

fn validate_integration_branch(input: &Value) -> Result<(), Refusal> {
    if let Some(value) = input.get("integration_branch") {
        if !value
            .as_str()
            .is_some_and(|branch| !branch.trim().is_empty())
        {
            return Err(invalid(
                "integration_branch must be a non-empty branch name string",
            ));
        }
    }
    Ok(())
}

/// Load a TOML phase file through sc-config, then validate its shared fields.
pub fn load_phase_config(path: impl AsRef<Path>) -> Result<PhaseConfig, Refusal> {
    load_phase_config_with(path, false)
}

/// Load a pre-phase-lead file for stop and hook paths that must survive an upgrade.
#[cfg(feature = "python")]
pub fn load_phase_config_legacy(path: impl AsRef<Path>) -> Result<PhaseConfig, Refusal> {
    load_phase_config_with(path, true)
}

fn load_phase_config_with(path: impl AsRef<Path>, legacy: bool) -> Result<PhaseConfig, Refusal> {
    let value: Value = sc_config::Layers::new()
        .push(sc_config::FileSource::new(path.as_ref()))
        .load()
        .map_err(|error| invalid(error.to_string()))?;
    if legacy {
        PhaseConfig::parse_legacy(value)
    } else {
        PhaseConfig::parse(value)
    }
}

fn invalid(cause: impl Into<String>) -> Refusal {
    Refusal::new(ErrorId::PhaseConfigInvalid).with("cause", Ctx::One(cause.into()))
}

fn phase_lead_invalid(input: &Value, cause: &str) -> Refusal {
    let phase = input
        .get("phase")
        .and_then(Value::as_str)
        .unwrap_or("<phase>");
    let team = input
        .get("team")
        .and_then(Value::as_str)
        .unwrap_or("<team>");
    let remedy = format!(
        "Add phase-lead = \"<agent>\" (an agent on team {team}) to .atm-bd/phase-{phase}.toml, then run atm-bd start --phase {phase} again."
    );
    Refusal::new(ErrorId::PhaseConfigInvalid)
        .with("cause", Ctx::One(cause.to_owned()))
        .with("phase_lead_remedy", Ctx::One(remedy))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::hook::Hook;

    fn config_value() -> Value {
        serde_json::json!({
            "phase": "lite",
            "team": "atm-bd",
            "phase-lead": "quality-owner",
            "external_repo": "/work/main",
            "plugin": {"profile": "atm-bd-lite", "setting": "owned by the plugin", "count": 3}
        })
    }

    #[test]
    fn parses_shared_fields_and_preserves_plugin_table_without_profile() {
        let config = PhaseConfig::parse(config_value()).unwrap();
        assert_eq!(config.phase, "lite");
        assert_eq!(config.team, "atm-bd");
        assert_eq!(config.phase_lead, "quality-owner");
        assert_eq!(config.plugin.profile, "atm-bd-lite");
        assert_eq!(config.external_repo.as_deref(), Some("/work/main"));
        assert_eq!(
            config.plugin.settings.0["setting"].as_str(),
            Some("owned by the plugin")
        );
        assert_eq!(config.plugin.settings.0["count"].as_i64(), Some(3));
    }

    #[test]
    fn plan_index_is_optional_and_retained() {
        let mut input = config_value();
        assert_eq!(PhaseConfig::parse(input.clone()).unwrap().plan, None);
        input["plan"] = Value::String("plans/phase-p/phase-p.jsonl".into());
        assert_eq!(
            PhaseConfig::parse(input.clone()).unwrap().plan.as_deref(),
            Some("plans/phase-p/phase-p.jsonl")
        );
        input["plan"] = Value::String(String::new());
        assert_eq!(
            PhaseConfig::parse(input).unwrap_err().id,
            ErrorId::PhaseConfigInvalid
        );
    }

    #[test]
    fn external_repo_is_optional() {
        let mut without = config_value();
        without.as_object_mut().unwrap().remove("external_repo");
        assert_eq!(PhaseConfig::parse(without).unwrap().external_repo, None);
    }

    #[test]
    fn console_fields_are_accepted_and_conflicts_refused() {
        let mut input = config_value();
        input["root"] = Value::String("x-phase-p".into());
        input["lead"] = Value::String("quality-owner".into());
        let config = PhaseConfig::parse(input.clone()).unwrap();
        assert_eq!(config.root.as_deref(), Some("x-phase-p"));
        assert_eq!(config.lead.as_deref(), Some("quality-owner"));
        input["lead"] = Value::String("other".into());
        assert!(PhaseConfig::parse(input.clone()).is_err());
        input["lead"] = Value::String("quality-owner".into());
        input["plugin"]["root"] = Value::String("different".into());
        assert!(PhaseConfig::parse(input).is_err());
    }

    #[test]
    fn match_patterns_are_optional_typed_and_shared() {
        let mut input = config_value();
        assert_eq!(
            PhaseConfig::parse(input.clone()).unwrap().match_patterns,
            None
        );
        input["match"] = serde_json::json!(["atm-phase-{phase}*", "atm-{phase}-*"]);
        assert_eq!(
            PhaseConfig::parse(input.clone())
                .unwrap()
                .match_patterns
                .unwrap()
                .len(),
            2
        );
        input["match"] = serde_json::json!("atm-*");
        assert!(PhaseConfig::parse(input).is_err());
    }

    #[test]
    fn integration_branch_is_optional_and_validated_as_a_shared_field() {
        let mut input = config_value();
        assert_eq!(
            PhaseConfig::parse(input.clone())
                .unwrap()
                .integration_branch,
            None
        );
        input["integration_branch"] = Value::String("develop".to_owned());
        let config = PhaseConfig::parse(input.clone()).unwrap();
        assert_eq!(config.integration_branch.as_deref(), Some("develop"));
        assert!(!config.plugin.settings.0.contains_key("integration_branch"));
        for value in [
            serde_json::json!(""),
            serde_json::json!("  "),
            serde_json::json!(1),
            Value::Null,
        ] {
            input["integration_branch"] = value;
            let refusal = PhaseConfig::parse(input.clone()).unwrap_err();
            assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
            let message = refusal.message(Some(Hook::Start));
            assert!(message.contains("integration_branch"));
            assert!(message.contains("Fix it, then run atm-bd start again"));
            assert_eq!(
                PhaseConfig::parse_legacy(input.clone()).unwrap_err().id,
                ErrorId::PhaseConfigInvalid
            );
        }
    }

    #[test]
    fn missing_phase_lead_is_rejected_except_in_legacy_loads() {
        let mut input = config_value();
        input.as_object_mut().unwrap().remove("phase-lead");
        let refusal = PhaseConfig::parse(input.clone()).unwrap_err();
        assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
        assert_eq!(
            refusal.message(Some(Hook::Start)),
            "PHASE_CONFIG_INVALID: Invalid phase config (missing required field phase-lead). Add phase-lead = \"<agent>\" (an agent on team atm-bd) to .atm-bd/phase-lite.toml, then run atm-bd start --phase lite again."
        );
        assert_eq!(PhaseConfig::parse_legacy(input).unwrap().phase_lead, "");
    }

    #[test]
    fn missing_team_and_phase_lead_are_standard_config_refusals() {
        let mut missing_team = config_value();
        missing_team.as_object_mut().unwrap().remove("team");
        let mut missing_phase_lead = config_value();
        missing_phase_lead
            .as_object_mut()
            .unwrap()
            .remove("phase-lead");
        for input in [missing_team, missing_phase_lead] {
            let refusal = PhaseConfig::parse(input).unwrap_err();
            assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
            let message = refusal.message(Some(crate::hook::Hook::Start));
            assert!(message.starts_with("PHASE_CONFIG_INVALID:"));
            assert!(message.contains("Invalid phase config"));
            assert!(message.contains("team") || message.contains("phase-lead"));
            assert!(message.contains("atm-bd start"));
        }
    }

    #[test]
    fn hook_and_cron_tables_are_not_phase_file_fields() {
        for table in ["hooks", "cron"] {
            let mut input = config_value();
            input[table] = serde_json::json!([]);
            let refusal = PhaseConfig::parse(input).unwrap_err();
            assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
            assert!(refusal.message(Some(Hook::Start)).contains(table));
        }
    }

    #[test]
    fn loads_toml_through_sc_config() {
        let dir = tempfile::tempdir().unwrap();
        let path = dir.path().join("phase.toml");
        std::fs::write(
            &path,
            r#"
phase = "lite"
team = "atm-bd"
phase-lead = "quality-owner"
[plugin]
profile = "atm-bd-lite"
setting = "opaque"
"#,
        )
        .unwrap();
        let config = load_phase_config(&path).unwrap();
        assert_eq!(config.plugin.profile, "atm-bd-lite");
        assert_eq!(config.phase_lead, "quality-owner");
        assert_eq!(config.plugin.settings.0["setting"], "opaque");
    }
}
