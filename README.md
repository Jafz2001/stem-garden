# Stems

Separa una canción en voz, batería, bajo, guitarra, piano y otros, y la batería en bombo, caja, toms, hi-hat, ride y
crash. Corre entero en tu computador, desde una página web o desde la terminal.

![La canción crece como una planta y cada instrumento abre su flor](docs/stems.png)

*Stem* también es «tallo»: la canción crece y se ramifica mientras se separa, y ese crecimiento es la barra de progreso.
Cada flor tiene la forma del volumen de su pista, así que cada canción da un ramo distinto.

## Abrir

Necesitas Mac o Linux, [Python](https://www.python.org/downloads/) 3.10 a 3.13 y ffmpeg (`brew install ffmpeg` o
`sudo apt install ffmpeg`).

```sh
git clone https://github.com/Jafz2001/stems && cd stems
./stems
```

La primera vez instala lo que falta, unos 3 GB, y baja cada modelo cuando se usa, unos 2 GB en total. Después se abre en
<http://127.0.0.1:8745>. En Mac también sirve el doble clic en `Stems.command`.

## Usar

- **Suelta una canción** en la página y elige hasta dónde separarla. Después puedes seguir desde donde quedó.
- **Toca una flor** para oír solo esa pista, y **la raíz** para oír todo. Al cambiar, sigue en el mismo segundo.
- **Las pistas quedan guardadas** en `salida/<canción>/`, en WAV de 44,1 kHz. Un clic en la ruta abre la carpeta.

Con una RTX 3060, una canción de 4 minutos tarda unos 2 minutos. En un Mac M1, unos 30. Se separa una a la vez; las demás
esperan su turno.

## Desde la terminal o con un agente

```sh
./stems separar cancion.flac                    # voz e instrumentos
./stems separar cancion.flac --hasta piezas     # también la batería por piezas; --hasta voz, solo voz e instrumental
./stems lista                                   # las canciones y su estado
./stems ver "cancion"                           # sus pistas, con volumen y ruta
./stems cancelar "cancion"
```

Con `--json`, `separar`, `lista` y `ver` escriben una línea JSON por evento. Lo que se lanza en la terminal se ve en la
página, y al revés. Repetir una canción ya separada no la vuelve a procesar: responde con lo que hay.

[`skills/stems`](skills/stems/SKILL.md) le enseña a Claude Code a usarlo. Para tenerla en todos tus proyectos:

```sh
ln -s "$PWD/skills/stems" ~/.claude/skills/stems
```

## Cómo está hecho

| Archivo | Qué hace |
|---|---|
| `etapas.py` | Las etapas, sus modelos y las pistas que salen de cada uno |
| `motor.py` | Separa y cuenta el avance |
| `canciones.py` | Las canciones guardadas. Cada una lleva su estado en `stems.json` |
| `audio.py` | Leer, convertir y medir sonido |
| `cli.py`, `servidor.py`, `web/` | La terminal y la página |

`STEMS_SALIDA` y `STEMS_MODELOS` cambian las carpetas de las canciones y de los modelos.

Pruebas: `.venv/bin/python -m pip install -e ".[pruebas]"`, y luego `.venv/bin/python -m pytest` y `.venv/bin/ruff check .`

## Licencia y créditos

El código de este repositorio tiene licencia [MIT](LICENSE). La separación la hace
[audio-separator](https://github.com/nomadkaraoke/python-audio-separator), también MIT. La letra es
[Familjen Grotesk](https://github.com/Familjen/Familjen-Grotesk), con licencia SIL Open Font.

Los modelos no vienen aquí: se bajan de sus publicaciones la primera vez, y la licencia MIT de este código no los cubre.

| Modelo | Para qué | Licencia de los pesos |
|---|---|---|
| [MelBand RoFormer Vocals](https://huggingface.co/KimberleyJSN/melbandroformer), de Kimberley Jensen | Voz e instrumental | MIT |
| BS-RoFormer SW, difundido por jarredou | Instrumentos | Sin licencia publicada |
| MDX23C DrumSep, de aufr33 y jarredou | Piezas de la batería | Sin licencia publicada |

Si vas a usar los dos últimos en algo comercial, pide permiso a sus autores.
