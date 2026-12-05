set shell := ["bash", "-cu"]

lint:
    cargo fmt --all --check
    cargo clippy --all-targets -- -D warnings
    cargo clippy --all-targets --features python -- -D warnings
    cd crates/atm-bd-types && uv run --frozen --no-editable ruff check .

test:
    cargo test -p atm-bd-types

wheel-test:
    cd crates/atm-bd-types && uv run --frozen --no-editable maturin build --features python --out dist
    cd crates/atm-bd-types && uv run --frozen --no-editable pytest -q
    cd crates/atm-bd-types && uv run --frozen --no-editable pyright

diagram-pages *args:
    python3 scripts/gen_diagram_pages.py {{args}}
