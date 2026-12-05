//! Phase config loader and validator for the shared fields of `.atm-bd/phase-<phase>.toml`.
use std::collections::BTreeMap;
use std::path::Path;

use serde::Deserialize;
use serde_json::Value;

use crate::hook::{Ctx, ErrorId, Hook, Refusal};

/// The plug-in package and class, written as `package:Class` in `[plugin].profile`.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(try_from = "String")]
pub struct PluginEntryPoint {
    pub package: String,
    pub class_name: String,
}

impl TryFrom<String> for PluginEntryPoint {
    type Error = String;

    fn try_from(profile: String) -> Result<Self, Self::Error> {
        let (package, class_name) = profile
            .split_once(':')
            .filter(|(package, class)| !package.is_empty() && !class.is_empty())
            .ok_or_else(|| "[plugin].profile must be \"package:Class\"".to_owned())?;
        Ok(Self {
            package: package.to_owned(),
            class_name: class_name.to_owned(),
        })
    }
}

/// The opaque remainder of the `[plugin]` table.
#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(transparent)]
pub struct PluginSettings(pub BTreeMap<String, Value>);

/// The `[plugin]` table, separating its framework-owned entry point from plug-in settings.
#[derive(Clone, Debug, PartialEq, Deserialize)]
pub struct Plugin {
    pub profile: PluginEntryPoint,
    #[serde(flatten)]
    pub settings: PluginSettings,
}

/// One hook registration declared by the phase.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PhaseHook {
    #[serde(deserialize_with = "deserialize_task_hook")]
    pub name: Hook,
    pub module: String,
    pub timeout_ms: u64,
}

fn deserialize_task_hook<'de, D>(deserializer: D) -> Result<Hook, D::Error>
where
    D: serde::Deserializer<'de>,
{
    let hook = Hook::deserialize(deserializer)?;
    matches!(hook, Hook::TaskAssign | Hook::TaskStart | Hook::TaskClose)
        .then_some(hook)
        .ok_or_else(|| serde::de::Error::custom("phase hook name must be a task hook"))
}

/// The phase cron registration.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PhaseCron {
    pub name: String,
    pub expression: String,
    pub module: String,
    pub stop: String,
}

/// Validated atm-bd-owned fields plus opaque plug-in settings.
#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PhaseConfig {
    pub phase: String,
    pub team: String,
    #[serde(rename = "phase-lead")]
    pub phase_lead: String,
    /// Empty: the profile's `hooks()` are registered.
    #[serde(default)]
    pub hooks: Vec<PhaseHook>,
    /// Empty: the profile's `crons()` are registered.
    #[serde(default)]
    pub cron: Vec<PhaseCron>,
    #[serde(default)]
    pub external_repo: Option<String>,
    #[serde(default)]
    pub integration_branch: Option<String>,
    pub plugin: Plugin,
}

impl PhaseConfig {
    /// Parse and validate shared fields. No filesystem or process access occurs.
    pub fn parse(input: Value) -> Result<Self, Refusal> {
        validate_integration_branch(&input)?;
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
        let mut input = input;
        if let Some(object) = input.as_object_mut() {
            object
                .entry("phase-lead")
                .or_insert_with(|| Value::String(String::new()));
        }
        serde_json::from_value(input).map_err(|error| invalid(error.to_string()))
    }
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

    fn config_value() -> Value {
        serde_json::json!({
            "phase": "lite",
            "team": "atm-bd",
            "phase-lead": "quality-owner",
            "external_repo": "/work/main",
            "hooks": [{"name": "task.assign", "module": "atm_bd_lite.hooks.assign", "timeout_ms": 2500}],
            "cron": [{"name": "lite", "expression": "*/5 * * * *", "module": "atm_bd_lite.cron", "stop": "atm cron stop lite"}],
            "plugin": {"profile": "atm_bd_lite:PhaseProfile", "setting": "owned by the plugin", "count": 3}
        })
    }

    #[test]
    fn parses_shared_fields_and_preserves_plugin_table_without_profile() {
        let config = PhaseConfig::parse(config_value()).unwrap();
        assert_eq!(config.phase, "lite");
        assert_eq!(config.team, "atm-bd");
        assert_eq!(config.phase_lead, "quality-owner");
        assert_eq!(config.plugin.profile.package, "atm_bd_lite");
        assert_eq!(config.plugin.profile.class_name, "PhaseProfile");
        assert_eq!(config.hooks[0].name, Hook::TaskAssign);
        assert_eq!(config.cron[0].stop, "atm cron stop lite");
        assert_eq!(config.external_repo.as_deref(), Some("/work/main"));
        assert_eq!(
            config.plugin.settings.0["setting"].as_str(),
            Some("owned by the plugin")
        );
        assert_eq!(config.plugin.settings.0["count"].as_i64(), Some(3));
    }

    #[test]
    fn external_repo_is_optional() {
        let mut without = config_value();
        without.as_object_mut().unwrap().remove("external_repo");
        assert_eq!(PhaseConfig::parse(without).unwrap().external_repo, None);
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
    fn missing_team_and_hook_timeout_are_standard_config_refusals() {
        let mut missing_team = config_value();
        missing_team.as_object_mut().unwrap().remove("team");
        let mut missing_timeout = config_value();
        missing_timeout["hooks"][0]
            .as_object_mut()
            .unwrap()
            .remove("timeout_ms");
        let mut missing_phase_lead = config_value();
        missing_phase_lead
            .as_object_mut()
            .unwrap()
            .remove("phase-lead");
        for input in [missing_team, missing_timeout, missing_phase_lead] {
            let refusal = PhaseConfig::parse(input).unwrap_err();
            assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
            let message = refusal.message(Some(crate::hook::Hook::Start));
            assert!(message.starts_with("PHASE_CONFIG_INVALID:"));
            assert!(message.contains("Invalid phase config"));
            assert!(
                message.contains("team")
                    || message.contains("timeout_ms")
                    || message.contains("phase-lead")
            );
            assert!(message.contains("atm-bd start"));
        }
    }

    #[test]
    fn malformed_profile_is_rejected() {
        let mut input = config_value();
        input["plugin"]["profile"] = Value::String("not-an-entry-point".to_owned());
        assert_eq!(
            PhaseConfig::parse(input).unwrap_err().id,
            ErrorId::PhaseConfigInvalid
        );
    }

    #[test]
    fn command_hook_name_is_rejected() {
        let mut input = config_value();
        input["hooks"][0]["name"] = Value::String("atm-bd.start".to_owned());
        let refusal = PhaseConfig::parse(input).unwrap_err();
        assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
        assert!(refusal
            .message(Some(crate::hook::Hook::Start))
            .contains("task hook"));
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
[[hooks]]
name = "task.assign"
module = "atm_bd_lite.hooks.assign"
timeout_ms = 2500
[[cron]]
name = "lite"
expression = "*/5 * * * *"
module = "atm_bd_lite.cron"
stop = "atm cron stop lite"
[plugin]
profile = "atm_bd_lite:PhaseProfile"
setting = "opaque"
"#,
        )
        .unwrap();
        let config = load_phase_config(&path).unwrap();
        assert_eq!(config.plugin.profile.package, "atm_bd_lite");
        assert_eq!(config.phase_lead, "quality-owner");
        assert_eq!(config.plugin.settings.0["setting"], "opaque");
    }
}
