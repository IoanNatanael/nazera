"""Explicit read-only Ornith hardware snapshot; never launches inference."""
import argparse
import json
from pathlib import Path

from aml.models.profiles import ORNITH_BRAIN, ProfileManager
from aml.models.resources import ResourceOptimizer
from benchmark_telemetry import sample_free_ram_mb, sample_gpu


def diagnose_resources():
    """One snapshot of system-wide resource measurements, not GPU admission."""
    policy = ProfileManager(Path(__file__).parent / 'config' / 'aml').load_resource_policy()
    optimizer = ResourceOptimizer(policy, free_ram_fn=sample_free_ram_mb,
                                  vram_fn=lambda: sample_gpu()['vram_mb'])
    snapshot = optimizer.prepare_inference(ORNITH_BRAIN.model)
    if not snapshot.ok:
        status = 'BLOCKED'
        reason = snapshot.reason_code
    elif snapshot.free_ram_mb is None or snapshot.used_vram_mb is None:
        status = 'UNKNOWN'
        reason = 'MEASUREMENT_UNAVAILABLE'
    else:
        status = 'SNAPSHOT_WITHIN_LIMITS'
        reason = 'OK'
    return {
        'status': status, 'reason': reason, 'model_reference': ORNITH_BRAIN.model,
        'free_ram_mb': snapshot.free_ram_mb, 'used_vram_mb': snapshot.used_vram_mb,
        'min_free_ram_mb': policy.min_free_ram_mb,
        'max_vram_mb_budget': policy.max_vram_mb_budget,
        'policy_hash': policy.policy_hash,
        'measurement_scope': 'system RAM and first GPU reported by nvidia-smi',
        'inference_performed': False, 'hardware_admission_confirmed': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Explicitly sample local RAM and VRAM once')
    args = parser.parse_args()
    if not args.check:
        parser.print_help()
        return 0
    try:
        result = diagnose_resources()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({'status': 'UNKNOWN', 'reason': 'RESOURCE_CONFIG_ERROR',
                          'error_type': type(exc).__name__, 'inference_performed': False,
                          'hardware_admission_confirmed': False}))
        return 1
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['status'] == 'SNAPSHOT_WITHIN_LIMITS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
