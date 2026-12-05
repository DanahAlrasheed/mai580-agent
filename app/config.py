"""Stage 16: versioned configuration.
The values that the improvement loop may change live in config/vNNN.json, not in the code: the agent prompt, the router
prompt, how many passages retrieval returns (retrieval_k) and how many retries the reflection loop may use (max_retries).
config/active.json says which version is live. The nodes ask this module for the value every time they run, and use the
constant in the code only when no configuration is active (the stages before 16, and the tests).

The active configuration is process-wide on purpose: it is one running system. An offline run that needs two versions in
the same process (the improvement loop) switches it with `use(config)` and evaluates one version at a time."""
import contextlib
import json
import re
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
FIELDS = ("agent_prompt", "router_prompt", "retrieval_k", "max_retries")

_active: dict = {}


def version_path(version: str) -> Path:
    if not re.fullmatch(r"v\d{3}|candidate", version):
        raise ValueError(f"'{version}' is not a version name (v001, v002, ... or candidate)")
    return Path(CONFIG_DIR) / f"{version}.json"


def load(version: str) -> dict:
    return json.loads(version_path(version).read_text(encoding="utf-8"))


def versions() -> list[str]:
    return sorted(p.stem for p in Path(CONFIG_DIR).glob("v[0-9][0-9][0-9].json"))


def next_version() -> str:
    nums = [int(v[1:]) for v in versions()]
    return f"v{(max(nums) if nums else 0) + 1:03d}"


def active_version() -> str | None:
    p = Path(CONFIG_DIR) / "active.json"
    return json.loads(p.read_text(encoding="utf-8"))["version"] if p.exists() else None


def set_active_version(version: str) -> None:
    version_path(version)                                   # validates the name
    (Path(CONFIG_DIR) / "active.json").write_text(json.dumps({"version": version}, indent=2) + "\n", encoding="utf-8")


def load_active() -> dict:
    v = active_version()
    return load(v) if v else {}


def activate(config: dict | None) -> None:
    global _active
    _active = dict(config or {})


def get(key: str, default=None):
    return _active.get(key, default)


@contextlib.contextmanager
def use(config: dict | None):
    """Run a block with another configuration, then put the previous one back."""
    global _active
    previous = _active
    _active = dict(config or {})
    try:
        yield
    finally:
        _active = previous
