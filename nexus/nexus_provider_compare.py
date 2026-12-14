"""Compare explicitly supplied synthetic responses offline; no API access."""
import argparse
import json
from pathlib import Path
from aml.provider_comparison import FORMATS, compare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submission', nargs=2, action='append', required=True,
                        metavar=('PROVIDER', 'JSON_FILE'))
    args = parser.parse_args()
    entries = [(p, Path(f)) for p, f in args.submission]
    if any(p not in FORMATS for p, _ in entries):
        parser.error('provider label must be one of: ' + ', '.join(FORMATS))
    try:
        result = compare(entries)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result['static_pass_count'] == len(entries) else 1


if __name__ == '__main__':
    raise SystemExit(main())
