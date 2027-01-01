"""Real loopback HTTP framing tests for the fixed local inventory endpoint."""
import json
import http.client
import socketserver
import tempfile
import threading
import unittest
from urllib.request import ProxyHandler, build_opener
from unittest.mock import patch

import capacity
import secure_http as net
from security_control import SecurityDenied
from storage_fixtures import isolated_storage


BODY=b'{"models":[{"name":"synthetic:1"}]}'
LIMIT=1024*1024


class _RawResponseServer:
    def __init__(self,wire):
        self.wire=wire
        self.received=bytearray()
        owner=self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.settimeout(2)
                while b'\r\n\r\n' not in owner.received:
                    chunk=self.request.recv(4096)
                    if not chunk:break
                    owner.received.extend(chunk)
                self.request.sendall(owner.wire)
                try:self.request.shutdown(1)
                except OSError:pass

        self.server=socketserver.ThreadingTCPServer(('127.0.0.1',0),Handler)
        self.server.daemon_threads=True
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self,*_):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def opener(self,*handlers):
        if (len(handlers)!=2 or not isinstance(handlers[0],ProxyHandler)
                or handlers[0].proxies or not isinstance(handlers[1],net.NoRedirect)):
            raise AssertionError('local endpoint transport policy changed')
        owner=self

        class LoopbackOpener:
            def open(self,url,timeout=120):
                if url!='http://127.0.0.1:11434/api/tags' or timeout!=2:
                    raise AssertionError('fixed inventory endpoint or timeout changed')
                port=owner.server.server_address[1]
                request_url=f'http://127.0.0.1:{port}/api/tags'
                return build_opener(ProxyHandler({}),net.NoRedirect()).open(request_url,timeout=timeout)

        return LoopbackOpener()


def _response(headers,body=b''):
    return b'HTTP/1.1 200 OK\r\n'+headers+b'Connection: close\r\n\r\n'+body


class LocalInventoryCompletenessTests(unittest.TestCase):
    def fetch(self,wire):
        with _RawResponseServer(wire) as server,patch.object(net,'_build_opener',side_effect=server.opener):
            result=net.local_inventory()
            self.assertIn(b'GET /api/tags ',server.received)
            return result

    def rejected(self,wire):
        with _RawResponseServer(wire) as server,patch.object(net,'_build_opener',side_effect=server.opener):
            with self.assertRaises((SecurityDenied,ValueError,OSError,http.client.HTTPException)):
                net.local_inventory()
            self.assertIn(b'GET /api/tags ',server.received)

    def test_complete_content_length_and_chunked_controls(self):
        self.assertEqual(self.fetch(_response(b'Content-Length: '+str(len(BODY)).encode()+b'\r\n'+
                                               b'Content-Type: application/json\r\n',BODY)),
                         {'models':[{'name':'synthetic:1'}]})
        chunked=(f'{len(BODY):X}\r\n'.encode()+BODY+b'\r\n0\r\n\r\n')
        self.assertEqual(self.fetch(_response(b'Transfer-Encoding: chunked\r\n',chunked)),
                         {'models':[{'name':'synthetic:1'}]})

    def test_valid_json_with_truncated_content_length_is_rejected_and_discarded(self):
        wire=_response(b'Content-Length: '+str(len(BODY)+50).encode()+b'\r\n',BODY)
        self.rejected(wire)
        with tempfile.TemporaryDirectory() as td,isolated_storage(td):
            with _RawResponseServer(wire) as server,patch.object(net,'_build_opener',side_effect=server.opener),\
                 patch.object(capacity.xp,'all_status',return_value={}),\
                 patch.object(capacity.g,'status',return_value={'configured':False}),\
                 patch.object(capacity.shutil,'which',return_value=None):
                self.assertEqual(capacity.inventory(),[])
                self.assertIn(b'GET /api/tags ',server.received)

    def test_premature_close_and_incomplete_chunked_body_fail_closed(self):
        partial=b'{"models":['
        self.rejected(_response(b'Content-Length: '+str(len(partial)+17).encode()+b'\r\n',partial))
        chunked=f'{len(BODY):X}\r\n'.encode()+BODY+b'\r\n'  # no terminating zero chunk
        self.rejected(_response(b'Transfer-Encoding: chunked\r\n',chunked))

    def test_strict_chunk_delimiters_and_trailer_completion(self):
        prefix=f'{len(BODY):X}\r\n'.encode()+BODY
        cases={
            'missing-final-empty-line':prefix+b'\r\n0\r\n',
            'interrupted-trailer':prefix+b'\r\n0\r\nX-Trace: partial',
            'invalid-chunk-separator':f'{len(BODY):X}\r\n'.encode()+BODY+b'XY0\r\n\r\n',
            'absent-zero-terminator':prefix+b'\r\n',
        }
        for name,body in cases.items():
            with self.subTest(case=name):
                self.rejected(_response(b'Transfer-Encoding: chunked\r\n',body))

    def test_complete_chunked_trailer_is_accepted(self):
        chunked=f'{len(BODY):X}\r\n'.encode()+BODY+b'\r\n0\r\nX-Trace: complete\r\n\r\n'
        self.assertEqual(self.fetch(_response(b'Transfer-Encoding: chunked\r\n',chunked)),
                         {'models':[{'name':'synthetic:1'}]})

    def test_conflicting_invalid_and_unverifiable_framing_fail_closed(self):
        size=str(len(BODY)).encode()
        cases=(
            _response(b'Content-Length: '+size+b'\r\nContent-Length: '+str(len(BODY)+1).encode()+b'\r\n',BODY),
            _response(b'Content-Length: '+size+b'\r\nTransfer-Encoding: chunked\r\n',BODY),
            _response(b'Content-Length: +'+size+b'\r\n',BODY),
            _response(b'',BODY),  # close-delimited completeness is not established
            _response(b'Transfer-Encoding: gzip, chunked\r\n',BODY),
        )
        for wire in cases:
            with self.subTest(wire=wire[:100]):self.rejected(wire)

    def test_one_mib_limit_for_content_length_and_chunked(self):
        # Keep the byte-limit oracle independent from strict identity validation.
        prefix=b'{"models":[],"pad":"';suffix=b'"}'
        def chunked(payload):
            return (f'{len(payload):X}\r\n'.encode()+payload+b'\r\n0\r\n\r\n')

        one_twenty_eight_kib=prefix+b'a'*(128*1024-len(prefix)-len(suffix))+suffix
        self.assertEqual(len(one_twenty_eight_kib),128*1024)
        self.assertEqual(self.fetch(_response(b'Transfer-Encoding: chunked\r\n',chunked(one_twenty_eight_kib))),
                         {'models':[],'pad':'a'*(128*1024-len(prefix)-len(suffix))})

        exactly_one_mib=prefix+b'a'*(LIMIT-len(prefix)-len(suffix))+suffix
        self.assertEqual(len(exactly_one_mib),LIMIT)
        self.assertEqual(self.fetch(_response(b'Content-Length: '+str(LIMIT).encode()+b'\r\n',exactly_one_mib)),
                         {'models':[],'pad':'a'*(LIMIT-len(prefix)-len(suffix))})
        self.assertEqual(self.fetch(_response(b'Transfer-Encoding: chunked\r\n',chunked(exactly_one_mib))),
                         {'models':[],'pad':'a'*(LIMIT-len(prefix)-len(suffix))})
        too_large=LIMIT+1
        self.rejected(_response(b'Content-Length: '+str(too_large).encode()+b'\r\n'))
        chunk=b'x'*too_large
        self.rejected(_response(b'Transfer-Encoding: chunked\r\n',chunked(chunk)))

    def test_chunk_framing_limit_is_independent_of_body_limit(self):
        # 14 KiB of body, but >64 KiB of chunk-size/separator overhead.
        body=b'a'*14_000
        wire=b''.join(b'1\r\na\r\n' for _ in body)+b'0\r\n\r\n'
        self.rejected(_response(b'Transfer-Encoding: chunked\r\n',wire))


if __name__=='__main__':
    unittest.main()
