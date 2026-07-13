from pathlib import Path

import tomllib

from paper_pilot.integration.schema import load_schema


def test_project_uses_src_layout() -> None:
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))

    assert Path("src/paper_pilot").is_dir()
    assert not Path("paper_pilot/__init__.py").exists()
    assert pyproject["tool"]["setuptools"]["packages"]["find"]["where"] == ["src"]
    assert pyproject["tool"]["pytest"]["ini_options"]["pythonpath"] == ["src"]


def test_integration_docs_and_packaged_schemas_exist() -> None:
    root = Path(__file__).resolve().parents[1]

    assert (root / "docs" / "INTEGRATION_SNAPSHOT.md").exists()
    assert "INTEGRATION_SNAPSHOT.md" in (root / "README.md").read_text(encoding="utf-8")
    assert load_schema("manifest")["$schema"] == "https://json-schema.org/draft/2020-12/schema"
