from __future__ import annotations

import base64
import hashlib
import hmac
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, Iterable, List

from pii_rag.config import settings
from pii_rag.pii_policy import PiiTypePolicy, load_pii_policies, normalize_by_policy

TOKEN_PATTERN = re.compile(r"<<(?P<pii_type>[A-Z_]+):(?P<token>tok_[A-Za-z0-9_-]+)>>")


@dataclass(frozen=True)
class PiiSpan:
    start: int
    end: int
    pii_type: str
    value: str


@lru_cache(maxsize=1)
def _policies() -> tuple[PiiTypePolicy, ...]:
    return tuple(load_pii_policies())


def normalize_pii(pii_type: str, value: str) -> str:
    pii_type = pii_type.strip().upper()
    for policy in _policies():
        if policy.name == pii_type:
            return normalize_by_policy(policy.normalize, value)
    return value.strip()


def generate_token(pii_type: str, value: str, vault_id: str = "default") -> str:
    normalized = normalize_pii(pii_type, value)
    key_material = f"{settings.pii_token_key}:{vault_id}".encode("utf-8")
    digest = hmac.new(key_material, normalized.encode("utf-8"), hashlib.sha256).digest()
    token = base64.urlsafe_b64encode(digest).decode("utf-8").rstrip("=")
    return f"tok_{token[:16]}"


def detect_pii(text: str) -> List[PiiSpan]:
    spans: List[PiiSpan] = []
    for policy in _policies():
        for match in policy.pattern.finditer(text):
            spans.append(PiiSpan(match.start(), match.end(), policy.name, match.group(0)))

    spans.sort(key=lambda s: (s.start, s.end))
    non_overlapping: List[PiiSpan] = []
    last_end = -1
    for span in spans:
        if span.start < last_end:
            continue
        non_overlapping.append(span)
        last_end = span.end
    return non_overlapping


def tokenize_text(text: str, vault_id: str = "default") -> tuple[str, Dict[str, str], Dict[str, str]]:
    spans = detect_pii(text)
    if not spans:
        return text, {}, {}

    replacements: Dict[str, str] = {}
    token_to_plain: Dict[str, str] = {}

    sanitized = text
    for span in reversed(spans):
        token = generate_token(span.pii_type, span.value, vault_id=vault_id)
        token_marker = f"<<{span.pii_type}:{token}>>"
        sanitized = sanitized[: span.start] + token_marker + sanitized[span.end :]
        replacements[token] = span.pii_type
        token_to_plain[token] = span.value

    return sanitized, replacements, token_to_plain


def extract_tokens(text: str) -> List[str]:
    tokens = []
    for match in TOKEN_PATTERN.finditer(text):
        tokens.append(match.group("token"))
    return tokens


def rehydrate_text(text: str, token_map: Dict[str, str]) -> str:
    def replace(match: re.Match) -> str:
        token = match.group("token")
        return token_map.get(token, match.group(0))

    return TOKEN_PATTERN.sub(replace, text)


def unique_tokens(tokens: Iterable[str]) -> List[str]:
    seen = set()
    ordered = []
    for token in tokens:
        if token in seen:
            continue
        seen.add(token)
        ordered.append(token)
    return ordered
