//! Python entry point for loading and validating a phase config.
use pyo3::prelude::*;

use super::either;
use super::records::PyPhaseConfig;
use crate::phase_config::{load_phase_config, load_phase_config_legacy};

#[pyfunction(name = "load_phase_config")]
#[pyo3(signature = (path, *, allow_missing_phase_lead=false))]
pub(crate) fn load_phase_config_py<'py>(
    py: Python<'py>,
    path: &str,
    allow_missing_phase_lead: bool,
) -> PyResult<Bound<'py, PyAny>> {
    let result = if allow_missing_phase_lead {
        load_phase_config_legacy(path)
    } else {
        load_phase_config(path)
    };
    either(py, result.map(PyPhaseConfig))
}
