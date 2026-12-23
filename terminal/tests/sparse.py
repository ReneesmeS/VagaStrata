"""A file that has a length but takes no room on the drive, for the tests that look only at the sizes of model files."""
import os
from pathlib import Path


def sparse_file(path: Path, size: int) -> None:
    """`path` gets `size` bytes that read as zeros.  Not with truncate(): on Windows, Python writes every zero then, and one run of
    the tests wrote more than 20 GB to the SSD.  A file with the sparse mark gets its length from the one byte at its end."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as fh:
        if os.name == "nt" and size > 0:
            import ctypes
            import msvcrt
            handle = msvcrt.get_osfhandle(fh.fileno())
            returned = ctypes.c_ulong(0)
            if not ctypes.windll.kernel32.DeviceIoControl(   # FSCTL_SET_SPARSE
                ctypes.c_void_p(handle), 0x000900C4, None, 0, None, 0, ctypes.byref(returned), None
            ):
                raise OSError(f"{path} could not be marked sparse: its zeros would go to the drive")
        if size > 0:
            fh.seek(size - 1)
            fh.write(b"\0")
