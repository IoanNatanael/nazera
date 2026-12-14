"""Ollama Adapter — verified model identities, input/output token accounting, and local-only inference."""

from __future__ import annotations

from typing import Any


class OllamaAdapter:
    """Thin adapter over NLIB OllamaClient / SimulatedOllamaClient with verified identity checks."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self._identity_cache: dict[str, dict[str, Any]] = {}

    def verify_model_identity(self, model: str) -> dict[str, Any]:
        """Collect verifiable local model identity (name, digest, family, params, quant, size)."""
        if model in self._identity_cache:
            return dict(self._identity_cache[model])
        installed = self.client.list_installed_models() or {}
        if model not in installed:
            return {"name": model, "verified": False, "error": "MODEL_NOT_INSTALLED"}
        meta = installed[model]
        raw_digest = str(meta.get("digest") or "").strip()
        if raw_digest.lower().startswith("sha256:"):
            raw_digest = raw_digest.split(":", 1)[1].strip()
        version_str = self.client.get_model_version(model)
        ident = {
            "name": model,
            "verified": True,
            "digest": raw_digest,
            "digest_short": raw_digest[:16],
            "digest_full": len(raw_digest) >= 64,
            "size_bytes": meta.get("size"),
            "model_version": version_str,
        }
        self._identity_cache[model] = ident
        return dict(ident)

    def unload_model(self, model: str) -> None:
        self.client.unload_model(model)

    def chat(
        self,
        model: str,
        messages: list[dict[str, str]],
        *,
        schema: dict[str, Any] | None = None,
        num_ctx: int = 4096,
        max_tokens: int = 512,
        temperature: float = 0.0,
    ) -> dict[str, Any]:
        res = self.client.chat(
            model,
            messages,
            schema=schema,
            num_ctx=num_ctx,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        # Ensure input_tokens is accounted and flag whether verified by runtime vs estimated
        if "input_tokens" in res and res["input_tokens"] is not None:
            res = dict(res, input_tokens=int(res["input_tokens"]), input_tokens_verified=True)
        elif "prompt_eval_count" in res and res["prompt_eval_count"] is not None:
            res = dict(res, input_tokens=int(res["prompt_eval_count"]), input_tokens_verified=True)
        else:
            est_in = sum(max(1, len(m.get("content", "")) // 4) for m in messages)
            res = dict(res, input_tokens=est_in, input_tokens_verified=False)
        return res
