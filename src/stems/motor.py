"""Separa una canción etapa por etapa y va contando el avance en su ficha."""
import logging
import tempfile
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

from stems import audio, sistema
from stems.canciones import MODELOS, SALIDA, TRABAJO, Cancion
from stems.etapas import ETAPAS, PISTAS, Etapa

# audio-separator reescala los stems que pasan de 1.0 y rompe el balance entre pistas.
# Cada etapa entra a mitad de volumen, y sus resultados se devuelven al doble.
MARGEN = 0.5
AVISO_CADA = 0.3  # segundos entre escrituras de la ficha

Avisar = Callable[[str, float], None]                                # (fase, fracción de la etapa)
Separador = Callable[[Etapa, Path, Path, Avisar], dict[str, Path]]   # -> nombre que da el modelo: archivo


@contextmanager
def _turno():
    """Una separación a la vez en este computador: la tarjeta gráfica no alcanza para dos."""
    SALIDA.mkdir(parents=True, exist_ok=True)
    with (SALIDA / ".turno").open("w") as f:
        while not sistema.bloquear(f):
            time.sleep(AVISO_CADA)
        for sobra in MODELOS.glob("*.partial"):  # descargas de un proceso que murió de golpe
            sobra.unlink()
        yield


def _abrir_separador(carpeta: Path, avisar: Avisar):
    """El Separator de audio-separator, contando su avance por `avisar`."""
    from audio_separator.separator import Separator, separator
    from audio_separator.separator.architectures import mdxc_separator

    class Barra:
        """Reemplaza a tqdm dentro de audio-separator para saber por dónde va."""
        fase = "separando"

        def __init__(self, tramos=None, total=None, **_):
            self.tramos, self.total, self.hecho = tramos, total or len(tramos or ()), 0

        def __iter__(self):
            for tramo in self.tramos:
                yield tramo
                self.update(1)

        def update(self, cuanto):
            self.hecho += cuanto
            avisar(self.fase, self.hecho / self.total if self.total else 0)

        def close(self):
            pass

    class BarraDescarga(Barra):
        fase = "bajando"

    mdxc_separator.tqdm, separator.tqdm = Barra, BarraDescarga
    return Separator(log_level=logging.ERROR, model_file_dir=str(MODELOS), output_dir=str(carpeta), output_format="WAV",
                     normalization_threshold=1.0, use_soundfile=True)


def bajar_modelos(al_avanzar: Callable[[Etapa, float], None]) -> None:
    """Baja y verifica los modelos que falten, para que separar ya no necesite internet."""
    with _turno():
        for etapa in ETAPAS:
            separador = _abrir_separador(MODELOS, lambda _, fraccion, etapa=etapa: al_avanzar(etapa, fraccion))
            separador.download_model_files(etapa.modelo)
            al_avanzar(etapa, 1)


def separar_con_modelo(etapa: Etapa, entrada: Path, carpeta: Path, avisar: Avisar) -> dict[str, Path]:
    avisar("cargando", 0)
    motor = _abrir_separador(carpeta, avisar)
    motor.load_model(etapa.modelo)
    # Los archivos se llaman "<entrada>_(<stem>)_<modelo>.wav"
    hechos = [carpeta / Path(nombre).name for nombre in motor.separate(str(entrada))]
    return {hecho.stem.rpartition("_(")[2].partition(")")[0].lower(): hecho for hecho in hechos}


class Avance:
    """Convierte lo que informa cada etapa en avance total y tiempo restante."""

    def __init__(self, cancion: Cancion, etapas: list[Etapa], al_avanzar: Callable[[dict], None]):
        self.cancion, self.al_avanzar = cancion, al_avanzar
        self.total, self.listo = sum(e.peso for e in etapas), 0.0
        self.inicio, self.ultimo = time.monotonic(), 0.0
        self.etapa, self.fase = None, None

    def empezar(self, etapa: Etapa) -> None:
        if self.etapa:
            self.listo += self.etapa.peso
        self.etapa, self.fase = etapa, None

    def __call__(self, fase: str, fraccion: float) -> None:
        ahora = time.monotonic()
        if fase == self.fase and fraccion < 1 and ahora - self.ultimo < AVISO_CADA:
            return
        self.fase, self.ultimo = fase, ahora
        hecho = fraccion if fase == "separando" else 0.0
        total = (self.listo + self.etapa.peso * hecho) / self.total
        restante = round((ahora - self.inicio) * (1 - total) / total) if total > 0.03 else None
        avance = {"etapa": self.etapa.clave, "nombre": self.etapa.nombre, "fase": fase, "fraccion": round(fraccion, 3),
                  "total": round(total, 3), "restante": restante}
        self.cancion.guardar(avance=avance)
        self.al_avanzar(avance)


def _hacer_etapa(cancion: Cancion, etapa: Etapa, separador: Separador, avance: Avance) -> None:
    avance.empezar(etapa)
    with tempfile.TemporaryDirectory(dir=cancion.carpeta, prefix=TRABAJO) as temporal:
        entrada = Path(temporal) / "entrada.wav"
        audio.convertir(cancion.archivo(etapa.entrada) if etapa.entrada else cancion.original, entrada, MARGEN)
        obtenidos = separador(etapa, entrada, Path(temporal), avance)
        if faltan := set(etapa.salidas) - set(obtenidos):
            raise RuntimeError(f"el modelo {etapa.modelo} no entregó: {', '.join(sorted(faltan))}")
        medidas = {}
        for stem, clave in etapa.salidas.items():
            sonido = audio.leer(obtenidos[stem]) / MARGEN
            audio.escribir(cancion.carpeta / PISTAS[clave].archivo, sonido)
            medidas[clave] = audio.medir(sonido)
    cancion.agregar_pistas(medidas)
    if etapa.entrada is None:
        cancion.original.unlink()


def separar(cancion: Cancion, al_avanzar: Callable[[dict], None] = lambda _: None,
            separador: Separador = separar_con_modelo) -> None:
    """Hace las etapas que le faltan a una canción en espera. Espera su turno si hay otra en curso."""
    with cancion.tomar():
        try:
            with _turno():
                cancion.guardar(estado="separando")
                etapas = cancion.pendientes()
                avance = Avance(cancion, etapas, al_avanzar)
                for etapa in etapas:
                    _hacer_etapa(cancion, etapa, separador, avance)
            cancion.guardar(estado="lista", avance=None)
        except KeyboardInterrupt:
            cancion.guardar(estado="cancelada", avance=None)
            raise
        except Exception as error:
            cancion.guardar(estado="error", error=str(error) or type(error).__name__, avance=None)
            raise
