"""Recover one downloaded ZIP without rerunning its producing mission.

Usage: python recover_artifact.py M-052 M-053 path_to_file.zip
"""
import argparse
import hashlib
from pathlib import Path

from nexus_orchestrator import OrchestratorStore, promised_zip_names, required_artifacts_preflight, browser_delivery_prompt


def recover(store, producer_id, recipient_id, source):
    producer = store.get(producer_id)
    recipient = store.get(recipient_id)
    if not producer or not recipient:
        raise ValueError('Misiunea producătoare sau destinatară nu există.')
    path = Path(source).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() != '.zip':
        raise ValueError('Este necesar fișierul ZIP original.')
    if path.name not in promised_zip_names(producer.get('response')):
        raise ValueError('Numele ZIP nu este promis în răspunsul misiunii producătoare.')
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    response = producer.get('response') or ''
    pos = response.find(path.name)
    details = response[pos:pos + 240] if pos >= 0 else ''
    if digest not in details.lower():
        raise ValueError('SHA-256 al ZIP-ului nu corespunde identității declarate de producător.')
    if store.can_reconcile_browser(producer) and producer.get('result_msg_id'):
        attempt=producer['attempt_id']
        art=store.save_recovered_artifact(producer_id,attempt,store.get_setting('delivery_origin:'+attempt),
            producer['result_msg_id'],browser_delivery_prompt(producer,store),producer['agent'],path.name,raw,digest)
    else:
        art = store.artifacts.save_artifact(producer_id, path.name, raw, artifact_type='zip',
                                           source_agent=producer['agent'], recipient=recipient['agent'])
    ok, reason = store.artifacts.verify_artifact(art['artifact_id'])
    if not ok:
        raise ValueError(reason)
    ready, reason, _ = required_artifacts_preflight(store.artifacts, recipient)
    if not ready:
        raise ValueError(reason)
    workspace = store.get_setting('codex_workspace', '')
    if recipient['agent'] in ('OLLAMA_LOCAL', 'CODEX_1', 'CODEX_2', 'NEMOTRON') and workspace:
        store.artifacts.transfer_artifact(art['artifact_id'], workspace, recipient['agent'])
    store.log(producer_id, 'ARTIFACT_RECOVERED', f'{art["name"]} -> {recipient_id} ({digest})')
    return art


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('producer_id')
    parser.add_argument('recipient_id')
    parser.add_argument('zip_path')
    parser.add_argument('--data-dir', default=None)
    args = parser.parse_args()
    data_dir = args.data_dir or str(Path.home() / 'AppData' / 'Local' / 'NEXUS' / 'orchestrator-data')
    store = OrchestratorStore(data_dir)
    result = recover(store, args.producer_id, args.recipient_id, args.zip_path)
    print(f'Verificat si inregistrat: {result["artifact_id"]} {result["sha256"]}')
