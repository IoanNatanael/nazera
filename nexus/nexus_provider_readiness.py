"""Review alternative-provider qualification evidence locally; no execution or API calls."""
import argparse
import json
from pathlib import Path
from aml.provider_readiness import review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--submission', nargs=2, action='append', default=[], metavar=('PROVIDER','JSON_FILE'))
    parser.add_argument('--remaining', type=int, default=None, help='Manually declared remaining Gemini calls')
    parser.add_argument('--reserve', type=int, default=0)
    parser.add_argument('--calls-per-mission', type=int, default=20)
    args = parser.parse_args()
    try:
        result = review([(p,Path(f)) for p,f in args.submission], remaining=args.remaining,
                        reserve=args.reserve, calls_per_mission=args.calls_per_mission)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0  # report produced; not an operational acceptance


if __name__ == '__main__':
    raise SystemExit(main())
