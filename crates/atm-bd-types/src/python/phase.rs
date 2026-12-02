//! Python entry point for the pure phase config parser.
use pyo3::prelude::*;

use super::either;
use super::records::PyPhaseConfig;
use crate::plugin::PhaseConfig;

#[pyfunction]
pub(crate) fn parse_phase_config<'py>(py: Python<'py>, text: &str) -> PyResult<Bound<'py, PyAny>> {
    either(py, PhaseConfig::parse(text).map(PyPhaseConfig))
}
