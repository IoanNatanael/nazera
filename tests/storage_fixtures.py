import os
from contextlib import contextmanager
from unittest.mock import patch

import storage_paths


@contextmanager
def isolated_storage(path):
    with patch.dict(os.environ, {'RSA_DATA': os.fspath(path)}), patch.object(storage_paths, '_session_paths', None):
        yield
