"""Explicit combined local diagnostics; no inference, scheduling or fallback."""
import argparse
import json
from datetime import datetime, timezone

from nexus_ornith_status import diagnose_runtime, diagnose_gemma_cpu
from nexus_ornith_resources import diagnose_resources


def collect(*, include_gemma=False):
    started = datetime.now(timezone.utc).isoformat()
    ornith = diagnose_runtime()
    try:
        resources = diagnose_resources()
    except (OSError, ValueError, TypeError, KeyError) as exc:
        resources = {'status': 'UNKNOWN', 'reason': 'RESOURCE_CONFIG_ERROR',
                     'error_type': type(exc).__name__}
    gemma = diagnose_gemma_cpu() if include_gemma else {'status': 'NOT_REQUESTED'}
    # The optional candidate cannot substitute for the primary endpoint.
    if resources['status'] == 'BLOCKED' or ornith['status'] == 'NOT_READY':
        status = 'LIMIT_OR_NOT_READY_OBSERVED'
    elif (resources['status'] != 'SNAPSHOT_WITHIN_LIMITS'
          or ornith['status'] != 'SERVER_REPORTED_READY'):
        status = 'UNKNOWN'
    else:
        status = 'PRIMARY_OBSERVATIONS_OK'
    return {
        'schema_version': '1.0', 'status': status, 'started_utc': started,
        'finished_utc': datetime.now(timezone.utc).isoformat(),
        'ornith': ornith, 'resources': resources, 'gemma_candidate': gemma,
        'sampling_atomic': False, 'slot_reserved': False,
        'hardware_admission_confirmed': False, 'production_ready': False,
        'inference_performed': False, 'fallback_activated': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Collect primary endpoint and resource observations')
    parser.add_argument('--include-gemma', action='store_true', help='Also inspect the optional CPU candidate')
    args = parser.parse_args()
    if not args.check:
        if args.include_gemma:
            parser.error('--include-gemma requires --check')
        parser.print_help()
        return 0
    result = collect(include_gemma=args.include_gemma)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0 if result['status'] == 'PRIMARY_OBSERVATIONS_OK' else 1


if __name__ == '__main__':
    raise SystemExit(main())
