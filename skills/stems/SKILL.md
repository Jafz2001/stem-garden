---
name: stems
description: Separar canciones en pistas (voz, instrumental, batería, bajo, guitarra, piano, otros, y la batería por piezas) con el programa local Stems. Úsala cuando pidan stems, sacar o aislar la voz, un instrumental o karaoke, o un instrumento suelto de una canción.
---

# Stems

El programa es `stems`, en la raíz del repositorio: dos carpetas más arriba de esta skill, siguiendo el enlace si lo hay
(`realpath`). No hace falta abrir la página.

1. **Separa** en segundo plano, con la profundidad mínima que sirva:

   ```sh
   <repo>/stems separar "/ruta/cancion.flac" --hasta voz --json
   ```

   | `--hasta` | Entrega |
   |---|---|
   | `voz` | voz, instrumental |
   | `instrumentos` (por defecto) | además batería, bajo, guitarra, piano, otros, restos |
   | `piezas` | además bombo, caja, toms, hihat, ride, crash |

2. **Sigue el avance** con la última línea: `total` va de 0 a 1 y `restante` son segundos. La salida de error solo trae
   avisos de las librerías.
3. **Usa las rutas** de la última línea: `{"evento": "lista", "pistas": {"voz": {"archivo": "…", "nivel": -29.2}}}`. Son
   WAV flotantes de 44,1 kHz estéreo, todos del mismo largo y alineados con la canción.

- Si termina con código 1, la última línea es `{"evento": "error", "error": "…"}`.
- Repetir una orden es seguro: lo ya separado no se vuelve a hacer. Con más profundidad, sigue desde donde quedó.
- Las hijas suman a su madre: voz + instrumental es la canción, y batería + bajo + guitarra + piano + otros + restos es
  el instrumental. No sumes una pista con sus hijas.
- `nivel` bajo -60 dB significa que ese instrumento casi no está en la canción.
- Se separa una a la vez; si hay otra en curso, espera su turno.
- `<repo>/stems lista --json` y `ver "<id>" --json` muestran lo que ya hay. `cancelar "<id>"` detiene una.
