from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List

import yaml

from pii_rag.config import settings


class PiiPolicyError(RuntimeError):
    pass


@dataclass(frozen=True)
class PiiTypePolicy:
    name: str
    pattern: re.Pattern[str]
    normalize: str


_FLAG_MAP: Dict[str, int] = {
    "IGNORECASE": re.IGNORECASE,
    "MULTILINE": re.MULTILINE,
    "DOTALL": re.DOTALL,
    "ASCII": re.ASCII,
}


def _resolve_policy_dir() -> Path:
    configured = Path(settings.pii_policy_dir)
    if configured.is_absolute():
        return configured

    repo_relative = Path.cwd() / configured
    if repo_relative.exists():
        return repo_relative

    return Path(__file__).resolve().parent / "policies"


def _compile_flags(raw_flags: Iterable[str]) -> int:
    compiled = 0
    for raw in raw_flags:
        flag_name = str(raw).strip().upper()
        if flag_name not in _FLAG_MAP:
            raise PiiPolicyError(f"Unsupported regex flag in policy: {flag_name}")
        compiled |= _FLAG_MAP[flag_name]
    return compiled


def _load_yaml(path: Path) -> dict:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise PiiPolicyError(f"Failed to read PII policy file {path}: {exc}") from exc

    if data is None:
        return {}
    if not isinstance(data, dict):
        raise PiiPolicyError(f"Policy file must contain a mapping object: {path}")
    return data


def load_pii_policies() -> List[PiiTypePolicy]:
    policy_dir = _resolve_policy_dir()
    if not policy_dir.exists():
        raise PiiPolicyError(f"PII policy directory does not exist: {policy_dir}")

    yaml_files = sorted(policy_dir.glob("*.yml")) + sorted(policy_dir.glob("*.yaml"))
    if not yaml_files:
        raise PiiPolicyError(f"No YAML policy files found in: {policy_dir}")

    policies: List[PiiTypePolicy] = []
    seen_names: set[str] = set()

    for file_path in yaml_files:
        content = _load_yaml(file_path)
        items = content.get("types", [])
        if not isinstance(items, list):
            raise PiiPolicyError(f"'types' must be a list in policy file: {file_path}")

        for item in items:
            if not isinstance(item, dict):
                raise PiiPolicyError(f"Each policy type must be an object in: {file_path}")

            enabled = bool(item.get("enabled", True))
            if not enabled:
                continue

            raw_name = item.get("name")
            raw_pattern = item.get("pattern")
            if not raw_name or not raw_pattern:
                raise PiiPolicyError(
                    f"Policy type requires 'name' and 'pattern' fields in: {file_path}"
                )

            name = str(raw_name).strip().upper()
            if name in seen_names:
                raise PiiPolicyError(f"Duplicate policy name '{name}' across YAML policy files")

            flags = _compile_flags(item.get("flags", []))
            try:
                compiled = re.compile(str(raw_pattern), flags)
            except re.error as exc:
                raise PiiPolicyError(f"Invalid regex for policy '{name}' in {file_path}: {exc}") from exc

            normalize = str(item.get("normalize", "strip")).strip().lower()
            policies.append(PiiTypePolicy(name=name, pattern=compiled, normalize=normalize))
            seen_names.add(name)

    if not policies:
        raise PiiPolicyError(f"No enabled PII policies loaded from: {policy_dir}")

    return policies


def normalize_by_policy(normalize: str, value: str) -> str:
    if normalize == "lower_strip":
        return value.strip().lower()
    if normalize == "digits":
        return re.sub(r"\D", "", value)
    if normalize == "strip":
        return value.strip()
    raise PiiPolicyError(f"Unsupported normalize strategy in policy: {normalize}")
