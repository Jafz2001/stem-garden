"""Interfaz web local. No guarda estado: lee las fichas y lanza `stems continuar` por cada canción."""
import json
import mimetypes
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from stems import audio, canciones, sistema
from stems.etapas import ETAPAS, PISTAS, PROFUNDIDADES

PAGINAS = {archivo.name: archivo for archivo in (Path(__file__).parent / "web").iterdir()}  # solo esto se sirve
LOCALES = ("127.0.0.1", "localhost", "[::1]")
TIPOS = mimetypes.MimeTypes()  # sin mirar el registro de Windows, donde .js puede figurar como texto
TRAMO_MAXIMO = 30 * audio.FRECUENCIA


def _continuar(cancion: canciones.Cancion) -> None:
    trabajo = sistema.lanzar([sys.executable, "-m", "stems", "continuar", cancion.id])
    threading.Thread(target=trabajo.wait, daemon=True).start()


def _profundidad(texto: str) -> str:
    if texto not in PROFUNDIDADES:
        raise ValueError(f"profundidad desconocida: {texto}")
    return texto


class Pedido(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    # Respuestas

    def _cabeceras(self, tipo: str, largo: int, estado=HTTPStatus.OK) -> None:
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(largo))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _bytes(self, datos: bytes, tipo: str, estado=HTTPStatus.OK) -> None:
        self._cabeceras(tipo, len(datos), estado)
        self.wfile.write(datos)

    def _json(self, datos, estado=HTTPStatus.OK) -> None:
        self._bytes(json.dumps(datos, ensure_ascii=False).encode(), "application/json; charset=utf-8", estado)

    def _archivo(self, archivo: Path) -> None:
        tipo = TIPOS.guess_type(archivo.name)[0] or "application/octet-stream"
        self._cabeceras(tipo, archivo.stat().st_size)
        with archivo.open("rb") as f:
            shutil.copyfileobj(f, self.wfile, 1 << 20)

    # Acciones

    def inicio(self):
        self._json({
            "etapas": [{"clave": e.clave, "nombre": e.nombre, "entrada": e.entrada, "pistas": list(e.salidas.values())}
                       for e in ETAPAS],
            "pistas": {c: {"nombre": p.nombre, "madre": p.madre} for c, p in PISTAS.items()},
            "frecuencia": audio.FRECUENCIA,
        })

    def lista(self):
        self._json([c.resumen() for c in canciones.todas()])

    def subir(self):
        """El cuerpo es el archivo tal cual."""
        hasta = _profundidad(self.consulta["hasta"])
        nombre = Path(self.consulta["nombre"]).name
        with tempfile.TemporaryDirectory() as temporal:
            subida = Path(temporal) / f"subida{Path(nombre).suffix}"
            falta = int(self.headers["Content-Length"])
            with subida.open("wb") as f:
                while falta and (trozo := self.rfile.read(min(falta, 1 << 20))):
                    f.write(trozo)
                    falta -= len(trozo)
            if falta:
                raise ValueError("la subida se cortó")
            cancion = canciones.crear(subida, hasta, Path(nombre).stem)
        self._pedir(cancion, hasta)

    def seguir(self, cancion):
        self._pedir(cancion, _profundidad(self.consulta["hasta"]))

    def _pedir(self, cancion, hasta):
        if cancion.pedir(hasta):
            _continuar(cancion)
        self._json(cancion.resumen())

    def cancelar(self, cancion):
        cancion.cancelar()
        self._json(cancion.resumen())

    def borrar(self, cancion):
        cancion.borrar()
        self._json({})

    def sonido(self, cancion, pista):
        """Un tramo de una pista en PCM de 16 bits, para que la web toque todas a la vez sin desfase."""
        desde, cuantos = (max(0, int(self.consulta[c])) for c in ("desde", "cuantos"))
        tramo = audio.leer(cancion.archivo(pista), desde, min(cuantos, TRAMO_MAXIMO))
        self._bytes(audio.pcm16(tramo), "application/octet-stream")

    def carpeta(self, cancion):
        """Abre la carpeta de la canción en el explorador de archivos de este computador."""
        try:
            sistema.mostrar_carpeta(cancion.carpeta)
        except (OSError, subprocess.SubprocessError):
            raise ValueError(f"no se pudo abrir la carpeta; está en {cancion.carpeta}") from None
        self._json({})

    RUTAS = {("GET", "inicio"): inicio, ("GET", "canciones"): lista, ("POST", "canciones"): subir}
    RUTAS_CANCION = {("DELETE", "borrar"): borrar, ("POST", "seguir"): seguir, ("POST", "cancelar"): cancelar,
                     ("POST", "carpeta"): carpeta, ("GET", "sonido"): sonido}

    # Entrada

    def _permitido(self) -> bool:
        """Solo este computador, y los cambios solo desde esta página (otra web no puede mandar X-Stems)."""
        return self.headers.get("Host", "").rpartition(":")[0] in LOCALES and (self.command == "GET" or "X-Stems" in self.headers)

    def _atender(self) -> None:
        direccion = urlsplit(self.path)
        self.consulta = {c: v[0] for c, v in parse_qs(direccion.query).items()}
        partes = [unquote(p) for p in direccion.path.strip("/").split("/")]
        try:
            if not self._permitido():
                self._json({"error": "pedido no permitido"}, HTTPStatus.FORBIDDEN)
            elif partes[0] != "api":
                self._archivo(PAGINAS["/".join(partes) or "index.html"])
            elif len(partes) < 3:
                self.RUTAS[self.command, partes[1]](self)
            else:
                accion = self.RUTAS_CANCION[self.command, partes[3] if len(partes) > 3 else "borrar"]
                accion(self, canciones.buscar(partes[2]), *partes[4:])
        except KeyError as error:
            self.close_connection = True
            self._json({"error": f"no existe o falta: {error}"}, HTTPStatus.NOT_FOUND)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as error:
            self.close_connection = True  # puede quedar cuerpo sin leer
            self._json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    do_GET = do_POST = do_DELETE = _atender


class Servidor(ThreadingHTTPServer):
    allow_reuse_address = not sistema.WINDOWS  # ahí dejaría que dos programas usen el mismo puerto


def abrir(puerto: int, navegador: bool) -> None:
    direccion = f"http://127.0.0.1:{puerto}"
    try:
        servidor = Servidor(("127.0.0.1", puerto), Pedido)
    except OSError:
        raise ValueError(f"el puerto {puerto} está ocupado; si Stems ya está abierto, entra a {direccion}") from None
    print(f"Stems está abierto en {direccion}. Se cierra con Ctrl+C.", flush=True)
    if navegador:
        threading.Timer(0.3, webbrowser.open, [direccion]).start()
    servidor.serve_forever()
