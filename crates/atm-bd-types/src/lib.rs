//! atm-bd framework contract, split at the boundary.
//! `plugin`: what a profile plug-in may use: read-only facts, `Params`, the `Action`s its cron `decide` returns
//! (`PhaseProfile`), the task-hook types, and the `Profile` manifest. A plug-in decides every meaningful operator state change.
//! `framework`: the same for every profile: policy loading, the decision record, the view, executor outcomes,
//! ports, the hook Errors tables. The framework executes decisions; it never makes one. This crate names no profile.
pub mod bead_schema;
mod hook;
pub mod identity;
mod phase_config;
mod wire;

pub mod framework;
pub mod plugin;

#[cfg(feature = "python")]
mod python;
