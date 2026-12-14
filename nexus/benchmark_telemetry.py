"""NLIB v1.0 — Local hardware telemetry (VRAM, GPU%, System RAM). Never fabricates unavailable metrics."""
import ctypes
import subprocess
import sys


def sample_gpu():
    """Return {'vram_mb': float|None, 'gpu_pct': float|None} via nvidia-smi."""
    try:
        r = subprocess.run(
            ['nvidia-smi', '--query-gpu=memory.used,utilization.gpu', '--format=csv,noheader,nounits'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=3,
            check=False,
        )
        if r.returncode != 0:
            return {'vram_mb': None, 'gpu_pct': None}
        line = (r.stdout or b'').decode('utf-8', errors='replace').strip().splitlines()[0]
        parts = [p.strip() for p in line.split(',')]
        vram = float(parts[0]) if len(parts) >= 1 and parts[0] else None
        gpu = float(parts[1]) if len(parts) >= 2 and parts[1] else None
        return {'vram_mb': vram, 'gpu_pct': gpu}
    except Exception:
        return {'vram_mb': None, 'gpu_pct': None}


def _sample_win32_mem():
    if sys.platform != 'win32':
        return None
    try:
        class _MemStatus(ctypes.Structure):
            _fields_ = [
                ('dwLength', ctypes.c_ulong),
                ('dwMemoryLoad', ctypes.c_ulong),
                ('ullTotalPhys', ctypes.c_ulonglong),
                ('ullAvailPhys', ctypes.c_ulonglong),
                ('ullTotalPageFile', ctypes.c_ulonglong),
                ('ullAvailPageFile', ctypes.c_ulonglong),
                ('ullTotalVirtual', ctypes.c_ulonglong),
                ('ullAvailVirtual', ctypes.c_ulonglong),
                ('sullAvailExtendedVirtual', ctypes.c_ulonglong),
            ]

        st = _MemStatus()
        st.dwLength = ctypes.sizeof(_MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return st
    except Exception:
        pass
    return None


def sample_system_ram_mb():
    """Return used system RAM in MB on Windows via GlobalMemoryStatusEx, or None."""
    st = _sample_win32_mem()
    if st is None:
        return None
    used_bytes = st.ullTotalPhys - st.ullAvailPhys
    return round(used_bytes / (1024 * 1024), 1)


def sample_free_ram_mb():
    """Return available physical RAM in MB on Windows via GlobalMemoryStatusEx, or None."""
    st = _sample_win32_mem()
    if st is None:
        return None
    return round(st.ullAvailPhys / (1024 * 1024), 1)


class InferenceTelemetrySampler:
    """Periodic RAM/VRAM/GPU sampler running during model inference."""

    def __init__(self, interval_s=0.4):
        import threading

        self.interval_s = interval_s
        self._stop = threading.Event()
        self._thread = None
        self.max_ram_mb = sample_system_ram_mb()
        gpu0 = sample_gpu()
        self.max_vram_mb = gpu0['vram_mb']
        self.max_gpu_pct = gpu0['gpu_pct']

    def start(self):
        import threading

        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def _run(self):
        while not self._stop.wait(self.interval_s):
            ram = sample_system_ram_mb()
            if ram is not None:
                self.max_ram_mb = max(self.max_ram_mb or 0.0, ram)
            gpu = sample_gpu()
            if gpu['vram_mb'] is not None:
                self.max_vram_mb = max(self.max_vram_mb or 0.0, gpu['vram_mb'])
            if gpu['gpu_pct'] is not None:
                self.max_gpu_pct = max(self.max_gpu_pct or 0.0, gpu['gpu_pct'])

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        return {
            'ram_mb': self.max_ram_mb,
            'vram_mb': self.max_vram_mb,
            'gpu_pct': self.max_gpu_pct,
        }
