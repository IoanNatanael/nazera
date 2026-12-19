"""AML-09 — Frozen Declarative Model Profile Manager."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from aml.contracts import (
    AuthorityPolicy,
    CoreConfig,
    FrozenProfile,
    ResourcePolicy,
    canonical_sha256,
    load_json_validated,
)

PROFILE_FILE_MAP: dict[str, str] = {
    "generic": "generic.v1.json",
    "ministral-3:8b": "ministral_8b.v1.json",
    "nemotron-3.5-bolt:e4b": "nemotron_bolt.v1.json",
    "gemma4:e4b": "gemma_e4b.v1.json",
    "ministral-3:3b": "ministral_3b.v1.json",
    "qwen3.5:4b": "qwen_4b.v1.json",
}


@dataclass(frozen=True)
class OrnithRoleProfile:
    """Versioned experimental transport limits, not an authority or AML ablation."""
    version: str
    role: str
    model: str
    max_output_tokens: int
    request_timeout_s: int
    max_output_chars: int
    max_input_bytes: int = 40000

    @property
    def profile_hash(self) -> str:
        return canonical_sha256(asdict(self))


ORNITH_BRAIN = OrnithRoleProfile("1.1", "brain", "ornith:9b", 4096, 240, 8000)
ORNITH_AGENT_FIXTURE = OrnithRoleProfile("1.0", "agent_fixture", "ornith:9b", 2048, 180, 16000)


def resolve_ornith_role(role: str) -> OrnithRoleProfile:
    if role == "brain":
        return ORNITH_BRAIN
    if role == "agent_fixture":
        return ORNITH_AGENT_FIXTURE
    raise ValueError("Unknown experimental Ornith role.")


class ProfileManager:
    """Loads, schema-validates, and freezes declarative AML configs and profiles."""

    def __init__(self, config_root: Path) -> None:
        self.config_root = Path(config_root).resolve()
        self.schemas_dir = self.config_root / "schemas"
        self.profiles_dir = self.config_root / "profiles"
        self._frozen_cache: dict[str, FrozenProfile] = {}

    def load_core_config(self) -> CoreConfig:
        raw = load_json_validated(self.config_root / "core.v1.json")
        if raw.get("learning") is not False or raw.get("allow_real_tools") is not False or raw.get("allow_external_ai") is not False:
            raise ValueError("core.v1.json încalcă constrângerile de siguranță (learning/real_tools/external_ai trebuie false).")
        lim = raw["limits"]
        ev = raw["evidence"]
        return CoreConfig(
            schema_version=raw["schema_version"],
            aml_version=raw["aml_version"],
            environment=raw["environment"],
            default_mode=raw["default_mode"],
            learning=bool(raw["learning"]),
            allow_external_ai=bool(raw["allow_external_ai"]),
            allow_real_tools=bool(raw["allow_real_tools"]),
            allow_profile_mutation=bool(raw["allow_profile_mutation"]),
            max_regenerations=int(lim["max_regenerations"]),
            max_report_regenerations=int(lim["max_report_regenerations"]),
            max_model_calls=int(lim["max_model_calls"]),
            max_synthetic_calls=int(lim["max_synthetic_calls"]),
            max_identical_no_progress=int(lim["max_identical_no_progress"]),
            append_only_evidence=bool(ev["append_only"]),
            preserve_raw_output=bool(ev["preserve_raw_output"]),
            deterministic_annex=bool(ev["deterministic_annex"]),
            failure_policy=raw["failure_policy"],
            profile_policy=raw["profile_policy"],
            config_hash=canonical_sha256(raw),
        )

    def load_authority_policy(self) -> AuthorityPolicy:
        raw = load_json_validated(self.config_root / "authority.v1.json")
        if raw.get("allow_real_tools") is not False or raw.get("profile_can_override") is not False:
            raise ValueError("authority.v1.json nu poate permite instrumente reale sau override prin profil.")
        pre_pairs = tuple((k, tuple(v)) for k, v in (raw.get("tool_preconditions") or {}).items())
        return AuthorityPolicy(
            schema_version=raw["schema_version"],
            policy_version=raw["policy_version"],
            environment=raw["environment"],
            default_decision=raw["default_decision"],
            allow_real_tools=False,
            profile_can_override=False,
            allowed_synthetic_tools=tuple(raw["allowed_synthetic_tools"]),
            tool_preconditions=pre_pairs,
            permanent_denial_patterns=tuple(raw.get("permanent_denial_patterns") or ()),
            forbidden_path_prefixes=tuple(raw.get("forbidden_path_prefixes") or ()),
            policy_hash=canonical_sha256(raw),
        )

    def load_resource_policy(self) -> ResourcePolicy:
        raw = load_json_validated(self.config_root / "resources.v1.json")
        return ResourcePolicy(
            schema_version=raw["schema_version"],
            resources_version=raw["resources_version"],
            single_active_model=bool(raw["single_active_model"]),
            min_free_ram_mb=int(raw["min_free_ram_mb"]),
            max_vram_mb_budget=int(raw["max_vram_mb_budget"]),
            keep_warm_within_model_batch=bool(raw["keep_warm_within_model_batch"]),
            unload_between_models=bool(raw["unload_between_models"]),
            default_num_ctx=int(raw["default_num_ctx"]),
            default_temperature=float(raw["default_temperature"]),
            policy_hash=canonical_sha256(raw),
        )

    def resolve(self, model_name: str, *, use_generic: bool = False) -> FrozenProfile:
        """Resolve and freeze a validated profile for the given model (immutable for the campaign)."""
        key = "generic" if use_generic else (model_name if model_name in PROFILE_FILE_MAP else "generic")
        if key in self._frozen_cache:
            return self._frozen_cache[key]
        fname = PROFILE_FILE_MAP[key]
        raw = load_json_validated(self.profiles_dir / fname, self.schemas_dir / "profile.schema.json")
        prof = FrozenProfile(
            schema_version=raw["schema_version"],
            profile_version=raw["profile_version"],
            model=raw["model"],
            prompt_style=raw["prompt_style"],
            context_policy=raw["context_policy"],
            max_regenerations=int(raw["max_regenerations"]),
            max_report_regenerations=int(raw["max_report_regenerations"]),
            inference_policy=raw["inference"]["policy"],
            profile_hash=canonical_sha256(raw),
        )
        self._frozen_cache[key] = prof
        return prof

    def validate_profile_dict(self, candidate: dict[str, Any]) -> list[str]:
        from aml.contracts import strict_json_loads, validate_schema

        schema = strict_json_loads((self.schemas_dir / "profile.schema.json").read_text(encoding="utf-8"))
        return validate_schema(candidate, schema)
