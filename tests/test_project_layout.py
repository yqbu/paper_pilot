from pathlib import Path

import tomllib


def test_project_uses_src_layout() -> None:
    pyproject = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))

    assert Path("src/paper_pilot").is_dir()
    assert not Path("paper_pilot/__init__.py").exists()
    assert pyproject["tool"]["setuptools"]["packages"]["find"]["where"] == ["src"]
    assert pyproject["tool"]["pytest"]["ini_options"]["pythonpath"] == ["src"]
