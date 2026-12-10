# Profile compiler in CI

Run the compiler from the profile repository root, where its source lives under
`plugins/`. Once the profile passes, make this job a required check. Replace
`<your-profile>` with the profile name in the step and artifact path.
The install-and-compile step is one shell line:

```yaml
- name: Compile profile
  run: export PATH="$(dirname "$(rustup which cargo)"):$PATH"; export HOME="$(mktemp -d)" ATM_HOME="$(mktemp -d)"; python -m pip install 'atm-bd @ git+https://github.com/randlee/atm-bd.git@develop#subdirectory=crates/atm-bd-types' pytest && atm-bd compile '<your-profile>' </dev/null
```

The runner must have Python 3.11+, a rustup-managed Rust toolchain, and Git to
build atm-bd from the source checkout, plus `atm`, `sc-compose`, `jq` and `uvx` on `PATH`. Provision any
additional dependencies required by the profile's tests. The PATH adjustment
selects the installed Rust binaries before switching to the temporary HOME. `uvx` obtains `yq`
and `check-jsonschema`; their first use needs network access. The example uses
`develop` while the stable distribution is being prepared; pin an approved
commit or stable distribution in a production workflow.

Upload the report even if compilation fails:

```yaml
- uses: actions/upload-artifact@v4
  if: always()
  with:
    name: compiler-report
    path: site/reports/compiler/<your-profile>/compiler-report.html
    if-no-files-found: warn
```

The stable file contains the same report as the versioned
`compiler-report-<major>-<minor>-<patch>.html` beside it. Any compiler issue or
compiler error gives a nonzero exit status. An error before report generation
can leave no artifact; consult the job log in that case.
