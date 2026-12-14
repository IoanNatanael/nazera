"""Offline CLI for the fixed NX-E2 synthetic benchmark."""
import argparse
import json
from pathlib import Path
from aml.executor_fixture import BASELINE_SHA256, FIXTURE_ID, grade_file


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--grade', type=Path, help='Explicit synthetic submission JSON file')
    args = parser.parse_args()
    if args.grade is None:
        result = {'fixture_id': FIXTURE_ID, 'baseline_sha256': BASELINE_SHA256,
                  'input_directory': 'qualification/nx_e2/input',
                  'scope': 'manual synthetic fixture; no execution or provider access'}
    else:
        result = grade_file(args.grade)
    print(json.dumps(result, indent=2))
    return 0 if args.grade is None or result['status'] == 'FIXTURE_STATIC_PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
