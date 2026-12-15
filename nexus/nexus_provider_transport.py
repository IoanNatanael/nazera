"""Shared direct HTTPS transport policy; no redirects to other endpoints."""
from urllib.request import HTTPRedirectHandler


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None
