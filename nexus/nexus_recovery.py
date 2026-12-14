"""Read-only inspection of deferred NEXUS reports, with optional explicit text export."""
import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path
from urllib.request import Request, urlopen


def main():
    p = argparse.ArgumentParser(description=__doc__)
    default_root = Path(os.environ.get('NEXUS_USER_DATA_DIR') or (Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'NEXUS'))
    p.add_argument('--db', type=Path, default=default_root / 'orchestrator-data' / 'nexus_v09.sqlite3')
    p.add_argument('--report', help='ID of a deferred report to export or print')
    p.add_argument('--out', type=Path, help='New text file for exported report (never overwrites)')
    p.add_argument('--review-reply', help='Show a conserved reply and its report for operator review')
    p.add_argument('--reconcile', action='store_true', help='After review and explicit confirmation, reconcile through the running local NEXUS server')
    p.add_argument('--port', type=int, default=8765)
    args = p.parse_args()
    if args.out and not args.report:
        p.error('--out requires --report')
    if args.reconcile and not args.review_reply:
        p.error('--reconcile requires --review-reply')
    if not args.db.is_file():
        p.error(f'Database not found: {args.db}')
    with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True) as db:
        records = db.execute("SELECT key,value FROM settings WHERE key LIKE 'deferred_report:%' ORDER BY key").fetchall()
        if args.review_reply:
            rid = args.review_reply
            report_row = db.execute('SELECT value FROM settings WHERE key=?', ('deferred_report:' + rid,)).fetchone()
            replies = db.execute('SELECT key,value FROM settings WHERE key LIKE ? ORDER BY key', ('deferred_reply:' + rid + ':%',)).fetchall()
            origin_row = db.execute('SELECT value FROM settings WHERE key=?', ('delivery_origin:' + rid,)).fetchone()
            if not report_row or len(replies) != 1 or not origin_row:
                p.error('Report, single conserved reply, or delivery origin missing; manual investigation required')
            report = json.loads(report_row[0])
            response_hash = replies[0][0].rsplit(':', 1)[-1]
            if hashlib.sha256(replies[0][1].encode('utf-8')).hexdigest() != response_hash:
                p.error('Conserved reply hash mismatch')
            print('Report:', rid, 'missions:', ', '.join(report.get('mission_ids') or []))
            print('Deferred reason:', report.get('deferred_reason', ''))
            print('Registered delivery:', origin_row[0])
            print('Reply SHA-256:', response_hash)
            print('\n--- ORIGINAL REPORT ---\n' + report.get('text', '') + '\n--- END REPORT ---')
            print('\n--- CONSERVED REPLY ---\n' + replies[0][1] + '\n--- END REPLY ---')
            if args.reconcile:
                print('Verify the reply in that Coordinator conversation and check its relevance and mandates.')
                if input('Type VERIFICAT to reconcile: ').strip() != 'VERIFICAT':
                    raise SystemExit('No changes made')
                payload = json.dumps({'report_id': rid, 'response_hash': response_hash,
                                      'conversation_url': origin_row[0], 'confirm': 'VERIFICAT'}).encode('utf-8')
                request = Request(f'http://127.0.0.1:{args.port}/api/coordinator/reconcile_deferred',
                                  data=payload, headers={'Content-Type': 'application/json'})
                with urlopen(request, timeout=15) as response:
                    print(response.read().decode('utf-8'))
            return
    reports = {r['id']: r for _, v in records if isinstance((r := json.loads(v)), dict) and 'id' in r}
    if args.report:
        if args.report not in reports:
            p.error('Unknown report ID')
        r = reports[args.report]
        text = f"NEXUS — report deferred, NOT acknowledged\nID: {r['id']}\nReason: {r.get('deferred_reason', '')}\n\n{r.get('text','')}\n"
        if args.out:
            with args.out.open('x', encoding='utf-8') as f:
                f.write(text)
            print(args.out)
        else:
            print(text)
    else:
        print(f'{len(reports)} deferred report(s)')
        for r in reports.values():
            print(r['id'], '|', ', '.join(r.get('mission_ids') or []), '|', r.get('deferred_reason', ''))


if __name__ == '__main__':
    main()
