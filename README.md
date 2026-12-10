# Overlay de leveling para Path of Exile 2

Overlay personal para Windows que te guía por la campaña: detecta en qué zona
estás leyendo `Client.txt`, te dice a dónde ir después según **tu** ruta y
muestra tus notas.

> ¿Solo quieres usarlo? La [guía de uso](GUIA_DE_USO.md) explica, sin
> tecnicismos, qué hace falta, cómo se instala y cómo escribir tu propia guía.
> Este README es la referencia técnica.

- [Instalación](#instalación)
- [Uso](#uso)
- [Formato de la ruta](#formato-de-la-ruta)
- [Notas y etiquetas](#notas-y-etiquetas)
- [Ventana de nivel](#ventana-de-nivel)
- [Hotkeys](#hotkeys)
- [Configuración](#configuración)
- [Nombres e ids de zona](#nombres-e-ids-de-zona)
- [Probar sin abrir el juego](#probar-sin-abrir-el-juego)
- [Empaquetar como .exe](#empaquetar-como-exe)
- [Comprobaciones en el juego](#comprobaciones-en-el-juego)
- [Qué toca y qué no](#qué-toca-y-qué-no)

## Instalación

Necesitas Windows y Python 3.10 o superior.

1. Ejecuta `instalar.bat` (doble clic). Crea el entorno `.venv` e instala
   PySide6 y PyYAML. Es el único momento en que hace falta internet.
2. Revisa `config.yaml`: la ruta de `client_txt` ya apunta a tu instalación de Steam.

A mano sería:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Uso

| Archivo | Qué hace |
| --- | --- |
| `iniciar.bat` | Abre el overlay con una consola donde se ve cada cambio de zona (nombre, id y paso). Se cierra con `Ctrl+C` o cerrando la consola. |
| `iniciar_sin_consola.bat` | Lo mismo sin consola. |

En ambos casos hay un icono **P2** junto al reloj de Windows: clic derecho para
mostrar/ocultar, mover, recargar la ruta, cambiar de paso o **Salir**.

El juego tiene que estar en **ventana sin bordes** (o ventana). Sobre pantalla
completa exclusiva no se puede dibujar.

El overlay muestra:

- la zona actual (y su nivel; el id interno si activas `mostrar_id_zona`),
- el paso por el que vas y su objetivo,
- las notas activas del paso y de la zona,
- una vista previa del paso siguiente,
- un aviso naranja si estás fuera de ruta y uno rojo si la ruta tiene errores.

Debajo va la [ventana de nivel](#ventana-de-nivel): si vas underlevel, normal u
overlevel para la zona, las zonas buenas de exp y las armas nuevas del vendor.

Solo se ven mientras PoE2 es la ventana activa, no capturan clics y nunca toman el foco.

## Formato de la ruta

La ruta la escribes tú en un archivo YAML. `ruta_ejemplo.yaml` es **solo un
ejemplo de formato** (4 pasos con texto de relleno): cópialo como
`mi_ruta.yaml`, escribe tus pasos y pon `ruta: mi_ruta.yaml` en `config.yaml`.

```yaml
nombre: "Mi ruta"                 # opcional

pasos:                            # lista ORDENADA; se recorre de arriba abajo
  - zona: "Clearfell"             # zona por su nombre visible...
    objetivo: "A dónde ir ahora"  # obligatorio
    notas:                        # opcional
      - boss: "El boss X da una support gem"

  - id: G1_town                   # ...o por su id interno
    objetivo: "Otro objetivo"

  - zona: "The Grelwood"          # con los dos: se reconoce por el id
    id: G1_4                      # y «zona» es el nombre que se muestra
    objetivo: "Texto con dos puntos: siempre entre comillas"

notas_de_zona:                    # opcional (ver «Notas y etiquetas»)
  - id: G1_town
    notas:
      - aviso: "Sale siempre que entras en esta zona"
```

Cada paso tiene:

| Campo | Obligatorio | Significado |
| --- | --- | --- |
| `zona` | uno de los dos | Nombre visible de la zona, tal como sale en tu juego. No distingue mayúsculas. |
| `id` | uno de los dos | Id interno de la zona (p. ej. `G1_4`). No cambia con el idioma del juego. |
| `objetivo` | sí | Lo que el overlay te dice que hagas mientras estás en ese paso. |
| `notas` | no | Lista de notas del paso. |

### Cómo avanza

Al entrar en una zona, por este orden:

1. **Es la zona del paso actual** → no cambia nada. Reentrar, morir o volver
   desde la ciudad no desincroniza.
2. **Es la zona del paso siguiente** → avanza un paso.
3. **Es una ciudad o un hideout** (`zonas_neutrales`) → no cambia nada ni avisa.
4. **Cualquier otra** → aviso «Fuera de ruta». Nunca salta pasos solo; si esa
   zona aparece en otro paso, el aviso te dice en cuál para que vayas con los hotkeys.

Consecuencias que conviene saber:

- La misma zona puede salir en varios pasos (revisitas): cuenta el orden.
- Si un paso espera una ciudad, **cualquier** vuelta a esa ciudad lo hará
  avanzar cuando sea el paso siguiente.
- Dos pasos seguidos en la misma zona no avanzan solos (no hay cambio de zona
  entre ellos): se pasa con el hotkey de paso siguiente. La consola lo avisa al cargar.

### Recarga y errores

La ruta se recarga sola cada vez que guardas el archivo (y con su hotkey). Si
tiene un error, el overlay sigue con la última versión válida y muestra el
archivo, la **línea** y el motivo, por ejemplo:

```
mi_ruta.yaml, línea 14: al paso 3 le falta «objetivo»
mi_ruta.yaml, línea 9: clave desconocida «objetvo» en el paso 2. ¿Querías decir «objetivo»?
mi_ruta.yaml, línea 21: YAML mal formado, columna 1: found character '\t' ... — hay un tabulador: sangra con espacios
```

En la consola salen todos los errores; en el overlay, el primero y cuántos más hay.

Tres reglas de YAML que evitan casi todos los errores: sangra con espacios
(nunca tabuladores), alinea los campos de un mismo paso y pon entre comillas
cualquier texto que lleve `: ` o empiece por un símbolo.

El progreso (paso actual) se guarda en `progreso.json` y se retoma al abrir.
Si cambias `ruta:` a otro archivo, empieza en el paso 1.

## Notas y etiquetas

Una nota es un texto con una etiqueta (`boss`, `recompensa`, `gema`, `aviso`,
`nivel` —el nivel recomendado, en púrpura— o la que quieras inventar). Se puede escribir de tres formas:

```yaml
notas:
  - boss: "El boss X da una support gem"   # etiqueta: texto
  - etiqueta: recompensa                   # forma larga
    texto: "..."
  - "Texto sin etiqueta"                   # lleva la etiqueta «nota»
```

Hay dos sitios donde ponerlas:

- **En un paso** (`notas:` dentro del paso): se ven mientras ese paso es el actual.
- **En una zona** (`notas_de_zona:` al final del archivo): se ven siempre que
  estés en esa zona, vayas por el paso que vayas.

Para ocultar todas las notas de una etiqueta, ponla a `false` en `config.yaml`:

```yaml
etiquetas:
  boss: true
  gema: false      # ninguna nota «gema» se muestra
```

Las etiquetas que no aparecen en esa lista se muestran. El color de cada una
se cambia en `colores_etiquetas`.

## Ventana de nivel

Segunda ventana, pegada bajo la de ruta (la sigue al moverla y al cambiar de
alto). Los datos salen de las guías de GuyThatDies
([exp](https://mobalytics.gg/poe-2/profile/guythatdies/guides/how-to-campaign-exp),
[armas](https://mobalytics.gg/poe-2/guides/campaign-martial-weapon-crafting)) y
están en `guia_nivel.yaml`, editable y recargado en caliente como la ruta.

**Nivel del personaje.** Sale de las líneas de subida de nivel de `Client.txt`:

```
... [INFO Client 28692] : Nombre (Monk) is now level 16
... [INFO Client 15064] : Nombre (Monje) es ahora nivel 8
```

No se exige una frase concreta (cambia con el idioma), solo la forma: mensaje
del sistema, nombre, clase entre paréntesis y un número al final. El chat no
puede imitarla. Reglas, pensadas para jugar en solitario:

- El personaje activo es **el último que sube de nivel** (el log también apunta
  las subidas de otros jugadores de la instancia y no dice con cuál has entrado).
- Entrar en The Riverbank (`G1_1`) con una semilla nueva es un personaje nuevo:
  nivel 1. Reentrar tras morir repite semilla y no cambia nada.
- Al arrancar se busca hacia atrás en el log la última subida de nivel (o
  entrada a The Riverbank) y se aplica si es posterior a lo guardado en
  `progreso.json`.
- `nivel_mas` / `nivel_menos` corrigen el nivel a mano.

**Penalización de exp.** Un monstruo da toda su exp si está a
`3 + nivel // 16` niveles o menos del personaje. Por cada nivel fuera de ese
margen (`d`), la exp se multiplica por `((nivel + 5) / (nivel + 5 + d^2.5))^1.3`.
El nivel de monstruo que se usa es el de la zona, que el log da en cada entrada
(`Generating level N`), así que las zonas cuyo nivel depende del orden en que
las haces se calculan bien.

**Veredicto.** Con el nivel de entrada de la zona en la guía (`nivel`) y el de
salida (el de entrada de la siguiente zona del acto o, en la última, `fin`):

| Veredicto | Cuándo |
| --- | --- |
| `UNDERLEVEL` | te falta 1 nivel o más para el de entrada |
| `OVERLEVEL` | superas en 1 nivel o más el de salida |
| `NORMAL` | el resto |

En las zonas de campaña que la guía no lista (o sin `nivel`), la referencia es
el nivel mínimo sin penalización en esa zona («mín» en la ventana). En
ciudades, hideouts y mapas no hay veredicto.

**Armas.** Cada tipo de arma tiene en `guia_nivel.yaml` el nivel de cada base
nueva. Al alcanzarlo sale «Nuevas armas en el vendor» y se queda hasta que
entras en una ciudad y vuelves a salir. Con `nivel.arma: auto` el tipo se
deduce de la clase del log con la tabla `clases` del mismo archivo (incluye
ascendencias y nombres en español).

Formato de `guia_nivel.yaml` (comentado dentro del archivo):

```yaml
actos:
  - nombre: "Acto 2"
    ids: "G2_*"                 # patrón de los ids del acto
    fin: 28.5                   # nivel al terminarlo
    zonas:                      # en el orden de la guía
      - id: "G2_3*"             # id interno (admite * y ?) o zona: "Nombre"
        zona: "The Halani Gates"
        nivel: 17               # nivel recomendado al entrar
        exp: buena              # buena | mala (opcional)
        nota: "..."             # opcional
armas:
  bow:
    nombre: "arco"
    bases:
      - { nivel: 16, base: "Recurve Bow", clave: true, nota: "..." }
clases:
  ranger: bow
  bruja: ninguna                # sin avisos de armas
```

Los errores de este archivo salen con archivo, línea y motivo, en la consola y
en la propia ventana, y se sigue con la última versión válida.

## Hotkeys

Se cambian en `config.yaml`, sección `hotkeys`.

| Acción | Por defecto | Qué hace |
| --- | --- | --- |
| `paso_siguiente` | `ctrl+alt+right` | Avanza un paso a mano. |
| `paso_anterior` | `ctrl+alt+left` | Retrocede un paso. |
| `mostrar_ocultar` | `ctrl+alt+h` | Muestra u oculta el overlay. |
| `reiniciar_ruta` | `ctrl+alt+shift+r` | Vuelve al paso 1 (sin confirmación). |
| `recargar_ruta` | `ctrl+alt+l` | Vuelve a leer el archivo de la ruta. |
| `modo_edicion` | `ctrl+alt+m` | Activa/desactiva mover la ventana con el ratón. La posición se guarda en `config.yaml`. |
| `mostrar_ocultar_nivel` | `ctrl+alt+n` | Muestra u oculta solo la ventana de nivel. |
| `nivel_mas` | `ctrl+alt+up` | Sube 1 el nivel del personaje (corrección a mano). |
| `nivel_menos` | `ctrl+alt+down` | Baja 1 el nivel del personaje. |

- Formato: modificadores (`ctrl`, `alt`, `shift`, `win`) y una tecla, unidos con `+`.
  Teclas: letras, números, `f1`-`f24`, `left`/`right`/`up`/`down`, `pageup`/`pagedown`,
  `home`/`end`, `insert`/`delete`, `space`, `tab`, `numpad0`-`numpad9`.
- Para desactivar uno, déjalo vacío: `recargar_ruta: ""`.
- Solo están activos mientras PoE2 tiene el foco (o en modo edición). En ese
  momento la combinación la recibe el overlay y **no** el juego, así que elige
  combinaciones que no uses jugando.
- En teclado español `AltGr` equivale a `ctrl+alt`: `AltGr+E` (€) dispararía un
  hotkey `ctrl+alt+e`. Los de por defecto evitan esas teclas.
- Los hotkeys solo controlan el overlay: no se envía ninguna tecla ni clic al juego.

## Configuración

Todo está en `config.yaml`, comentado línea a línea. Los cambios se aplican al
reiniciar el overlay.

| Clave | Significado |
| --- | --- |
| `client_txt` | Ruta de `Client.txt`. Entre comillas simples. |
| `ruta` | Archivo de la ruta (relativo a la carpeta de `config.yaml` o ruta completa). |
| `titulo_ventana_juego` | Título exacto de la ventana del juego (`Path of Exile 2`). |
| `ventana.x`, `ventana.y` | Posición. Se actualizan solas al mover la ventana en modo edición. |
| `ventana.ancho` | Ancho; el alto se ajusta al contenido. |
| `ventana.tam_fuente`, `ventana.fuente` | Tamaño (en puntos) y tipo de letra. |
| `ventana.opacidad` | Opacidad de toda la ventana, texto incluido (0.1 a 1). |
| `ventana.opacidad_fondo` | Opacidad del panel oscuro tras el texto (0 = sin fondo). |
| `ventana.mostrar_id_zona` | `true` para ver también el id interno de la zona actual. |
| `ventana.solo_con_juego_activo` | `false` para que se vea aunque PoE2 no tenga el foco. |
| `hotkeys` | Ver [Hotkeys](#hotkeys). |
| `etiquetas`, `colores_etiquetas` | Ver [Notas y etiquetas](#notas-y-etiquetas). |
| `zonas_neutrales` | Patrones de id de las zonas que nunca dan aviso de fuera de ruta. Por defecto `*_town` y `Hideout*`. |
| `nivel.mostrar` | `false` para no mostrar la [ventana de nivel](#ventana-de-nivel). |
| `nivel.guia` | Archivo de la guía de nivel (por defecto `guia_nivel.yaml`, junto a `config.yaml`). |
| `nivel.arma` | `auto` (según la clase del personaje), un tipo de arma de la guía (`bow`, `crossbow`, `quarterstaff`...) o `ninguna`. |

Las medidas van en píxeles de Windows, es decir, ya escaladas con el zoom de
pantalla (con el 150 % que tienes, `ancho: 460` son 690 píxeles reales).

## Nombres e ids de zona

Para escribir un paso necesitas el nombre exacto de la zona o su id. Tres formas de verlos:

- **La consola** de `iniciar.bat` escribe una línea por cada zona en la que entras:
  `Zona: The Grelwood (id G1_4, nv 4) -> avanza, paso 4/40`.
- **`mostrar_id_zona: true`** en `config.yaml` enseña el id en el propio overlay.
- **`tools\zonas_del_log.py`** lista las zonas que ya aparecen en tu `Client.txt`:

```powershell
.\.venv\Scripts\python.exe tools\zonas_del_log.py --ultimas 40
```

Sin `--ultimas` saca todas las zonas distintas del log con su id, nivel y nombre.

El nombre visible depende del idioma del juego (en tu log la misma zona sale
como «Clearfell Encampment» y como «Campamento de Sierraclara»); el id no. Si
cambias de idioma de vez en cuando, usa `id:`.

## Probar sin abrir el juego

El simulador escribe en un `Client.txt` de prueba (`pruebas\Client.txt`) líneas
con el mismo formato que el juego. Se niega a escribir en el `Client.txt` real.

En una terminal, el overlay leyendo el archivo de prueba y visible aunque el
juego no esté abierto:

```powershell
.\.venv\Scripts\python.exe -m poe_overlay --client-txt pruebas\Client.txt --siempre-visible
```

En otra, el simulador:

```powershell
.\.venv\Scripts\python.exe tools\simulador.py
```

En modo interactivo eliges zona por número y tienes comandos para reentrar
(`r`), ir a la ciudad (`c`), simular un inicio de sesión (`login`), una línea
de chat, vaciar el archivo (`truncar`)... Con `--demo` reproduce solo una
sesión real con reentradas, vueltas a la ciudad y revisitas. Para la ventana de
nivel: `nuevo [clase]` crea un personaje en The Riverbank y `nivel [n]` lo sube
de nivel.

La prueba usa el mismo `progreso.json` que tu partida: al terminar, reinicia la
ruta o vuelve a tu paso con los hotkeys.

Tests automáticos (parser, lectura del log, lógica de avance, formato de la
ruta, configuración, nivel y ventanas):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Opciones de línea de comandos del overlay: `--config`, `--client-txt`, `--ruta`,
`--siempre-visible` y `--ver-ventanas` (escribe en la consola el título de la
ventana activa cada vez que cambia).

## Empaquetar como .exe

Opcional. `empaquetar_exe.bat` instala PyInstaller en `.venv` y genera
`dist\PoE2Overlay.exe` (un solo archivo, sin consola), con una copia de
`config.yaml`, `ruta_ejemplo.yaml` y `guia_nivel.yaml` al lado. El `.exe` usa el
`config.yaml`, la ruta, la guía de nivel y el `progreso.json` de **su propia carpeta**. Se cierra desde el icono P2
junto al reloj.

## Comprobaciones en el juego

Lo que no se puede probar sin el juego abierto:

1. **Aparece y desaparece.** Con PoE2 en ventana sin bordes, el overlay se ve
   al estar en el juego y se oculta al hacer Alt+Tab. Si no aparece nunca,
   arranca con `iniciar.bat --ver-ventanas`, entra en el juego y copia el
   título que salga en la consola a `titulo_ventana_juego`.
2. **Detecta la zona.** Al cambiar de zona, en menos de un segundo cambia el
   nombre en el overlay y sale la línea en la consola.
3. **Avanza cuando toca.** Entra en la zona del paso siguiente: avanza. Muere,
   reentra y ve a la ciudad y vuelve: sigue en el mismo paso.
4. **Fuera de ruta.** Entra en una zona que no toca: aviso naranja y el paso no cambia.
5. **Hotkeys.** Cada uno hace lo suyo y ninguno choca con algo que uses en el
   juego (prueba también con el chat abierto).
6. **No estorba.** Haz clic «a través» del overlay: el clic llega al juego y el
   juego no pierde el foco.
7. **Mover y retomar.** Modo edición, arrastra, sal del modo edición; cierra y
   abre el overlay: conserva posición y paso.
8. **Editar en caliente.** Con el juego abierto, guarda la ruta con un error a
   propósito: sale el mensaje con la línea. Arréglalo y se recarga solo.
9. **Nivel.** Crea un personaje: la ventana de nivel pasa a nivel 1 en The
   Riverbank y sube contigo. El nivel de zona que muestra coincide con el del
   juego y, al llegar al nivel de una base de arma, sale el aviso del vendor y
   se va tras pasar por la ciudad.

## Qué toca y qué no

- La única fuente de datos del juego es `Client.txt`, abierto **solo para leer**.
- No lee la memoria del juego, no inyecta nada, no captura la pantalla y no toca
  ningún otro archivo del juego.
- No envía teclas ni clics al juego.
- No hace ninguna conexión de red.
- Para saber si PoE2 está en primer plano solo le pregunta a Windows el título
  de la ventana activa.

## Archivos

| Archivo | Contenido |
| --- | --- |
| `GUIA_DE_USO.md`, `docs/` | Guía de uso para quien solo quiere usarlo, y sus capturas. |
| `config.yaml` | Configuración. |
| `ruta_ejemplo.yaml` | Ejemplo de formato de la ruta. |
| `guia_nivel.yaml` | Niveles recomendados por zona, zonas buenas de exp y armas por nivel. |
| `progreso.json` | Progreso guardado: paso, zona y personaje (se crea solo). |
| `poe_overlay/log_parser.py`, `log_tailer.py` | Lectura de `Client.txt` y detección de zonas. |
| `poe_overlay/route.py`, `tracker.py` | Formato de la ruta y lógica de avance. |
| `poe_overlay/leveling.py`, `level_window.py` | Lógica de nivel (exp, guía, personaje, armas) y su ventana. |
| `poe_overlay/overlay.py`, `app.py`, `hotkeys.py`, `winutil.py` | Ventana, coordinación, hotkeys y utilidades de Windows. |
| `poe_overlay/config.py`, `state.py`, `yaml_lines.py` | Configuración, progreso y errores de YAML con línea. |
| `tools/simulador.py`, `tools/zonas_del_log.py` | Simulador y listado de zonas del log. |
| `tests/` | Tests. |
