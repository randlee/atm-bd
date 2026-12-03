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
    pub hooks: Vec<PhaseHook>,
    pub cron: Vec<PhaseCron>,
    #[serde(default)]
    pub external_repo: Option<String>,
    pub plugin: Plugin,
}

impl PhaseConfig {
    /// Parse and validate shared fields. No filesystem or process access occurs.
    pub fn parse(input: Value) -> Result<Self, Refusal> {
        serde_json::from_value(input).map_err(|error| invalid(error.to_string()))
    }
}

/// Load a TOML phase file through sc-config, then validate its shared fields.
pub fn load_phase_config(path: impl AsRef<Path>) -> Result<PhaseConfig, Refusal> {
    let value: Value = sc_config::Layers::new()
        .push(sc_config::FileSource::new(path.as_ref()))
        .load()
        .map_err(|error| invalid(error.to_string()))?;
    PhaseConfig::parse(value)
}

fn invalid(cause: impl Into<String>) -> Refusal {
    Refusal::new(ErrorId::PhaseConfigInvalid).with("cause", Ctx::One(cause.into()))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn config_value() -> Value {
        serde_json::json!({
            "phase": "lite",
            "team": "atm-bd",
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
    fn missing_team_and_hook_timeout_are_standard_config_refusals() {
        let mut missing_team = config_value();
        missing_team.as_object_mut().unwrap().remove("team");
        let mut missing_timeout = config_value();
        missing_timeout["hooks"][0]
            .as_object_mut()
            .unwrap()
            .remove("timeout_ms");
        for input in [missing_team, missing_timeout] {
            let refusal = PhaseConfig::parse(input).unwrap_err();
            assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
            let message = refusal.message(Some(crate::hook::Hook::Start));
            assert!(message.starts_with("PHASE_CONFIG_INVALID:"));
            assert!(message.contains("Invalid phase config"));
            assert!(message.contains("team") || message.contains("timeout_ms"));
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
        assert_eq!(config.plugin.settings.0["setting"], "opaque");
    }
}
