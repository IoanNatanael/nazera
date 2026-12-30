"""R1 command boundary: recognize an explicit plan selector, never launch.

The independently pinned source/host preflight is exercised only by the
isolated R1 harness. A future accepted R2 commit and operator approval are
not inferred from a CLI argument.
"""
import argparse
import re


def main():
    parser=argparse.ArgumentParser(description="NAZERA local synthetic import rehearsal (R1 only)")
    parser.add_argument("--case",choices=("A","B"),required=True)
    parser.add_argument("--commit",required=True)
    args=parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}",args.commit):
        print("HOLD_INVALID_PLAN",flush=True)
        return 3
    print("HOLD_R2_NOT_AUTHORIZED",flush=True)
    return 3


if __name__=="__main__":
    raise SystemExit(main())
