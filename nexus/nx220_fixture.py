"""Explicit synthetic identity and read-only evidence for isolated bridge tests."""
from nexus_guard_r1 import CAPS, VERSION


def proof(bridge, url, target=''):
    g = bridge.guard
    g.bind(url, 'D1')
    g.observer = lambda u, d: dict(url=u, domain=d, at=g.clock(), available=True)
    data = dict(bridge_version=VERSION, caps=CAPS, schema='reasoning_guard_v1', reasoning='instant',
                    confidence='UI_ONLY', ui='yes', checked=int(g.clock()*1000), reason='OK',
                model='instant', quota='NO_VISIBLE_LIMIT', origin=url, target=target)
    return dict(data, epoch=g.check(url, data)['epoch'])


def attach(bridge, path, body):
    if path.endswith(('/rotation_context', '/rotation_intent', '/send_intent')):
        if 'guard' in body:
            return
        for url in [body.get('old_url'), body.get('page_url'), body.get('conversation_url')]:
            if url:
                body.setdefault('guard', {})
                body['guard'] = proof(bridge, url, body.get('action_id') or body.get('delivery_id'))
