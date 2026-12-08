use std::{env, fs, path::Path};

fn copy_tree(source: &Path, target: &Path) -> std::io::Result<()> {
    fs::create_dir_all(target)?;
    for entry in fs::read_dir(source)? {
        let entry = entry?;
        let name = entry.file_name();
        if name == "__pycache__" {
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
        let out_dir = env::var_os("OUT_DIR").unwrap();
        let profile_root = Path::new(&out_dir);
        let target = profile_root.join("atm-bd-lite");
        if target.exists() {
            fs::remove_dir_all(&target).expect("remove stale wheel assets");
        }
        for directory in [
            "formulas",
            "diagrams",
            "tests",
            "scripts",
            "templates",
            "skills",
        ] {
            let stale = profile_root.join(directory);
            if stale.exists() {
                fs::remove_dir_all(stale).expect("remove stale compiler assets");
            }
        }
        copy_tree(&source, &target).expect("copy lite plugin for wheel");
        for directory in ["formulas", "diagrams", "tests", "scripts", "templates"] {
            let input = source.join(directory);
            if input.is_dir() {
                copy_tree(&input, &profile_root.join(directory)).expect("copy lite compiler files");
            }
        }
        let skill = profile_root.join("skills/atm-bd-lite");
        for (input, output) in [
            (source.join("templates"), skill.join("templates")),
            (source.join("scripts"), skill.join("scripts")),
            (
                source.join("skills/atm-bd-lite/scripts"),
                skill.join("scripts"),
            ),
            (
                crate_dir.join("python/atm_bd/compile/bin"),
                profile_root.join("bin"),
            ),
        ] {
            if input.is_dir() {
                copy_tree(&input, &output).expect("copy lite skill compiler files");
            }
        }
        for file in ["policy.toml", "roles.toml"] {
            let input = source.join(file);
            if input.is_file() {
                fs::copy(input, skill.join(file)).expect("copy lite skill settings");
            }
        }
        for file in ["profile.toml", "policy.toml", "roles.toml"] {
            let input = source.join(file);
            if input.is_file() {
                fs::copy(input, profile_root.join(file)).expect("copy lite profile metadata");
            }
        }
        // Lite ships in this wheel, so its profile version is the wheel's.
        let manifest = Path::new(&env::var_os("OUT_DIR").unwrap()).join("assets");
        fs::create_dir_all(&manifest).expect("create lite profile dir");
        let text = format!(
            "name = \"atm-bd-lite\"\nversion = \"{}\"\nlanguages = []\n",
            env!("CARGO_PKG_VERSION")
        );
        fs::write(manifest.join("profile.toml"), text).expect("write lite profile.toml");
    }
}
