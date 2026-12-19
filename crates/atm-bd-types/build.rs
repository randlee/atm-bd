use std::{env, fs, path::Path};

fn copy_tree(source: &Path, target: &Path) -> std::io::Result<()> {
    fs::create_dir_all(target)?;
    for entry in fs::read_dir(source)? {
        let entry = entry?;
        let name = entry.file_name();
        if name == "tests" || name == "diagrams" || name == "__pycache__" {
            continue;
        }
        let path = entry.path();
        let dest = target.join(name);
        if path.is_dir() {
            copy_tree(&path, &dest)?;
        } else if path.is_file() {
            fs::copy(path, dest)?;
        }
    }
    Ok(())
}

fn main() {
    let crate_dir = Path::new(env!("CARGO_MANIFEST_DIR"));
    let checkout_source = crate_dir.join("../../plugins/atm-bd-lite");
    let source = if checkout_source.is_dir() {
        checkout_source
    } else {
        crate_dir.join("lite-source")
    };
    println!("cargo:rerun-if-changed={}", source.display());
    if env::var_os("CARGO_FEATURE_PYTHON").is_some() {
        let target = Path::new(&env::var_os("OUT_DIR").unwrap()).join("atm-bd-lite");
        if target.exists() {
            fs::remove_dir_all(&target).expect("remove stale wheel assets");
        }
        copy_tree(&source, &target).expect("copy lite plugin for wheel");
        fs::create_dir_all(target.join("diagrams")).expect("create hook specs directory");
        for spec in fs::read_dir(source.join("diagrams")).expect("read lite hook specs") {
            let spec = spec.expect("read lite hook spec").path();
            if spec.extension().is_some_and(|ext| ext == "yaml") {
                fs::copy(
                    &spec,
                    target.join("diagrams").join(spec.file_name().unwrap()),
                )
                .expect("copy lite hook spec");
            }
        }
        // Lite ships in this wheel, so its profile version is the wheel's.
        let manifest = Path::new(&env::var_os("OUT_DIR").unwrap()).join("assets");
        if manifest.exists() {
            fs::remove_dir_all(&manifest).expect("remove stale lite profile dir");
        }
        fs::create_dir_all(&manifest).expect("create lite profile dir");
        // REQ-ABD-0046: roles register at the package's assets/roles.toml, never inside the installed skill.
        for name in ["roles.toml", "roles"] {
            fs::rename(target.join(name), manifest.join(name)).expect("move lite roles to assets/");
        }
        // The installed SKILL.md carries the wheel's version, like profile.toml.
        let skill = target.join("SKILL.md");
        let text = fs::read_to_string(&skill).expect("read lite SKILL.md");
        let stamped: Vec<String> = text
            .lines()
            .map(|line| {
                if line.starts_with("version: ") {
                    format!("version: {}", env!("CARGO_PKG_VERSION"))
                } else {
                    line.to_string()
                }
            })
            .collect();
        fs::write(&skill, stamped.join("\n") + "\n").expect("stamp lite SKILL.md version");
        let text = format!(
            "name = \"atm-bd-lite\"\nversion = \"{}\"\nlanguages = []\n",
            env!("CARGO_PKG_VERSION")
        );
        fs::write(manifest.join("profile.toml"), text).expect("write lite profile.toml");
    }
}
