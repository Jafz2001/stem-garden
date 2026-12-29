"""Lo que cambia de un sistema a otro: candados, procesos, archivos en uso, ffmpeg y mostrar una carpeta."""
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

    APARTE = {"creationflags": subprocess.CREATE_NO_WINDOW}
    INMEDIATO, EXCLUSIVO = 1, 2
    OCUPADO = (33, 997)  # ERROR_LOCK_VIOLATION, ERROR_IO_PENDING
    LEJOS = 1 << 30      # en Windows no se puede leer lo que cubre el candado: va después del contenido

    class _Tramo(ctypes.Structure):  # OVERLAPPED
        _fields_ = [("interno", ctypes.c_void_p), ("interno_alto", ctypes.c_void_p),
                    ("desde", wintypes.DWORD), ("desde_alto", wintypes.DWORD), ("evento", wintypes.HANDLE)]

    _LockFileEx = ctypes.WinDLL("kernel32", use_last_error=True).LockFileEx
    _LockFileEx.argtypes = [wintypes.HANDLE, *[wintypes.DWORD] * 4, ctypes.POINTER(_Tramo)]

    def bloquear(archivo, compartido: bool = False) -> bool:
        modo = INMEDIATO if compartido else INMEDIATO | EXCLUSIVO
        if _LockFileEx(msvcrt.get_osfhandle(archivo.fileno()), modo, 0, 1, 0, ctypes.byref(_Tramo(desde=LEJOS))):
            return True
        if (error := ctypes.get_last_error()) not in OCUPADO:
            raise ctypes.WinError(error)
        return False
else:
    import fcntl

    APARTE = {"start_new_session": True}

    def bloquear(archivo, compartido: bool = False) -> bool:
        """Pone un candado sin esperar. Se suelta al cerrar el archivo o si el proceso muere."""
        try:
            fcntl.flock(archivo, (fcntl.LOCK_SH if compartido else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except BlockingIOError:
            return False
        return True


def insistir(accion, *datos):
    """Windows no deja reemplazar ni borrar un archivo que otro está leyendo: ahí se reintenta por un momento."""
    for _ in range(40 if WINDOWS else 0):
        try:
            return accion(*datos)
        except PermissionError:
            time.sleep(0.05)
    return accion(*datos)


def lanzar(orden: list[str]) -> subprocess.Popen:
    """Un proceso que sigue aunque se cierre la ventana de este."""
    return subprocess.Popen(orden, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **APARTE)


def detener(proceso: int) -> None:
    """En Windows no se le puede pedir que termine: se cierra de golpe, con sus hijos."""
    if WINDOWS:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proceso)], capture_output=True)
    else:
        os.kill(proceso, signal.SIGTERM)


def mostrar_carpeta(carpeta: Path) -> None:
    if WINDOWS:
        os.startfile(carpeta)
    else:
        abridor = "open" if sys.platform == "darwin" else "xdg-open"
        subprocess.run([abridor, str(carpeta)], check=True, capture_output=True, timeout=10)


def asegurar_ffmpeg() -> None:
    """Usa el ffmpeg instalado o, si no hay, el que trae imageio-ffmpeg, con el nombre que todos buscan."""
    if shutil.which("ffmpeg"):
        return
    propio = Path(sys.prefix) / "ffmpeg" / ("ffmpeg.exe" if WINDOWS else "ffmpeg")
    if not propio.exists():
        import imageio_ffmpeg
        propio.parent.mkdir(exist_ok=True)
        shutil.copy(imageio_ffmpeg.get_ffmpeg_exe(), propio)
    os.environ["PATH"] += os.pathsep + str(propio.parent)
