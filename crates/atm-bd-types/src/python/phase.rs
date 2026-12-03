//! Python entry point for loading and validating a phase config.
use pyo3::prelude::*;

use super::either;
use super::records::PyPhaseConfig;
use crate::phase_config::load_phase_config;

#[pyfunction(name = "load_phase_config")]
pub(crate) fn load_phase_config_py<'py>(
    py: Python<'py>,
    path: &str,
) -> PyResult<Bound<'py, PyAny>> {
    either(py, load_phase_config(path).map(PyPhaseConfig))
}
