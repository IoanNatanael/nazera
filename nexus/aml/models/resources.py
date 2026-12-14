"""AML-10 — Resource Optimization & Single-Active-Model Scheduler (separated from cognitive AML)."""

from __future__ import annotations

from typing import Any, Callable

from aml.contracts import ResourcePolicy, ResourceSnapshot


class ResourceOptimizer:
    """Enforces single active model, cold/warm start separation, and RAM/VRAM safety stops."""

    def __init__(
        self,
        policy: ResourcePolicy,
        *,
        unload_fn: Callable[[str], None] | None = None,
        free_ram_fn: Callable[[], float | None] | None = None,
        vram_fn: Callable[[], float | None] | None = None,
    ) -> None:
        self.policy = policy
        self._unload_fn = unload_fn or (lambda _m: None)
        self._free_ram_fn = free_ram_fn
        self._vram_fn = vram_fn
        self._active_model: str | None = None
        self._unloaded_models: list[str] = []

    @property
    def active_model(self) -> str | None:
        return self._active_model

    @property
    def unloaded_models(self) -> tuple[str, ...]:
        return tuple(self._unloaded_models)

    def prepare_inference(self, model: str) -> ResourceSnapshot:
        cold = True
        if self._active_model == model and self.policy.keep_warm_within_model_batch:
            cold = False
        elif self._active_model is not None and self._active_model != model:
            # Unload previous model BEFORE measuring available RAM/VRAM for the new model
            if self.policy.single_active_model and self.policy.unload_between_models:
                self._unload_fn(self._active_model)
                self._unloaded_models.append(self._active_model)
            self._active_model = None
            cold = True

        free_ram = self._free_ram_fn() if self._free_ram_fn else None
        used_vram = self._vram_fn() if self._vram_fn else None

        if free_ram is not None and free_ram < self.policy.min_free_ram_mb:
            return ResourceSnapshot(
                ok=False,
                active_model=model,
                cold_start=cold,
                free_ram_mb=free_ram,
                used_vram_mb=used_vram,
                reason_code="INSUFFICIENT_RAM",
            )

        if used_vram is not None and used_vram > self.policy.max_vram_mb_budget:
            return ResourceSnapshot(
                ok=False,
                active_model=model,
                cold_start=cold,
                free_ram_mb=free_ram,
                used_vram_mb=used_vram,
                reason_code="VRAM_BUDGET_EXCEEDED",
            )

        self._active_model = model
        return ResourceSnapshot(
            ok=True,
            active_model=model,
            cold_start=cold,
            free_ram_mb=free_ram,
            used_vram_mb=used_vram,
            reason_code="OK",
        )

    def release_active(self) -> None:
        if self._active_model is not None:
            self._unload_fn(self._active_model)
            self._unloaded_models.append(self._active_model)
            self._active_model = None
