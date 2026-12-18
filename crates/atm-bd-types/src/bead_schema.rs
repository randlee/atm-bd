//! Reference schema for the shared bead contract.
use schemars::{schema_for, JsonSchema};
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::BTreeMap;

type Extra = BTreeMap<String, Value>;

macro_rules! group {
    ($name:ident { $($field:ident : $ty:ty),* $(,)? }) => {
        #[derive(Clone, Debug, Default, Deserialize, Serialize, JsonSchema)]
        pub struct $name {
            $(pub $field: Option<$ty>,)*
            #[serde(flatten)]
            pub extra: Extra,
        }
    };
}

#[derive(Clone, Debug, Deserialize, Serialize, JsonSchema)]
#[serde(rename_all = "lowercase")]
pub enum Difficulty {
    Hard,
    Normal,
    Fast,
}

#[derive(Clone, Debug, Deserialize, Serialize, JsonSchema)]
#[serde(rename_all = "lowercase")]
pub enum Severity {
    Blocking,
    Important,
    Minor,
}

group!(Branch {
    branch: String,
    pr_target: String,
    base: String,
    worktree: String
});
group!(Work {
    difficulty: Difficulty,
    line_budget: i64
});
group!(Sprint { requirements: Vec<String>, adrs: Vec<String>, acceptance_criteria: String });
group!(Review {
    checked_bead: String,
    round: std::num::NonZeroU64,
    dev_bead: String
});
group!(Finding {
    severity: Severity,
    reviewer: String,
    found_at_commit: String,
    finding_ref: String
});
group!(Root {
    integration_branch: String
});
group!(Layer {
    branch: String,
    pr: i64,
    head: String,
    base: String,
    linked: bool
});
group!(Stack { trunk: String, stack_number: i64, layers: Vec<Layer> });

#[derive(Clone, Debug, Default, Deserialize, Serialize, JsonSchema)]
pub struct Dependency {
    #[serde(rename = "type", alias = "dependency_type")]
    pub kind: Option<String>,
    #[serde(alias = "id")]
    pub depends_on_id: Option<String>,
    #[serde(flatten)]
    pub extra: Extra,
}

group!(Metadata {
    phase: String, branch: String, pr_target: String, base: String, worktree: String,
    difficulty: Difficulty, line_budget: i64, requirements: Vec<String>, adrs: Vec<String>,
    acceptance_criteria: String, checked_bead: String, round: std::num::NonZeroU64, dev_bead: String,
    severity: Severity, reviewer: String, found_at_commit: String, finding_ref: String,
    integration_branch: String, trunk: String, stack_number: i64, layers: Vec<Layer>
});

#[derive(Clone, Debug, Deserialize, Serialize, JsonSchema)]
pub struct Bead {
    pub id: String,
    pub title: Option<String>,
    pub status: Option<String>,
    pub labels: Option<Vec<String>>,
    pub assignee: Option<String>,
    pub dependencies: Option<Vec<Dependency>>,
    pub metadata: Option<Metadata>,
    pub acceptance_criteria: Option<String>,
    #[serde(flatten)]
    pub extra: Extra,
}

fn add_dependency_aliases(schema: &mut Value) {
    for (canonical, alias) in [("type", "dependency_type"), ("depends_on_id", "id")] {
        let mut property = schema["properties"][canonical].clone();
        property["x-validation-aliases"] = json!([canonical, alias]);
        schema["properties"][canonical] = property.clone();
        schema["properties"][alias] = property;
    }
}

/// Generate the individual JSON Schemas from their Rust types.
pub fn schemas() -> Value {
    let mut dependency = serde_json::to_value(schema_for!(Dependency)).expect("schema serializes");
    let mut bead = serde_json::to_value(schema_for!(Bead)).expect("schema serializes");
    add_dependency_aliases(&mut dependency);
    add_dependency_aliases(&mut bead["definitions"]["Dependency"]);
    json!({
        "Bead": bead, "Branch": schema_for!(Branch), "Work": schema_for!(Work),
        "Sprint": schema_for!(Sprint), "Review": schema_for!(Review), "Finding": schema_for!(Finding),
        "Root": schema_for!(Root), "Stack": schema_for!(Stack), "Layer": schema_for!(Layer),
        "Metadata": schema_for!(Metadata), "Dependency": dependency,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn id_only_and_unknown_keys_are_preserved() {
        let bead: Bead =
            serde_json::from_value(json!({"id": "phase.1", "future": {"value": 1}})).unwrap();
        assert_eq!(bead.extra["future"], json!({"value": 1}));
        assert!(serde_json::from_value::<Bead>(json!({})).is_err());
    }

    #[test]
    fn dependency_accepts_both_frozen_spellings() {
        for value in [
            json!({"type": "blocks", "depends_on_id": "p.1"}),
            json!({"dependency_type": "blocks", "id": "p.1"}),
        ] {
            let dependency: Dependency = serde_json::from_value(value).unwrap();
            assert_eq!(dependency.kind.as_deref(), Some("blocks"));
            assert_eq!(dependency.depends_on_id.as_deref(), Some("p.1"));
        }
    }
}
