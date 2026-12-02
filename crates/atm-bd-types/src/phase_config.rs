//! Pure parser and validator for the shared fields of `.atm-bd/phase-<phase>.toml`.
use std::collections::BTreeMap;

use serde::Deserialize;

use crate::hook::{Ctx, ErrorId, Refusal};

/// The plug-in package and class, written as `package:Class` in `[plugin].profile`.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PluginEntryPoint {
    pub package: String,
    pub class: String,
}

/// One hook registration declared by the phase.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PhaseHook {
    pub name: String,
    pub module: String,
    pub timeout_ms: u64,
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
#[derive(Clone, Debug, PartialEq)]
pub struct PhaseConfig {
    pub phase: String,
    pub team: String,
    pub profile: PluginEntryPoint,
    pub hooks: Vec<PhaseHook>,
    pub cron: Vec<PhaseCron>,
    pub external_repo: Option<String>,
    /// The `[plugin]` table without its reserved `profile` entry.
    pub plugin: BTreeMap<String, toml::Value>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RawPhaseConfig {
    phase: String,
    team: String,
    plugin: BTreeMap<String, toml::Value>,
    hooks: Vec<PhaseHook>,
    cron: Vec<PhaseCron>,
    #[serde(default)]
    external_repo: Option<String>,
}

impl PhaseConfig {
    /// Parse and validate shared fields. No filesystem or process access occurs.
    pub fn parse(input: &str) -> Result<Self, Refusal> {
        let mut raw: RawPhaseConfig =
            toml::from_str(input).map_err(|error| invalid(error.to_string()))?;

        validate_non_empty("phase", &raw.phase)?;
        validate_non_empty("team", &raw.team)?;
        let profile = raw
            .plugin
            .remove("profile")
            .and_then(|value| value.as_str().map(str::to_owned))
            .ok_or_else(|| invalid("[plugin].profile must be \"package:Class\""))?;
        let (package, class) = profile
            .split_once(':')
            .filter(|(package, class)| {
                valid_package(package.trim()) && valid_identifier(class.trim())
            })
            .ok_or_else(|| invalid("[plugin].profile must be \"package:Class\""))?;
        let entry = PluginEntryPoint {
            package: package.trim().to_owned(),
            class: class.trim().to_owned(),
        };

        for (index, hook) in raw.hooks.iter().enumerate() {
            validate_non_empty(&format!("hooks[{index}].name"), &hook.name)?;
            validate_non_empty(&format!("hooks[{index}].module"), &hook.module)?;
            if hook.timeout_ms == 0 {
                return Err(invalid(format!(
                    "hooks[{index}].timeout_ms must be greater than zero"
                )));
            }
        }
        for (index, cron) in raw.cron.iter().enumerate() {
            validate_non_empty(&format!("cron[{index}].name"), &cron.name)?;
            validate_non_empty(&format!("cron[{index}].expression"), &cron.expression)?;
            validate_non_empty(&format!("cron[{index}].module"), &cron.module)?;
            validate_non_empty(&format!("cron[{index}].stop"), &cron.stop)?;
        }

        Ok(Self {
            phase: raw.phase,
            team: raw.team,
            profile: entry,
            hooks: raw.hooks,
            cron: raw.cron,
            external_repo: raw.external_repo,
            plugin: raw.plugin,
        })
    }
}

fn validate_non_empty(field: &str, value: &str) -> Result<(), Refusal> {
    if value.trim().is_empty() {
        Err(invalid(format!("{field} must be non-empty")))
    } else {
        Ok(())
    }
}

fn valid_package(package: &str) -> bool {
    !package.is_empty() && package.split('.').all(valid_identifier)
}

fn valid_identifier(identifier: &str) -> bool {
    let mut chars = identifier.chars();
    matches!(chars.next(), Some('_' | 'a'..='z' | 'A'..='Z'))
        && chars.all(|ch| matches!(ch, '_' | 'a'..='z' | 'A'..='Z' | '0'..='9'))
}

fn invalid(cause: impl Into<String>) -> Refusal {
    Refusal::new(ErrorId::PhaseConfigInvalid).with("cause", Ctx::One(cause.into()))
}

/// Format a phase config error with the standard start-command fix row.
#[cfg(test)]
fn phase_config_error_message(refusal: &Refusal) -> String {
    refusal.message_for(None, Some(crate::hook::Command::Start))
}

#[cfg(test)]
mod tests {
    use super::*;

    const CONFIG: &str = r#"
phase = "lite"
team = "atm-bd"
external_repo = "/work/main"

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
setting = "owned by the plugin"
count = 3
"#;

    #[test]
    fn parses_shared_fields_and_preserves_plugin_table_without_profile() {
        let config = PhaseConfig::parse(CONFIG).unwrap();
        assert_eq!(config.phase, "lite");
        assert_eq!(config.team, "atm-bd");
        assert_eq!(config.profile.package, "atm_bd_lite");
        assert_eq!(config.profile.class, "PhaseProfile");
        assert_eq!(config.hooks[0].name, "task.assign");
        assert_eq!(config.cron[0].stop, "atm cron stop lite");
        assert_eq!(config.external_repo.as_deref(), Some("/work/main"));
        assert_eq!(
            config.plugin["setting"].as_str(),
            Some("owned by the plugin")
        );
        assert_eq!(config.plugin["count"].as_integer(), Some(3));
        assert!(!config.plugin.contains_key("profile"));
    }

    #[test]
    fn external_repo_is_optional() {
        let without = CONFIG.replace("external_repo = \"/work/main\"\n", "");
        assert_eq!(PhaseConfig::parse(&without).unwrap().external_repo, None);
    }

    #[test]
    fn missing_team_and_hook_timeout_are_standard_config_refusals() {
        for input in [
            CONFIG.replace("team = \"atm-bd\"\n", ""),
            CONFIG.replace("timeout_ms = 2500\n", ""),
        ] {
            let refusal = PhaseConfig::parse(&input).unwrap_err();
            assert_eq!(refusal.id, ErrorId::PhaseConfigInvalid);
            let message = phase_config_error_message(&refusal);
            assert!(message.starts_with("PHASE_CONFIG_INVALID:"));
            assert!(message.contains("Invalid phase config"));
            assert!(message.contains("team") || message.contains("timeout_ms"));
            assert!(message.contains("atm-bd start"));
        }
    }

    #[test]
    fn malformed_profile_is_rejected() {
        let input = CONFIG.replace("atm_bd_lite:PhaseProfile", "not-an-entry-point");
        assert_eq!(
            PhaseConfig::parse(&input).unwrap_err().id,
            ErrorId::PhaseConfigInvalid
        );
    }
}
