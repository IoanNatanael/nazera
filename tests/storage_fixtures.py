import os
import threading
from contextlib import contextmanager
from unittest.mock import patch

import storage_paths


@contextmanager
def isolated_storage(path):
    import execution_authority as authority
    with patch.dict(os.environ, {'RSA_DATA': os.fspath(path)}), patch.object(storage_paths, '_session_paths', None), patch.object(authority,'_STOP',threading.Event()):
        yield
