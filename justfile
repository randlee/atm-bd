set shell := ["bash", "-cu"]

lint:
    cargo fmt --all --check
    cargo clippy --all-targets -- -D warnings
    cargo clippy --all-targets --features python -- -D warnings
    uv run --frozen --no-editable ruff check --config python/ruff.toml python
    uv run --frozen --no-editable ruff check --config tests/ruff.toml tests

test:
    cargo test -p atm-bd-types

wheel-test:
    uv run --frozen --no-editable maturin build --manifest-path crates/atm-bd-types/Cargo.toml --features python --out dist
    uv run --frozen --no-editable pytest -q
    uv run --frozen --no-editable pyright python/atm_bd

diagram-pages *args:
    python3 scripts/gen_diagram_pages.py {{args}}
