"""Explicit read-only Ornith hardware snapshot; never launches inference."""
import argparse
import json
import time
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


WINDOW_SAMPLES = 10
WINDOW_INTERVAL_S = 1.0


def diagnose_window():
    """Finite read-only sampling window, not continuous protection or admission."""
    started = time.monotonic()
    samples = []
    for index in range(WINDOW_SAMPLES):
        if index:
            time.sleep(WINDOW_INTERVAL_S)
        sample = diagnose_resources()
        samples.append(dict(sample, elapsed_s=round(time.monotonic() - started, 3)))
    blocked = [s for s in samples if s['status'] == 'BLOCKED']
    unknown = [s for s in samples if s['status'] == 'UNKNOWN']
    policies = sorted({s['policy_hash'] for s in samples})
    if blocked:
        status = 'LIMIT_OR_PROBE_FAILURE_OBSERVED'
    elif unknown or len(policies) != 1:
        status = 'UNKNOWN'
    else:
        status = 'SAMPLED_WITHIN_LIMITS'
    ram = [s['free_ram_mb'] for s in samples if s['free_ram_mb'] is not None]
    vram = [s['used_vram_mb'] for s in samples if s['used_vram_mb'] is not None]
    return {
        'status': status, 'sample_count': len(samples),
        'blocked_samples': len(blocked), 'unknown_samples': len(unknown),
        'min_free_ram_mb': min(ram, default=None),
        'peak_used_vram_mb': max(vram, default=None),
        'policy_hashes': policies, 'policy_consistent': len(policies) == 1,
        'samples': samples, 'inference_performed': False,
        'hardware_admission_confirmed': False, 'workload_overlap_verified': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--check', action='store_true', help='Explicitly sample local RAM and VRAM once')
    mode.add_argument('--window', action='store_true', help='Collect ten local RAM/VRAM snapshots')
    args = parser.parse_args()
    if not (args.check or args.window):
        parser.print_help()
        return 0
    try:
        result = diagnose_window() if args.window else diagnose_resources()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({'status': 'UNKNOWN', 'reason': 'RESOURCE_CONFIG_ERROR',
                          'error_type': type(exc).__name__, 'inference_performed': False,
                          'hardware_admission_confirmed': False}))
        return 1
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['status'] in ('SNAPSHOT_WITHIN_LIMITS', 'SAMPLED_WITHIN_LIMITS') else 1


if __name__ == '__main__':
    raise SystemExit(main())
