"""Uso desde la terminal. Con --json, la salida es una línea JSON por evento, pensada para agentes."""
import argparse
import json
import signal
import sys
from pathlib import Path

from stems import canciones, motor
from stems.etapas import PROFUNDIDADES

ANCHO = 28
FASES = {"cargando": "cargando el modelo", "bajando": "bajando el modelo (solo la primera vez)", "separando": ""}


def _linea(datos: dict) -> None:
    print(json.dumps(datos, ensure_ascii=False), flush=True)


def _barra(avance: dict) -> None:
    lleno = round(ANCHO * avance["total"])
    detalle = FASES[avance["fase"]] or (f"quedan {_reloj(avance['restante'])}" if avance["restante"] is not None else "")
    texto = f"{'█' * lleno}{'░' * (ANCHO - lleno)} {avance['total']:4.0%}  {avance['nombre']}  {detalle}"
    print(f"\r\033[K{texto}", end="", file=sys.stderr, flush=True)


def _reloj(segundos: float) -> str:
    return f"{int(segundos) // 60}:{int(segundos) % 60:02}"


def _separar_y_contar(cancion: canciones.Cancion, en_json: bool) -> None:
    if en_json:
        motor.separar(cancion, lambda avance: _linea({"evento": "avance", "id": cancion.id, **avance}))
    else:
        motor.separar(cancion, _barra)
        print(file=sys.stderr)


def _mostrar(cancion: canciones.Cancion, en_json: bool) -> None:
    resumen = cancion.resumen()
    if en_json:
        for medidas in (resumen, *resumen["pistas"].values()):
            del medidas["forma"]  # solo sirve para dibujar
        _linea({"evento": resumen["estado"], **resumen})
        return
    print(f"{cancion.id}  ({_reloj(resumen['duracion'])}, {resumen['estado']})\n{cancion.carpeta}")
    for clave, pista in resumen["pistas"].items():
        print(f"  {clave:13} {pista['nivel']:6.1f} dB  {Path(pista['archivo']).name}")


def separar(args) -> None:
    for ruta in args.canciones:
        cancion = canciones.crear(ruta, args.hasta)
        if cancion.pedir(args.hasta):
            _separar_y_contar(cancion, args.json)
        elif cancion.activa:
            raise ValueError(f"«{cancion.id}» ya se está separando")
        _mostrar(cancion, args.json)


def continuar(args) -> None:
    cancion = canciones.buscar(args.cancion)
    if cancion.datos["estado"] == "espera":
        motor.separar(cancion)


def lista(args) -> None:
    for cancion in canciones.todas():
        if args.json:
            resumen = cancion.resumen()
            _linea({c: resumen[c] for c in ("id", "estado", "hasta", "duracion", "avance", "error", "carpeta")})
        else:
            avance = cancion.datos["avance"]
            cuanto = format(avance["total"], ".0%") if avance else ""
            print(f"{cancion.datos['estado']:10} {cuanto:>4}  {cancion.id}")


def ver(args) -> None:
    _mostrar(canciones.buscar(args.cancion), args.json)


def cancelar(args) -> None:
    canciones.buscar(args.cancion).cancelar()


def abrir(args) -> None:
    from stems import servidor
    servidor.abrir(args.puerto, args.navegador)


def _argumentos() -> argparse.ArgumentParser:
    raiz = argparse.ArgumentParser(prog="stems", description="Separa canciones en pistas. Sin orden, abre la interfaz.")
    comun = argparse.ArgumentParser(add_help=False)
    comun.add_argument("--json", action="store_true", help="una línea JSON por evento")
    ordenes = raiz.add_subparsers(dest="orden", metavar="orden")

    def orden(funcion, ayuda, padres=(comun,)):
        nueva = ordenes.add_parser(funcion.__name__, help=ayuda, description=ayuda, parents=padres)
        nueva.set_defaults(funcion=funcion)
        return nueva

    o = orden(separar, "Separa una o más canciones y espera a que terminen")
    o.add_argument("canciones", nargs="+", type=Path)
    o.add_argument("--hasta", choices=PROFUNDIDADES, default="instrumentos", help="qué tan a fondo (por defecto: instrumentos)")
    orden(lista, "Las canciones guardadas y su estado")
    orden(ver, "Las pistas de una canción").add_argument("cancion")
    orden(cancelar, "Detiene una separación en curso", ()).add_argument("cancion")
    orden(continuar, "Sigue una canción en espera (lo usa la interfaz)", ()).add_argument("cancion")
    o = orden(abrir, "Abre la interfaz en el navegador", ())
    o.add_argument("--puerto", type=int, default=8745)
    o.add_argument("--sin-navegador", dest="navegador", action="store_false")
    return raiz


def _interrumpir(*_):
    raise KeyboardInterrupt


def main() -> None:
    signal.signal(signal.SIGTERM, _interrumpir)  # cancelar limpia igual que Ctrl+C
    args = _argumentos().parse_args(sys.argv[1:] or ["abrir"])
    try:
        args.funcion(args)
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as error:
        if getattr(args, "json", False):
            _linea({"evento": "error", "error": str(error)})
        print(f"\nstems: {error}", file=sys.stderr)
        sys.exit(1)
