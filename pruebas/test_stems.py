"""Todo el recorrido con un separador falso: no necesita modelos ni tarjeta gráfica."""
import http.client
import json
import os
import subprocess
import sys
import threading
import time
from urllib.parse import quote

import numpy as np
import pytest
import soundfile as sf

from stems import audio, canciones, cli, motor, servidor, sistema
from stems.etapas import ETAPAS, PISTAS

sistema.asegurar_ffmpeg()


@pytest.fixture(autouse=True)
def salida(tmp_path, monkeypatch):
    for modulo in (canciones, motor):
        monkeypatch.setattr(modulo, "SALIDA", tmp_path / "salida")
    return tmp_path / "salida"


@pytest.fixture
def tema(tmp_path):
    archivo = tmp_path / "Tema.wav"
    t = np.arange(2 * audio.FRECUENCIA) / audio.FRECUENCIA
    onda = 0.9 * np.sin(2 * np.pi * 220 * t)
    sf.write(archivo, np.stack([onda, onda], 1), audio.FRECUENCIA)
    return archivo


def repartir(etapa, entrada, carpeta, avisar):
    """Reparte la entrada en partes iguales, una por stem."""
    sonido, hechos = audio.leer(entrada), {}
    avisar("cargando", 0)
    for i, stem in enumerate(etapa.salidas, 1):
        hechos[stem] = carpeta / f"{stem}.wav"
        audio.escribir(hechos[stem], sonido / len(etapa.salidas))
        avisar("separando", i / len(etapa.salidas))
    return hechos


def separada(tema, hasta="piezas"):
    cancion = canciones.crear(tema, hasta)
    assert cancion.pedir(hasta)
    motor.separar(cancion, separador=repartir)
    return canciones.buscar(cancion.id)


def test_separa_todo_y_conserva_el_volumen(tema):
    cancion = separada(tema)
    assert cancion.datos["estado"] == "lista"
    assert set(cancion.datos["pistas"]) == set(PISTAS)
    original = audio.leer(tema)
    for etapa in ETAPAS:
        entrada = audio.leer(cancion.archivo(etapa.entrada)) if etapa.entrada else original
        assert np.allclose(sum(audio.leer(cancion.archivo(c)) for c in etapa.salidas.values()), entrada, atol=1e-4)
    assert not cancion.original.exists() and not list(cancion.carpeta.glob(".trabajo-*"))


def test_el_avance_solo_sube_y_llega_al_final(tema):
    cancion, vistos = canciones.crear(tema, "piezas"), []
    cancion.pedir("piezas")
    motor.separar(cancion, vistos.append, repartir)
    totales = [a["total"] for a in vistos]
    assert totales == sorted(totales) and totales[-1] == 1
    assert {a["etapa"] for a in vistos} == {e.clave for e in ETAPAS}


def test_ampliar_solo_hace_lo_que_falta(tema):
    cancion, usadas = separada(tema, "voz"), []
    assert cancion.pedir("instrumentos")
    motor.separar(cancion, separador=lambda etapa, *resto: usadas.append(etapa.clave) or repartir(etapa, *resto))
    assert usadas == ["instrumentos"]
    assert not cancion.pedir("voz") and cancion.datos["hasta"] == "instrumentos"


def test_el_mismo_archivo_no_se_repite_y_otro_igual_nombrado_si(tema, tmp_path):
    primera = canciones.crear(tema, "voz")
    assert canciones.crear(tema, "voz").id == primera.id
    otra = tmp_path / "otra" / tema.name
    otra.parent.mkdir()
    sf.write(otra, np.zeros((1000, 2)), audio.FRECUENCIA)
    assert canciones.crear(otra, "voz").id == "Tema (2)"


def test_consultar_el_proceso_no_impide_tomarla(tema):
    cancion = canciones.crear(tema, "voz")
    with cancion.tomar():
        assert cancion.proceso() == os.getpid()
    with (cancion.carpeta / ".proceso").open() as consulta:
        assert sistema.bloquear(consulta, compartido=True)
        threading.Timer(0.2, consulta.close).start()
        with cancion.tomar():
            pass
    assert cancion.proceso() is None


def test_cancelar_conserva_las_pistas_terminadas(tema):
    cancion = canciones.crear(tema, "piezas")
    cancion.pedir("piezas")

    def cancelada_en_la_segunda(etapa, *resto):
        if etapa.clave == "instrumentos":
            raise KeyboardInterrupt
        return repartir(etapa, *resto)
    with pytest.raises(KeyboardInterrupt):
        motor.separar(cancion, separador=cancelada_en_la_segunda)
    cancion = canciones.buscar(cancion.id)
    assert cancion.datos["estado"] == "cancelada" and list(cancion.datos["pistas"]) == ["voz", "instrumental"]


def test_cancelar_detiene_el_proceso_y_limpia(tema, salida):
    cancion = canciones.crear(tema, "voz")
    cancion.pedir("voz")
    (cancion.carpeta / ".proceso").write_text("999999")  # de un proceso que murió de golpe
    programa = ("import sys, time; from stems import cli, motor; sys.argv = ['stems', 'continuar', 'Tema'];"
                "motor.separar.__defaults__ = (print, lambda *_: time.sleep(60)); cli.main()")
    entorno = os.environ | {"STEMS_SALIDA": str(salida), "PYTHONPATH": os.pathsep.join(sys.path)}
    trabajo = subprocess.Popen([sys.executable, "-c", programa], env=entorno)
    limite = time.monotonic() + 30
    while not list(cancion.carpeta.glob(f"{canciones.TRABAJO}*/entrada.wav")):
        assert time.monotonic() < limite and trabajo.poll() is None
        time.sleep(0.05)
    cancion = canciones.buscar(cancion.id)
    assert cancion.datos["estado"] == "separando"
    cancion.cancelar()
    assert trabajo.wait(5) and canciones.buscar(cancion.id).datos["estado"] == "cancelada"
    assert not list(cancion.carpeta.glob(f"{canciones.TRABAJO}*"))
    cancion.borrar()
    assert not cancion.carpeta.exists()


def test_leer_la_ficha_mientras_se_escribe(tema):
    cancion = canciones.crear(tema, "voz")
    escritor = threading.Thread(target=lambda: [cancion.guardar(avance=i) for i in range(300)])
    escritor.start()
    while escritor.is_alive():
        canciones.buscar(cancion.id)
    assert canciones.buscar(cancion.id).datos["avance"] == 299


def test_un_archivo_sin_audio_no_deja_carpeta(tmp_path, salida):
    malo = tmp_path / "nota.txt"
    malo.write_text("año", encoding="utf-8")
    with pytest.raises(ValueError, match="no se pudo leer"):
        canciones.crear(malo, "voz")
    assert not list(salida.iterdir())


def test_error_del_modelo_queda_en_la_ficha_y_se_puede_seguir(tema):
    cancion = canciones.crear(tema, "voz")
    cancion.pedir("voz")
    with pytest.raises(RuntimeError):
        motor.separar(cancion, separador=lambda *_: {})
    cancion = canciones.buscar(cancion.id)
    assert cancion.datos["estado"] == "error" and "no entregó" in cancion.datos["error"]
    assert cancion.pedir("voz")
    motor.separar(cancion, separador=repartir)
    assert cancion.datos["estado"] == "lista"


def test_proceso_muerto_se_nota(tema):
    cancion = canciones.crear(tema, "voz")
    cancion.pedir("voz")
    cancion.guardar(estado="separando", pedida=time.time() - 2 * canciones.ARRANQUE)
    assert canciones.buscar(cancion.id).datos["estado"] == "error"
    with cancion.tomar():
        assert canciones.buscar(cancion.id).datos["estado"] == "separando"
        with pytest.raises(ValueError, match="ya se está separando"), canciones.buscar(cancion.id).tomar():
            pass


def test_separar_en_json_y_los_errores(tema, monkeypatch, capsys):
    monkeypatch.setattr(motor.separar, "__defaults__", (motor.separar.__defaults__[0], repartir))
    monkeypatch.setattr("sys.argv", ["stems", "separar", str(tema), "--hasta", "voz", "--json"])
    cli.main()
    eventos = [json.loads(linea) for linea in capsys.readouterr().out.splitlines()]
    assert eventos[0]["evento"] == "avance" and eventos[-1]["evento"] == "lista"
    assert "forma" not in eventos[-1]["pistas"]["voz"]
    monkeypatch.setattr("sys.argv", ["stems", "ver", "nada", "--json"])
    with pytest.raises(SystemExit) as salida:
        cli.main()
    assert salida.value.code == 1 and json.loads(capsys.readouterr().out)["evento"] == "error"


@pytest.fixture
def web(monkeypatch):
    monkeypatch.setattr(servidor, "_continuar", lambda cancion: motor.separar(cancion, separador=repartir))
    servicio = servidor.Servidor(("127.0.0.1", 0), servidor.Pedido)
    threading.Thread(target=servicio.serve_forever, daemon=True).start()

    def pedir(metodo, ruta, cuerpo=None, propio=True, **cabeceras):
        conexion = http.client.HTTPConnection("127.0.0.1", servicio.server_port)
        conexion.request(metodo, ruta, cuerpo, ({"X-Stems": "1"} if propio else {}) | cabeceras)
        respuesta = conexion.getresponse()
        return respuesta.status, respuesta.read(), respuesta.headers["Content-Type"]
    yield pedir
    servicio.shutdown()
    servicio.server_close()


def test_la_web_de_principio_a_fin(web, tema):
    estado, cuerpo, _ = web("POST", f"/api/canciones?hasta=piezas&nombre={quote('Canción ñ.wav')}", tema.read_bytes())
    assert estado == 200 and json.loads(cuerpo)["id"] == "Canción ñ"
    ruta = f"/api/canciones/{quote('Canción ñ')}"
    assert json.loads(web("GET", "/api/canciones")[1])[0]["estado"] == "lista"
    assert len(web("GET", f"{ruta}/sonido/voz?desde=10&cuantos=100")[1]) == 100 * 2 * 2
    assert web("GET", "/")[0] == 200 and "javascript" in web("GET", "/app.js")[2]
    assert web("DELETE", ruta)[0] == 200
    assert json.loads(web("GET", "/api/canciones")[1]) == []


def test_la_web_rechaza_lo_ajeno(web, tema, salida):
    separada(tema, "voz")
    assert web("GET", "/api/canciones", Host="malo.com:80")[0] == 403
    assert web("DELETE", "/api/canciones/Tema", propio=False)[0] == 403
    assert web("GET", "/..%2Fcli.py")[0] == 404
    assert web("DELETE", "/api/canciones/..")[0] == 400
    assert (salida / "Tema").exists()
