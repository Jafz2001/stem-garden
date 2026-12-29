"""What changes from one system to another: locks, processes, files in use, ffmpeg and showing a folder."""
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

WINDOWS = sys.platform == "win32"

if WINDOWS:
    import ctypes
    import msvcrt
    from ctypes import wintypes

    DETACHED = {"creationflags": subprocess.CREATE_NO_WINDOW}
    IMMEDIATE, EXCLUSIVE = 1, 2
    BUSY = (33, 997)     # ERROR_LOCK_VIOLATION, ERROR_IO_PENDING
    FAR_AWAY = 1 << 30   # Windows blocks reading what the lock covers, so it sits past the content

    class _Overlapped(ctypes.Structure):
        _fields_ = [("internal", ctypes.c_void_p), ("internal_high", ctypes.c_void_p),
                    ("offset", wintypes.DWORD), ("offset_high", wintypes.DWORD), ("event", wintypes.HANDLE)]

    _LockFileEx = ctypes.WinDLL("kernel32", use_last_error=True).LockFileEx
    _LockFileEx.argtypes = [wintypes.HANDLE, *[wintypes.DWORD] * 4, ctypes.POINTER(_Overlapped)]

    def lock(file, shared: bool = False) -> bool:
        mode = IMMEDIATE if shared else IMMEDIATE | EXCLUSIVE
        if _LockFileEx(msvcrt.get_osfhandle(file.fileno()), mode, 0, 1, 0, ctypes.byref(_Overlapped(offset=FAR_AWAY))):
            return True
        if (error := ctypes.get_last_error()) not in BUSY:
            raise ctypes.WinError(error)
        return False
else:
    import fcntl

    DETACHED = {"start_new_session": True}

    def lock(file, shared: bool = False) -> bool:
        """Locks a file without waiting. Closing the file, or the process dying, releases it."""
        try:
            fcntl.flock(file, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True


def insist(action, *args):
    """Windows refuses to replace or delete a file someone else is reading: there, keep trying for a moment."""
    for _ in range(40 if WINDOWS else 0):
        try:
            return action(*args)
        except PermissionError:
            time.sleep(0.05)
    return action(*args)


def launch(command: list[str]) -> subprocess.Popen:
    """A process that outlives this one's window."""
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **DETACHED)


def stop(pid: int) -> None:
    """Windows cannot ask a process to finish: it is closed abruptly, along with its children."""
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
    else:
        os.kill(pid, signal.SIGTERM)


def show_folder(folder: Path) -> None:
    if WINDOWS:
        os.startfile(folder)
    else:
        opener = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.run([opener, str(folder)], check=True, capture_output=True, timeout=10)


def ensure_ffmpeg() -> None:
    """Uses the installed ffmpeg or, failing that, the one in imageio-ffmpeg, under the name everyone looks for."""
    if shutil.which("ffmpeg"):
        return
    own = Path(sys.prefix) / "ffmpeg" / ("ffmpeg.exe" if WINDOWS else "ffmpeg")
    if not own.exists():
        import imageio_ffmpeg
        own.parent.mkdir(exist_ok=True)
        shutil.copy(imageio_ffmpeg.get_ffmpeg_exe(), own)
    os.environ["PATH"] += os.pathsep + str(own.parent)
