"""Assemble the bfrpg-data Python package in dist/pypi/.

Ships the data files, the generated pydantic models (from gen_types.py), and
a load_monsters() helper. Only runtime dependency is pydantic.

Run after build.py and gen_types.py. Usage: uv run python build/gen_pypi.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
PKG = DIST / "pypi"


INIT_PY = '''"""Basic Fantasy RPG monster dataset.

>>> from bfrpg_data import load_monsters, load_bestiary
>>> monsters = load_monsters()          # list[Monster]
>>> raw = load_bestiary()               # {"meta": ..., "data": [...]}
"""

from __future__ import annotations

import json
from importlib import resources

from .models import Monster

__all__ = ["Monster", "load_bestiary", "load_monsters"]


def load_bestiary() -> dict:
    """The full envelope-wrapped dataset as plain dicts."""
    with resources.files(__package__).joinpath("data/bestiary.json").open(
        encoding="utf-8"
    ) as f:
        return json.load(f)


def load_monsters() -> list[Monster]:
    """All monster records as validated pydantic models."""
    return [Monster.model_validate(r) for r in load_bestiary()["data"]]
'''


def main() -> int:
    version = (ROOT / "VERSION").read_text().strip()
    if PKG.exists():
        shutil.rmtree(PKG)
    src = PKG / "src" / "bfrpg_data"
    (src / "data").mkdir(parents=True)

    shutil.copy(DIST / "types" / "models.py", src / "models.py")
    shutil.copy(DIST / "bestiary.json", src / "data" / "bestiary.json")
    (src / "__init__.py").write_text(INIT_PY)
    (src / "py.typed").write_text("")
    shutil.copy(ROOT / "LICENSE.data", PKG / "LICENSE")
    shutil.copy(ROOT / "ATTRIBUTION.md", PKG / "ATTRIBUTION.md")

    pyproject = f'''[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "bfrpg-data"
version = "{version}"
description = "Basic Fantasy RPG monster dataset with generated pydantic models"
readme = "README.md"
license = {{file = "LICENSE"}}
requires-python = ">=3.11"
dependencies = ["pydantic>=2.0"]
keywords = ["bfrpg", "basic-fantasy", "rpg", "monsters", "bestiary", "dataset", "osr"]

[project.urls]
Homepage = "https://github.com/BlairCurrey/bfrpg-data"

[tool.hatch.build.targets.wheel]
packages = ["src/bfrpg_data"]
'''
    (PKG / "pyproject.toml").write_text(pyproject)

    readme = f"""# bfrpg-data

Basic Fantasy RPG monster dataset ({version}) with generated pydantic models.

> This is an unofficial community project, not affiliated with or endorsed by
> the Basic Fantasy Project or Chris Gonnerman.

```python
from bfrpg_data import load_monsters

monsters = load_monsters()
dragons = [m for m in monsters if m.family and m.family.id == "dragon"]
```

See the [project README](https://github.com/BlairCurrey/bfrpg-data) for
formats, schema, and attribution requirements. Licensing is per source book
(core records CC BY-SA 4.0, Field Guide records OGL 1.0a) — see LICENSE and
ATTRIBUTION.md.
"""
    (PKG / "README.md").write_text(readme)
    print(f"assembled dist/pypi ({version})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
