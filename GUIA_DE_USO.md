# Guía de uso — Overlay de leveling para Path of Exile 2

Esta guía es para usar el overlay sin saber programar: qué necesitas, cómo se
instala, cómo se usa y cómo escribir **tu propia guía** de campaña.

**Qué es.** Una ventanita que se dibuja encima del juego y te dice en qué zona
estás, qué tienes que hacer ahora y a dónde vas después, siguiendo una lista de
pasos que escribes tú.

Debajo lleva una segunda ventana, la **ventana de nivel**, que te dice si vas
por debajo, bien o por encima de nivel para la zona, cuáles son las zonas buenas
de experiencia y cuándo hay armas nuevas en el vendor.

**Qué no es.** No trae ninguna guía de pasos hecha: los pasos los pones tú. Tampoco toca
el juego: solo lee el archivo de registro `Client.txt`, no envía teclas ni
clics, no lee la memoria del juego y no se conecta a internet.

![El overlay sobre el juego](docs/overlay_normal.png)

## Índice

1. [Qué necesitas](#1-qué-necesitas)
2. [Instalación](#2-instalación)
3. [Configuración inicial](#3-configuración-inicial)
4. [Uso diario](#4-uso-diario)
5. [Atajos de teclado](#5-atajos-de-teclado)
6. [Mover la ventana y cambiar su aspecto](#6-mover-la-ventana-y-cambiar-su-aspecto)
7. [Crear tu propia guía](#7-crear-tu-propia-guía)
8. [Problemas frecuentes](#8-problemas-frecuentes)
9. [Compartir el overlay o tu guía](#9-compartir-el-overlay-o-tu-guía)

---

## 1. Qué necesitas

| Requisito | Detalle |
| --- | --- |
| Sistema | Windows 10 u 11, de 64 bits. |
| Juego | Path of Exile 2, de Steam o del cliente propio, en cualquier idioma. |
| Modo de pantalla | El juego en **ventana sin bordes** («Windowed Fullscreen») o en ventana. En pantalla completa exclusiva el overlay no se ve. |
| Python | Versión **3.10 o superior**, de 64 bits. Solo para la versión con Python; con la versión `.exe` no hace falta. |
| Internet | Solo durante la instalación, para descargar dos componentes. Después no se usa. |
| Espacio en disco | Unos 250 MB la versión con Python; unos 40 MB la versión `.exe`. |
| Permisos | No hace falta ser administrador. |
| Editor de texto | El Bloc de notas vale para todo. |

Dos cosas más:

- Pon la carpeta del overlay en un sitio donde puedas guardar archivos
  (Escritorio, Documentos…), **no** dentro de «Archivos de programa».
- Si nunca has abierto el juego en este PC, ábrelo una vez antes: así se crea
  el archivo `Client.txt` que el overlay necesita leer.

---

## 2. Instalación

Hay dos versiones. Mira qué hay en tu carpeta:

- Si hay un archivo `PoE2Overlay.exe` → **versión .exe** (opción B).
- Si hay archivos `instalar.bat` e `iniciar.bat` → **versión con Python** (opción A).

### Opción A: versión con Python

1. **Instala Python** si no lo tienes: descárgalo de
   <https://www.python.org/downloads/> y, en la primera pantalla del
   instalador, marca la casilla **«Add python.exe to PATH»**.
2. Haz doble clic en **`instalar.bat`**. Tarda un par de minutos y termina con
   el mensaje «Listo. Abre el overlay con iniciar.bat».

Solo hay que hacerlo una vez. Si `instalar.bat` dice que no encuentra Python
3.10 o superior, es que falta el paso 1 (o tienes una versión más antigua):
instálalo y vuelve a ejecutar `instalar.bat`.

### Opción B: versión .exe

No hay que instalar nada. Deja `PoE2Overlay.exe`, `config.yaml` y el archivo de
la guía **juntos en la misma carpeta**.

Si el `.exe` te ha llegado por internet, la primera vez Windows puede mostrar
el aviso «Windows protegió su PC»: pulsa «Más información» y «Ejecutar de todas
formas».

---

## 3. Configuración inicial

Toda la configuración está en el archivo **`config.yaml`**. Ábrelo con clic
derecho → «Abrir con» → Bloc de notas. Lo único imprescindible es decirle dónde
está el `Client.txt` de tu juego:

```yaml
client_txt: 'C:\Program Files (x86)\Steam\steamapps\common\Path of Exile 2\logs\Client.txt'
```

Cómo encontrar tu `Client.txt`:

- **Steam:** en la Biblioteca, clic derecho sobre Path of Exile 2 →
  «Administrar» → «Ver archivos locales». Entra en la carpeta `logs`: ahí está
  `Client.txt`.
- **Cliente propio:** está en la carpeta donde instalaste el juego, dentro de
  `logs`. Normalmente
  `C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2\logs\Client.txt`.

Para copiar la ruta exacta: clic derecho sobre `Client.txt` → «Copiar como ruta
de acceso» (en Windows 10, mantén Mayús al hacer clic derecho). Pégala en
`config.yaml` y **cambia las comillas dobles por comillas simples**, como en el
ejemplo de arriba.

Guarda el archivo. Los cambios de `config.yaml` se aplican al cerrar y volver a
abrir el overlay.

---

## 4. Uso diario

### Abrirlo y cerrarlo

| Versión | Abrir | Cerrar |
| --- | --- | --- |
| Con Python | Doble clic en `iniciar.bat`. Se abre una ventana negra (consola) que va escribiendo cada zona en la que entras. | Cierra la consola, o usa el icono **P2**. |
| Con Python, sin consola | Doble clic en `iniciar_sin_consola.bat`. | Icono **P2**. |
| `.exe` | Doble clic en `PoE2Overlay.exe`. | Icono **P2**. |

El icono **P2** está junto al reloj de Windows (puede estar escondido tras la
flechita `^`). Con clic derecho tienes: mostrar/ocultar, mover, recargar la
guía, cambiar de paso y **Salir**.

Da igual abrir antes el overlay o el juego. El overlay **solo se ve mientras el
juego es la ventana activa**: si tienes delante el escritorio u otro programa,
no aparece. Es lo normal.

### Qué ves

De arriba abajo:

1. **Zona actual** y su nivel.
2. **Paso** por el que vas (por ejemplo «Paso 2/3»).
3. **➤ Objetivo**: lo que escribiste para esa zona.
4. **Notas** del paso y de la zona, cada una con su etiqueta de color.
5. **Siguiente**: zona y objetivo del paso que viene.

Cuando algo no cuadra aparecen avisos al final:

![Avisos del overlay](docs/overlay_avisos.png)

- **Naranja, «Fuera de ruta»:** has entrado en una zona que no es la del paso
  actual ni la del siguiente. El overlay no cambia de paso por su cuenta. Si
  esa zona sale en otro paso de tu guía, te dice en cuál.
- **Rojo:** tu guía tiene un error de escritura. Indica el archivo, la línea y
  el motivo. Mientras lo arreglas, sigue usando la última versión que estaba bien.

### La ventana de nivel

Va pegada debajo de la ventana de pasos y no hay que configurar nada para que
funcione. Trae cargados los niveles recomendados y las zonas buenas de
experiencia de la guía de campaña de GuyThatDies, y los niveles a los que sale
cada arma.

![La ventana de nivel](docs/overlay_nivel.png)

De arriba abajo:

1. **El veredicto**, comparando tu nivel con la zona en la que estás:

   | Ves | Significa |
   | --- | --- |
   | **▼ UNDERLEVEL −2** (rojo) | Te faltan 2 niveles para el nivel con el que la guía entra en esta zona. Mata más antes de seguir. |
   | **● NORMAL** (verde) | Vas al ritmo de la guía. |
   | **▲ OVERLEVEL +2** (azul) | Llevas 2 niveles más de los que la guía tiene al salir de esta zona. Puedes saltarte monstruos. |

   Al lado, en pequeño: tu clase y nivel, el tramo de la guía (`guía 17→18` =
   entra con 17 y sale con 18) y el nivel de la zona. Si pone `mín` en lugar de
   `guía`, la guía no dice nada de esa zona y se usa el nivel mínimo con el que
   no pierdes experiencia.
2. **La barra de niveles.** Cada casilla es un nivel de personaje. El color dice
   cuánta experiencia recibirías con ese nivel en esta zona: verde, toda;
   amarillo, naranja y rojo, cada vez menos. La casilla con borde blanco eres
   tú y la marca dorada de debajo es el tramo de la guía.
3. **La experiencia que recibes ahora:** «Exp completa» o, si hay penalización,
   el porcentaje que te llega.
4. **★ Buena zona de exp** cuando estás en una de las zonas que la guía
   recomienda para subir de nivel (y **✖ Poca exp aquí** en las que recomienda
   pasar de largo).
5. **⚒ Nuevas armas en el vendor** cuando alcanzas el nivel de una base nueva de
   tu arma. El aviso se queda hasta que pasas por una ciudad y vuelves a salir.
   Debajo, cuál es la próxima arma y cuántos niveles faltan.
6. **El nivel con el que deberías acabar el acto.**

En las ciudades y en tu hideout no hay veredicto ni barra (no hay nada que
matar): solo tu nivel y los avisos de armas.

**Cómo sabe tu nivel.** El juego apunta cada subida de nivel en `Client.txt`
(«Nombre (Monk) is now level 16») y de ahí sale también tu clase, que decide de
qué arma se te avisa (Monk, bastón; Mercenary, ballesta; Ranger, arco...). Por eso:

- Un personaje nuevo se detecta solo al entrar en The Riverbank: nivel 1.
- Si abres el overlay con un personaje que ya tenías, busca en el registro su
  última subida de nivel.
- Se sigue **al último personaje que sube de nivel**. Si juegas en grupo, las
  subidas de tus compañeros también cuentan y el nivel puede bailar.
- Si alguna vez el nivel no es el tuyo, corrígelo con `Ctrl+Alt+↑` y
  `Ctrl+Alt+↓` (o desde el icono P2). Se arregla solo en tu siguiente subida.

**Cambiarla.** En `config.yaml`, sección `nivel`:

| Opción | Para qué sirve | Valores |
| --- | --- | --- |
| `mostrar` | Con `false`, la ventana de nivel no aparece. | `true` o `false` |
| `arma` | De qué arma se te avisa. | `auto` (según tu clase), un tipo (`bow`, `crossbow`, `quarterstaff`, `spear`, `dagger`, `talisman`, `two_hand_mace`...) o `ninguna` |
| `guia` | El archivo con los niveles y las armas. | Por defecto `guia_nivel.yaml` |

Los números están en `guia_nivel.yaml`, explicado dentro del propio archivo:
puedes cambiar el nivel recomendado de una zona, marcar otras zonas como buenas
o corregir el nivel de un arma. Se recarga solo al guardarlo y, si te equivocas
al escribir, la ventana te dice la línea.

### Cómo avanza

Cada vez que entras en una zona, el overlay hace **una** de estas cosas:

| Entras en… | El overlay… |
| --- | --- |
| la zona del paso actual (reentras, mueres, vuelves de la ciudad) | no cambia nada |
| la zona del paso siguiente | avanza un paso |
| una ciudad o tu hideout | no cambia nada y no avisa |
| cualquier otra zona | muestra «Fuera de ruta» y no cambia de paso |

Si alguna vez se queda en un paso que no toca, corrígelo con los atajos de paso
siguiente y paso anterior.

El paso por el que vas se guarda solo: al cerrar y volver a abrir, sigue donde estaba.

---

## 5. Atajos de teclado

Funcionan solo mientras el juego es la ventana activa.

| Atajo | Qué hace |
| --- | --- |
| `Ctrl+Alt+→` | Paso siguiente |
| `Ctrl+Alt+←` | Paso anterior |
| `Ctrl+Alt+H` | Mostrar u ocultar el overlay |
| `Ctrl+Alt+M` | Modo edición: mover la ventana con el ratón (púlsalo otra vez para terminar) |
| `Ctrl+Alt+L` | Recargar la guía |
| `Ctrl+Alt+Mayús+R` | Reiniciar la guía: vuelve al paso 1, **sin pedir confirmación** |
| `Ctrl+Alt+N` | Mostrar u ocultar solo la ventana de nivel |
| `Ctrl+Alt+↑` / `Ctrl+Alt+↓` | Corregir a mano el nivel del personaje (+1 / −1) |

Se cambian en la sección `hotkeys` de `config.yaml`. Por ejemplo, para pasar de
paso con F9 y quitar el atajo de recargar:

```yaml
hotkeys:
  paso_siguiente: "f9"
  recargar_ruta: ""
```

A tener en cuenta:

- Mientras juegas, esas combinaciones las recibe el overlay y **no el juego**.
  No pongas una tecla que uses para jugar o para escribir en el chat.
- En teclados españoles, `AltGr` cuenta como `Ctrl+Alt`. Evita atajos como
  `ctrl+alt+e` (es el símbolo €) o `ctrl+alt+2` (la @).
- Si otro programa ya usa una combinación, el overlay te avisa en amarillo de
  cuál no ha podido activar: cámbiala por otra.

---

## 6. Mover la ventana y cambiar su aspecto

**Mover:** pulsa `Ctrl+Alt+M`. La ventana muestra un borde azul discontinuo y
el texto «MODO EDICIÓN». Arrástrala con el ratón a donde quieras y vuelve a
pulsar `Ctrl+Alt+M`. La posición se guarda sola. La ventana de nivel no se
arrastra: va siempre pegada debajo de la de pasos y la sigue.

![Modo edición](docs/overlay_edicion.png)

**Aspecto:** en la sección `ventana` de `config.yaml`:

| Opción | Para qué sirve | Valores |
| --- | --- | --- |
| `ancho` | Ancho de la ventana. El alto se ajusta solo al texto. | Por defecto 460 |
| `tam_fuente` | Tamaño de la letra. | Por defecto 12 |
| `opacidad` | Transparencia de todo, texto incluido. | De 0.1 a 1 |
| `opacidad_fondo` | Transparencia del panel oscuro de detrás. | De 0 (sin fondo) a 1 (opaco) |
| `mostrar_id_zona` | Enseña también el nombre interno de la zona. Útil al escribir tu guía. | `true` o `false` |
| `solo_con_juego_activo` | Con `false`, el overlay se ve siempre, aunque el juego no esté delante. | `true` o `false` |

---

## 7. Crear tu propia guía

Tu guía es un archivo de texto con una **lista ordenada de pasos**. Cada paso dice:
«cuando esté en **esta zona**, enséñame **este objetivo**».

El overlay no sabe nada del juego. Solo sabe en qué zona acabas de entrar y qué
paso de tu lista toca. Todo lo demás lo decides tú.

### 7.1. Prepara el archivo

1. Haz una copia de `ruta_ejemplo.yaml` y llámala, por ejemplo, **`mi_ruta.yaml`**.
   El ejemplo solo enseña el formato; sus textos son de relleno.
2. En `config.yaml`, cambia la línea `ruta:` para que apunte a tu archivo:

   ```yaml
   ruta: mi_ruta.yaml
   ```

3. Cierra y vuelve a abrir el overlay.

A partir de aquí puedes tener `mi_ruta.yaml` abierto en el Bloc de notas
mientras juegas: **cada vez que guardas, el overlay lo recarga solo**.

### 7.2. Averigua cómo se llama cada zona

El nombre tiene que ser el que usa tu juego, letra por letra (las mayúsculas dan
igual). Tres formas de verlo:

- **En el propio overlay:** la primera línea es el nombre de la zona en la que
  estás. Con `mostrar_id_zona: true` verás además su nombre interno (id).
- **En la consola de `iniciar.bat`:** escribe una línea cada vez que cambias de zona:

  ```
  Zona: The Grelwood (id G1_4, nv 4) -> avanza, paso 4/40
  ```

- **De partidas anteriores** (solo versión con Python): abre una terminal en la
  carpeta del overlay y ejecuta esto para ver las últimas 40 zonas por las que pasaste:

  ```powershell
  .\.venv\Scripts\python.exe tools\zonas_del_log.py --ultimas 40
  ```

Cada zona tiene dos nombres y puedes usar el que prefieras:

| | Ejemplo | Cuándo conviene |
| --- | --- | --- |
| Nombre visible (`zona:`) | `"The Grelwood"` | Lo normal: es el que ves en pantalla. |
| Nombre interno (`id:`) | `G1_4` | Si cambias el idioma del juego (el nombre visible cambia, el id no), o si dos zonas distintas se llaman igual. |

### 7.3. Escribe los pasos

Así es un paso:

```yaml
  - zona: "Clearfell"
    objetivo: "Lo que quieres leer mientras estás en esta zona"
```

Y así una guía completa de tres pasos:

```yaml
nombre: "Mi guía de campaña"

pasos:
  - zona: "The Riverbank"
    objetivo: "Tu objetivo en la primera zona"

  - zona: "Clearfell"
    objetivo: "Tu objetivo en la segunda zona"
    notas:
      - boss: "El boss X da una support gem"

  - id: G1_4
    objetivo: "Este paso reconoce la zona por su id"
```

Qué significa cada cosa:

| Campo | Obligatorio | Qué es |
| --- | --- | --- |
| `nombre` | No | Nombre de tu guía. Solo sale en la consola. |
| `pasos` | Sí | La lista. Cada paso empieza con un guion `-`. |
| `zona` | Uno de los dos | Nombre visible de la zona del paso. |
| `id` | Uno de los dos | Nombre interno de la zona del paso. |
| `objetivo` | Sí | El texto principal que muestra el overlay en ese paso. |
| `notas` | No | Avisos extra para ese paso (ver 7.4). |

Puedes poner `zona` e `id` a la vez: entonces la zona se reconoce por el `id` y
`zona` es solo el nombre que se muestra.

**El orden lo es todo.** Escribe los pasos en el orden en que vas a pasar por
las zonas. El overlay solo mira dos pasos: el actual y el siguiente.

### 7.4. Añade notas

Una nota es un recordatorio con una etiqueta: `boss`, `recompensa`, `gema`,
`aviso`, `nivel` (el nivel recomendado, en púrpura) o la palabra que tú quieras.

```yaml
    notas:
      - boss: "El boss X da una support gem"
      - recompensa: "Habla con el NPC antes de irte"
      - "Una nota sin etiqueta"
```

Hay dos sitios donde ponerlas:

- **Dentro de un paso:** se ven mientras ese paso es el actual.
- **Ligadas a una zona**, al final del archivo: se ven siempre que estés en esa
  zona, vayas por el paso que vayas. Por ejemplo, un recordatorio para cada vez
  que pases por la ciudad:

  ```yaml
  notas_de_zona:
    - id: G1_town
      notas:
        - aviso: "Vende y revisa el equipo"
  ```

Para **ocultar todas las notas de una etiqueta** sin borrarlas, ponla a `false`
en `config.yaml`:

```yaml
etiquetas:
  boss: true
  gema: false
```

### 7.5. Las tres reglas de escritura

Casi todos los errores vienen de saltarse una de estas:

1. **Sangra con espacios, nunca con la tecla Tab.**
2. **Alinea los campos de un mismo paso.** `zona`, `objetivo` y `notas` empiezan
   en la misma columna, justo debajo de la primera letra tras el guion.
3. **Pon los textos entre comillas.** Es obligatorio si el texto lleva dos
   puntos seguidos de espacio (`Boss: mátalo`) o empieza por un símbolo; ponerlas
   siempre evita pensarlo.

Si te equivocas no pasa nada: el overlay muestra en rojo la línea y el motivo, y
sigue con la versión anterior hasta que lo arregles.

| Mensaje en rojo | Qué ha pasado | Arreglo |
| --- | --- | --- |
| `al paso 3 le falta «objetivo»` | Un paso sin objetivo. | Añade la línea `objetivo:`. |
| `clave desconocida «objetvo» … ¿Querías decir «objetivo»?` | Un nombre de campo mal escrito. | Corrígelo. |
| `hay un tabulador` | Usaste la tecla Tab. | Sustitúyelo por espacios. |
| `si el texto lleva ': ' ponlo entre comillas` | Un texto con dos puntos sin comillas. | Ponle comillas. |
| `sangría incorrecta` | Una línea empieza más a la izquierda o a la derecha de lo debido. | Alinéala con las de su paso. |
| `comillas sin cerrar` | Falta la comilla del final. | Añádela. |
| `el archivo no está en UTF-8` | Se guardó con otra codificación. | En el Bloc de notas: «Guardar como» → Codificación: UTF-8. |

### 7.6. Casos que conviene conocer

- **Volver a una zona.** Si pasas dos veces por la misma zona, ponla dos veces,
  cada una en su sitio de la lista y con su objetivo:

  ```yaml
    - zona: "The Grelwood"
      objetivo: "Primera visita"
    - zona: "The Red Vale"
      objetivo: "Zona intermedia"
    - zona: "The Grelwood"
      objetivo: "Segunda visita"
  ```

- **La ciudad no necesita paso.** Ir a la ciudad y volver no cambia nada, así
  que no hace falta ponerla. Si pones un paso con la ciudad (para acordarte de
  entregar algo), ten en cuenta que **cualquier** viaje a esa ciudad lo hará
  avanzar cuando sea el paso siguiente.
- **Zonas de paso.** Si atraviesas una zona que no está en tu guía, saldrá el
  aviso naranja mientras estés en ella, y nada más. Para que no salga, pon un
  paso por cada zona que pises.
- **Dos pasos seguidos en la misma zona.** El overlay avanza al cambiar de zona,
  así que no puede distinguirlos: pasa del primero al segundo con `Ctrl+Alt+→`.
  Suele ser más cómodo un solo paso con todo en el objetivo o en las notas.
- **Zonas con el mismo nombre.** Algunas zonas distintas comparten nombre
  visible. Si te pasa, usa `id:` en esos pasos.
- **Empezar a media campaña.** El overlay empieza en el paso 1. Avanza con
  `Ctrl+Alt+→` hasta tu paso; el aviso naranja te dice qué número de paso
  corresponde a la zona en la que estás.

### 7.7. Pruébala

1. Guarda el archivo y mira el overlay: si no hay mensaje rojo, está bien escrita.
2. Juega. Cuando el overlay no haga lo que esperabas, corrige el archivo sobre
   la marcha y guarda: se recarga al momento y conserva el paso por el que vas.

Si quieres probarla sin jugar, la versión con Python trae un simulador que
imita los cambios de zona del juego; está explicado en `README.md`, apartado
«Probar sin abrir el juego». Al terminar la prueba, reinicia la guía con
`Ctrl+Alt+Mayús+R`, porque el simulador mueve el paso guardado.

---

## 8. Problemas frecuentes

**El overlay no aparece.**
Solo se ve con el juego como ventana activa. Si aun así no sale:

- Comprueba que no lo has ocultado: `Ctrl+Alt+H`, o icono P2 → «Mostrar / ocultar».
- Comprueba que el juego está en ventana sin bordes o en ventana, no en pantalla
  completa exclusiva.
- Pon `solo_con_juego_activo: false` en `config.yaml` y reinicia el overlay. Si
  ahora se ve, el problema es el título de la ventana del juego: en la versión
  con Python, abre una terminal en la carpeta, ejecuta
  `.\iniciar.bat --ver-ventanas`, entra en el juego y copia el título que
  aparezca en la consola a `titulo_ventana_juego`.

**Se ve, pero no cambia al entrar en otra zona.**
Casi siempre es la ruta de `client_txt`. Si está mal, el overlay lo dice en
amarillo: «No encuentro Client.txt en…». Repasa el apartado 3.

**Al abrirlo sale una ventana de error sobre `config.yaml`.**
Hay un error de escritura en la configuración; el mensaje dice la línea. El más
habitual es haber puesto la ruta de `client_txt` entre comillas dobles: usa
comillas simples.

**Un atajo no hace nada.**
Los atajos solo funcionan con el juego delante. Si el overlay muestra un aviso
amarillo de «Hotkeys no disponibles», otro programa usa esa combinación:
cámbiala en `config.yaml`.

**Va por un paso que no toca.**
Muévelo con `Ctrl+Alt+→` y `Ctrl+Alt+←`. Si pasa siempre en el mismo sitio,
revisa el orden de los pasos en esa parte de tu guía y los casos del apartado 7.6.

**Siempre dice «Fuera de ruta».**
El nombre de la zona en tu guía no coincide con el del juego (una letra, un
artículo, el idioma). Compáralo con la primera línea del overlay, o usa `id:`.

**La ventana de nivel pone «Nivel ?» o un nivel que no es el mío.**
El nivel solo se sabe cuando el juego lo apunta: al subir de nivel o al crear
un personaje. Sube un nivel o ajústalo con `Ctrl+Alt+↑` y `Ctrl+Alt+↓`. Si
juegas en grupo, cuentan también las subidas de tus compañeros.

**No me avisa de armas, o me avisa de un arma que no uso.**
El arma se deduce de tu clase. Para fijarla, pon por ejemplo `arma: crossbow`
en la sección `nivel` de `config.yaml`. Las clases de hechizos (Witch,
Sorceress) no tienen avisos de armas.

**La ventana de nivel me estorba.**
`Ctrl+Alt+N` la oculta; para quitarla del todo, `mostrar: false` en la sección
`nivel` de `config.yaml`.

**La letra es muy pequeña o la ventana tapa algo.**
Cambia `tam_fuente` y `ancho`, y muévela con `Ctrl+Alt+M` (apartado 6).

**Dice que el overlay ya está en marcha.**
Ya hay uno abierto: búscalo en el icono P2 junto al reloj.

**Quiero empezar la guía de cero.**
`Ctrl+Alt+Mayús+R`, o icono P2 → «Reiniciar ruta».

---

## 9. Compartir el overlay o tu guía

**Tu guía** es solo el archivo `mi_ruta.yaml` (y `guia_nivel.yaml` si has
cambiado los niveles). Quien la reciba la copia en su
carpeta del overlay y pone su nombre en la línea `ruta:` de `config.yaml`. Si
esa persona juega en otro idioma, los pasos escritos con `zona:` no le
coincidirán: para guías que vayas a compartir, usa `id:`.

**El overlay** se comparte copiando la carpeta entera, **sin** la carpeta
`.venv` ni el archivo `progreso.json` (son de tu equipo y de tu partida). Quien
la reciba sigue esta guía desde el apartado 1: instalar, y poner su propia ruta
de `client_txt`.
