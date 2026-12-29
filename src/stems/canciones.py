"""Las canciones guardadas: una carpeta por canción con sus pistas y su ficha `stems.json`.

La ficha es la única fuente de estado. La escribe el proceso que separa y la leen la web y la
terminal, así que un trabajo lanzado desde cualquiera de las dos se ve en la otra.
"""
import fcntl
import hashlib
import json
import os
import re
import shutil
import signal
import time
from contextlib import contextmanager
from pathlib import Path

from stems import audio
from stems.etapas import PISTAS, PROFUNDIDADES, etapas_hasta

RAIZ = Path(__file__).resolve().parents[2]
MODELOS = Path(os.environ.get("STEMS_MODELOS", RAIZ / "models"))
SALIDA = Path(os.environ.get("STEMS_SALIDA", RAIZ / "salida"))
FICHA = "stems.json"
ACTIVOS = ("espera", "separando")
ARRANQUE = 30  # segundos que puede tardar en partir el proceso de una canción en espera
PACIENCIA = 15  # segundos que se espera a que un proceso cancelado se detenga


class Cancion:
    def __init__(self, carpeta: Path):
        self.carpeta = Path(carpeta)
        self._leer()

    def _leer(self) -> None:
        self.datos = json.loads((self.carpeta / FICHA).read_text(encoding="utf-8"))
        if self.activa and not self.proceso() and time.time() - self.datos["pedida"] > ARRANQUE:
            self.datos.update(estado="error", error="el proceso se cerró antes de terminar", avance=None)

    @property
    def id(self) -> str:
        return self.carpeta.name

    @property
    def activa(self) -> bool:
        return self.datos["estado"] in ACTIVOS

    @property
    def original(self) -> Path:
        """Copia de la canción que se conserva hasta terminar la primera etapa."""
        return self.carpeta / ".original.wav"

    @contextmanager
    def tomar(self):
        """Marca la canción como ocupada por este proceso. El candado se suelta solo si el proceso muere."""
        with (self.carpeta / ".proceso").open("a+") as f:
            for intento in range(20):  # quien consulta `proceso` lo ocupa un instante
                if _bloquear(f, fcntl.LOCK_EX):
                    break
                time.sleep(0.05 * bool(intento))
            else:
                raise ValueError(f"«{self.id}» ya se está separando")
            f.write(str(os.getpid()))
            f.flush()
            try:
                yield
            finally:
                f.truncate(0)

    def proceso(self) -> int | None:
        """El proceso que la está separando, si sigue vivo."""
        try:
            with (self.carpeta / ".proceso").open() as f:
                return None if _bloquear(f, fcntl.LOCK_SH) else int(f.read() or 0) or None
        except FileNotFoundError:
            return None

    def guardar(self, **cambios) -> None:
        self.datos.update(cambios)
        _escribir(self.carpeta, self.datos)

    def archivo(self, clave: str) -> Path:
        if clave not in self.datos["pistas"]:
            raise ValueError(f"{self.id} no tiene la pista «{clave}»; tiene: {', '.join(self.datos['pistas'])}")
        return self.carpeta / PISTAS[clave].archivo

    def agregar_pistas(self, medidas: dict[str, dict]) -> None:
        todas = self.datos["pistas"] | medidas
        self.guardar(pistas={c: todas[c] for c in PISTAS if c in todas})

    def pendientes(self) -> list:
        return [e for e in etapas_hasta(self.datos["hasta"]) if not set(e.salidas.values()) <= set(self.datos["pistas"])]

    def pedir(self, hasta: str) -> bool:
        """Deja la canción en espera si le falta algo para llegar a `hasta`. Nunca reduce lo ya pedido."""
        if self.activa:
            return False
        self.datos["hasta"] = max(self.datos["hasta"], hasta, key=PROFUNDIDADES.index)
        falta = bool(self.pendientes())
        self.guardar(estado="espera" if falta else "lista", error=None, avance=None, pedida=time.time())
        return falta

    def cancelar(self) -> None:
        if not self.activa:
            return
        if proceso := self.proceso():
            os.kill(proceso, signal.SIGTERM)
            limite = time.monotonic() + PACIENCIA
            while self.proceso():
                if time.monotonic() > limite:
                    raise ValueError(f"«{self.id}» no se detuvo; prueba de nuevo en un momento")
                time.sleep(0.1)
            self._leer()  # pudo terminar una etapa mientras se detenía
        self.guardar(estado="cancelada", avance=None)

    def borrar(self) -> None:
        self.cancelar()
        shutil.rmtree(self.carpeta)

    def resumen(self) -> dict:
        """Ficha para mostrar: con la ruta de cada pista y sin datos internos."""
        pistas = {c: {"nombre": PISTAS[c].nombre, "madre": PISTAS[c].madre, "archivo": str(self.archivo(c)), **m}
                  for c, m in self.datos["pistas"].items()}
        visibles = {k: v for k, v in self.datos.items() if k not in ("huella", "pedida")}
        return {"id": self.id, "carpeta": str(self.carpeta), **visibles, "pistas": pistas}


def _bloquear(archivo, modo: int) -> bool:
    try:
        fcntl.flock(archivo, modo | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def _escribir(carpeta: Path, datos: dict) -> None:
    """Reemplaza la ficha de una vez, para que nadie la lea a medio escribir."""
    temporal = carpeta / f"{FICHA}.tmp"
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    temporal.replace(carpeta / FICHA)


def crear(origen: Path, hasta: str, nombre: str | None = None) -> Cancion:
    """Registra una canción. Si el mismo archivo ya estaba, devuelve la que hay."""
    origen = Path(origen)
    if not origen.is_file():
        raise ValueError(f"no existe el archivo {origen}")
    huella = hashlib.sha1(origen.read_bytes()).hexdigest()
    nombre = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", nombre or origen.stem).strip(" .") or "Canción"
    carpeta, copia = SALIDA / nombre, 1
    while carpeta.exists():
        if (carpeta / FICHA).exists() and (cancion := Cancion(carpeta)).datos["huella"] == huella:
            return cancion
        copia += 1
        carpeta = SALIDA / f"{nombre} ({copia})"
    carpeta.mkdir(parents=True)
    try:
        original = carpeta / ".original.wav"
        audio.convertir(origen, original)
        sonido = audio.leer(original)
        _escribir(carpeta, {
            "nombre": nombre, "duracion": round(len(sonido) / audio.FRECUENCIA, 2), "creada": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "huella": huella, "hasta": hasta, "estado": "nueva", "error": None, "avance": None, "pedida": 0,
            "forma": audio.medir(sonido)["forma"], "pistas": {},
        })
    except BaseException:
        shutil.rmtree(carpeta)
        raise
    return Cancion(carpeta)


def buscar(nombre: str) -> Cancion:
    """Una canción guardada, por su id o por la ruta de su carpeta."""
    carpeta = SALIDA / Path(nombre).name
    if not (carpeta / FICHA).is_file():
        raise ValueError(f"no hay ninguna canción «{nombre}»; mira los nombres con: stems lista")
    return Cancion(carpeta)


def todas() -> list[Cancion]:
    """De la más nueva a la más antigua."""
    return sorted(map(Cancion, (f.parent for f in SALIDA.glob(f"*/{FICHA}"))), key=lambda c: c.datos["creada"], reverse=True)
