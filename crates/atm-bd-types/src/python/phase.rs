//! Python binding for the pure phase config parser.
use std::collections::BTreeMap;

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use super::either;
use crate::plugin::PhaseConfig;

#[pyclass(
    eq,
    frozen,
    from_py_object,
    name = "PhaseConfig",
    module = "atm_bd_types"
)]
#[derive(Clone, Debug, PartialEq)]
pub(crate) struct PyPhaseConfig(pub(crate) PhaseConfig);

pub(crate) const PHASE_CONFIG_STUB: &str = r#"@typing.final
class PhaseConfig:
    @property
    def phase(self) -> str: ...
    @property
    def team(self) -> str: ...
    @property
    def profile_package(self) -> str: ...
    @property
    def profile_class(self) -> str: ...
    @property
    def hooks(self) -> list[dict[str, str | int]]: ...
    @property
    def cron(self) -> list[dict[str, str]]: ...
    @property
    def external_repo(self) -> str | None: ...
    @property
    def plugin(self) -> dict[str, object]: ...

def parse_phase_config(text: str) -> PhaseConfig | Refusal:
    r"""Parse shared phase fields; invalid fields return PHASE_CONFIG_INVALID."""
"#;

fn toml_value_to_py<'py>(py: Python<'py>, value: &toml::Value) -> PyResult<Bound<'py, PyAny>> {
    match value {
        toml::Value::String(value) => Ok(value.into_pyobject(py)?.into_any()),
        toml::Value::Integer(value) => Ok(value.into_pyobject(py)?.into_any()),
        toml::Value::Float(value) => Ok(value.into_pyobject(py)?.into_any()),
        toml::Value::Boolean(value) => Ok(value.into_pyobject(py)?.to_owned().into_any()),
        toml::Value::Datetime(value) => {
            let text = value.to_string();
            let datetime = PyModule::import(py, "datetime")?;
            let type_name = if text.contains('T') {
                "datetime"
            } else if text.contains('-') {
                "date"
            } else {
                "time"
            };
            Ok(datetime
                .getattr(type_name)?
                .call_method1("fromisoformat", (text,))?)
        }
        toml::Value::Array(values) => {
            let values = values
                .iter()
                .map(|value| toml_value_to_py(py, value))
                .collect::<PyResult<Vec<_>>>()?;
            Ok(PyList::new(py, values)?.into_any())
        }
        toml::Value::Table(values) => {
            let dict = PyDict::new(py);
            for (key, value) in values {
                dict.set_item(key, toml_value_to_py(py, value)?)?;
            }
            Ok(dict.into_any())
        }
    }
}

fn value_map_to_py<'py>(
    py: Python<'py>,
    values: &BTreeMap<String, toml::Value>,
) -> PyResult<Bound<'py, PyDict>> {
    let dict = PyDict::new(py);
    for (key, value) in values {
        dict.set_item(key, toml_value_to_py(py, value)?)?;
    }
    Ok(dict)
}

#[pymethods]
impl PyPhaseConfig {
    #[getter]
    fn phase(&self) -> &str {
        &self.0.phase
    }
    #[getter]
    fn team(&self) -> &str {
        &self.0.team
    }
    #[getter]
    fn profile_package(&self) -> &str {
        &self.0.profile.package
    }
    #[getter]
    fn profile_class(&self) -> &str {
        &self.0.profile.class
    }
    #[getter]
    fn hooks(&self, py: Python<'_>) -> PyResult<Vec<Py<PyDict>>> {
        self.0
            .hooks
            .iter()
            .map(|hook| {
                let dict = PyDict::new(py);
                dict.set_item("name", &hook.name)?;
                dict.set_item("module", &hook.module)?;
                dict.set_item("timeout_ms", hook.timeout_ms)?;
                Ok(dict.unbind())
            })
            .collect()
    }
    #[getter]
    fn cron(&self, py: Python<'_>) -> PyResult<Vec<Py<PyDict>>> {
        self.0
            .cron
            .iter()
            .map(|cron| {
                let dict = PyDict::new(py);
                dict.set_item("name", &cron.name)?;
                dict.set_item("expression", &cron.expression)?;
                dict.set_item("module", &cron.module)?;
                dict.set_item("stop", &cron.stop)?;
                Ok(dict.unbind())
            })
            .collect()
    }
    #[getter]
    fn external_repo(&self) -> Option<&str> {
        self.0.external_repo.as_deref()
    }
    #[getter]
    fn plugin<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        value_map_to_py(py, &self.0.plugin)
    }
    fn __repr__(&self) -> String {
        format!(
            "PhaseConfig(phase={:?}, team={:?})",
            self.0.phase, self.0.team
        )
    }
}

#[pyfunction]
pub(crate) fn parse_phase_config<'py>(py: Python<'py>, text: &str) -> PyResult<Bound<'py, PyAny>> {
    either(py, PhaseConfig::parse(text).map(PyPhaseConfig))
}
