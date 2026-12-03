# Guía de instalación de hipercampo

🌍 **English: [INSTALL.md](INSTALL.md)** · Estás leyendo la versión en español.

De cero a "tu agente tiene memoria local duradera" en unos minutos. Elige **una** de las dos vías
(A: Python local — la más simple para empezar; B: Docker — más portable).

Requisitos: **Python 3.11+** (vía A) o **Docker** (vía B). Windows, macOS o Linux.

---

## El mapa: cómo se organiza la memoria

Antes de configurar nada, el modelo mental. Toda la memoria es **un solo fichero
SQLite**. Dentro, los *namespaces* son cajones separados. Un ejemplo con dos
proyectos imaginarios, `webshop` y `blog`:

```
                UN SOLO FICHERO:  ~/.hipercampo/hipercampo.db
                ─────────────────────────────────────────────
                  (los namespaces son cajones dentro de él)

   ┌─ __self__ ─────────────┐        ┌─ personal ─────────────┐
   │ identidad de trabajo   │        │ quién eres tú:         │
   │ del agente: reglas,    │        │ rol, preferencias,     │
   │ decisiones, lecciones  │        │ cómo te gusta trabajar │
   └────────────────────────┘        └────────────────────────┘
     se lee en cada sesión             servidor "memoria", global

   ┌─ proj-webshop ─────────┐        ┌─ proj-blog ────────────┐
   │ lo técnico de la       │        │ lo técnico del         │
   │ tienda: stack, deploy, │        │ blog: stack, deploy,   │
   │ gotchas, decisiones    │        │ gotchas, decisiones    │
   └────────────────────────┘        └────────────────────────┘
        ▲                                 ▲
        │ servidor "proyecto"             │ servidor "proyecto"
        │ (.mcp.json de la tienda)        │ (.mcp.json del blog)
     ~/code/webshop                    ~/code/blog


   QUIÉN VE A QUIÉN   (con HIPERCAMPO_LINKED="*")
   ─────────────────────────────────────────────
    trabajando en webshop:   ══> ESCRIBE en  proj-webshop  ← y solo ahí
                             ──> lee de      personal, __self__, proj-blog

    trabajando en blog:      ══> ESCRIBE en  proj-blog
                             ──> lee de      personal, __self__, proj-webshop

   ══> flecha de ESCRITURA: una sola, hacia tu propio cajón
   ──> flecha de LECTURA: hacia los enlazados, y nunca vuelve
```

**La asimetría es la garantía**: lo enlazado **se lee, nunca se toca**. Guardar,
reforzar, actualizar, consolidar y olvidar operan solo sobre el proyecto propio.
Un proyecto no enlazado es directamente invisible.

> ⚠️ **El cajón `default`.** Si guardas recuerdos antes de definir
> `HIPERCAMPO_NAMESPACE`, van a un cajón llamado `default`. No es un error —
> funciona— pero es un cajón sin dueño: cualquier proyecto lo lee y nadie lo
> siente suyo. Si te ha pasado, reparte su contenido a los cajones que le
> corresponden (ver *Mover recuerdos de un cajón a otro*, más abajo).

---

## Paso 0 · Conseguir el código

```bash
git clone https://github.com/armandojaleo/hipercampo.git
cd hipercampo
```

---

## Vía A · Instalar desde PyPI (recomendada)

```bash
pip install hipercampo                 # o: pip install "hipercampo[semantic]"
```

### Desde el código fuente (colaboradores)

```bash
git clone https://github.com/armandojaleo/hipercampo.git
cd hipercampo && pip install -e .
```

### A.2 Comprobar que funciona (sin Claude todavía)

```bash
python scripts/demo.py        # ves el ciclo completo: sorpresa, recuerdo, sueño, olvido
python -m pytest -q           # o: python tests/cycle/test_memory.py
```

### A.3 Arrancar el servidor MCP a mano (opcional, para verlo vivo)

```bash
python -m hipercampo.server
```

Se queda esperando por stdio (es lo normal en MCP). Córtalo con Ctrl+C. No hace
falta lanzarlo tú: lo lanzará Claude automáticamente al conectarlo (paso siguiente).

---

## Vía B · Docker

```bash
docker compose build
```

La memoria se guarda en el volumen `hipercampo_data`. Para una prueba manual:

```bash
docker compose run --rm hipercampo   # arranca el server (stdio); Ctrl+C para salir
```

---

## Paso final · Conectar tu agente

### El camino rápido (Claude Code)

```bash
cd mi-proyecto
hipercampo install --isolated    # namespace propio de este proyecto, nadie más lo lee
# o:
hipercampo install --shared      # se une a la memoria que ya usan tus proyectos --shared
```

Un solo comando en vez de tres manuales: registra el servidor MCP (`.mcp.json` del
proyecto para `--isolated`, o una entrada a nivel de usuario para `--shared` — uniéndose
a una ya existente si ya registraste hipercampo así en otro sitio), ejecuta `hipercampo
enable` por ti, e instala el hook SINÁPTICO a nivel global si todavía no está (ver más
abajo). Sin flag, pregunta. Reinicia Claude Code (o abre `/mcp` y `/hooks` una vez)
después para que lo recoja.

**Por qué importa aislado vs. compartido**: registrar el servidor sin elegir es como un
proyecto acaba donde apuntara el último `claude mcp add` — normalmente el registro
"personal" global que ya tenías, compartiendo memoria con todos los demás proyectos sin
querer. `install` hace esa elección explícita en vez de accidental.

El resto de esta sección es lo que `install` hace por ti, explicado paso a paso — útil
si quieres más control, otro cliente, o entender qué ha cambiado.

### Codex (CLI / extensión IDE / aplicación de escritorio)

Codex admite servidores MCP locales por STDIO y sus clientes locales comparten la
configuración MCP:

```bash
codex mcp add hipercampo --env HIPERCAMPO_NAMESPACE=proj-NOMBRE -- python -m hipercampo.server
codex mcp list
```

Este repositorio incluye además `.codex/config.toml`, limitado al proyecto y con el
namespace `proj-hipercampo`. Reinicia Codex después de añadir o cambiar un servidor.
Consulta la [documentación oficial de MCP en Codex](https://learn.chatgpt.com/docs/extend/mcp).

### Claude Code (CLI / extensión de VSCode)

**Opción 1 — con el comando** (desde la carpeta del proyecto):

```bash
# Vía A (Python):
claude mcp add hipercampo -- python -m hipercampo.server

# Vía B (Docker):
claude mcp add hipercampo -- docker run --rm -i -v hipercampo_data:/data hipercampo:latest
```

**Opción 2 — a mano**: crea un archivo `.mcp.json` en la raíz del proyecto:

```json
{
  "mcpServers": {
    "hipercampo": {
      "command": "python",
      "args": ["-m", "hipercampo.server"],
      "env": { "HIPERCAMPO_DB": "./data/hipercampo.db" }
    }
  }
}
```

Reinicia Claude Code. Deberías ver 7 herramientas anunciadas: `hc_remember`, `hc_recall`, `hc_update`,
`hc_learn`, `hc_assist`, `hc_stats` y `hc_tools`, que carga las otras 15 cuando
hacen falta (`hc_muse`, `hc_dream`, `hc_remember_fact`, `hc_forget`, `hc_predict`,
`hc_reflex`…). Con `HIPERCAMPO_TOOLS=all`, las 22 desde el principio.

### Memoria compartida entre TODOS los proyectos (global)

El `.mcp.json` del paso anterior activa hipercampo **solo en ese proyecto**. Como la
base de datos ya vive en una ruta global (`~/.hipercampo/hipercampo.db`), los datos
se comparten igual; lo único "por proyecto" es el registro del servidor.

Para que Claude tenga las herramientas en **cualquier** proyecto, registra el
servidor a nivel **usuario**:

```bash
claude mcp add --scope user hipercampo -- python -m hipercampo.server
```

O a mano, añade un bloque `mcpServers` de nivel raíz en `~/.claude.json` (Claude
Code) — misma forma que el `.mcp.json`, pero en el archivo global del usuario. Usa
rutas absolutas del ejecutable de Python y de `HIPERCAMPO_DB`. Reinicia Claude Code.

> Puedes tener ambos (global + `.mcp.json` del repo): si apuntan a la misma BD y
> comando, es inofensivo. El `.mcp.json` del repo es útil para quien clone el proyecto.

### Aislar contextos: namespaces (recomendado) o ficheros distintos

Dos formas de que lo de un proyecto no se mezcle con otro (local-first, ambas válidas):

**Opción A — namespaces (una sola BD).** Añade `HIPERCAMPO_NAMESPACE` al `env` de
cada servidor. Cada recuerdo lleva su contexto y **nada cruza** (lecturas, escrituras
por id y enlaces, todo acotado):

```json
"env": {
  "HIPERCAMPO_DB": "C:/Users/tu/.hipercampo/hipercampo.db",
  "HIPERCAMPO_NAMESPACE": "proj-webshop"
}
```

**Opción B — ficheros distintos.** Un `HIPERCAMPO_DB` por proyecto (abajo). Es
aislamiento **local entre contextos**, no una frontera de seguridad multiusuario
(ver [SECURITY.md](../SECURITY.md)).

### Híbrida: memoria personal + memoria por proyecto

Dos servidores con **BD distinta** (o mismo fichero y distinto namespace), para que
lo técnico de un proyecto no se mezcle con otro pero Claude te siga conociendo:

**1) Personal (global, `~/.claude.json`)** — un servidor `memoria` con su propia BD:

```json
"mcpServers": {
  "memoria": {
    "command": "C:/Python313/python.exe",
    "args": ["-m", "hipercampo.server"],
    "env": { "HIPERCAMPO_DB": "C:/Users/tu/.hipercampo/personal.db" }
  }
}
```

**2) Por proyecto (`.mcp.json` en la raíz de cada proyecto)** — un servidor
`proyecto` con una BD propia por proyecto:

```json
{
  "mcpServers": {
    "proyecto": {
      "command": "C:/Python313/python.exe",
      "args": ["-m", "hipercampo.server"],
      "env": { "HIPERCAMPO_DB": "C:/Users/tu/.hipercampo/proj-NOMBRE.db" }
    }
  }
}
```

Cambia `proj-NOMBRE.db` por proyecto (`proj-webshop.db`, `proj-blog.db`...). Claude
verá dos juegos de herramientas (`memoria` y `proyecto`) y elegirá dónde guardar
cada cosa. Para copiar tu memoria actual a la personal: `python -m hipercampo.backup
C:/Users/tu/.hipercampo/personal.db` (con `HIPERCAMPO_DB` apuntando a la vieja).

### Claude Desktop

Edita el archivo de configuración:

- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "hipercampo": {
      "command": "docker",
      "args": ["run", "--rm", "-i",
               "-v", "hipercampo_data:/data",
               "hipercampo:latest"]
    }
  }
}
```

(O con Python: `"command": "python"`, `"args": ["-m", "hipercampo.server"]`, y
`"env": {"HIPERCAMPO_DB": "C:/ruta/a/hipercampo.db"}`.)

Reinicia Claude Desktop.

---

## Comprobar que Claude ya tiene memoria

En una conversación con Claude, pídele:

> «Guarda en tu memoria que prefiero respuestas directas» → usará `hc_remember`.
> Más tarde: «¿qué recuerdas sobre cómo prefiero que me hables?» → usará `hc_recall`.

También puedes verificar el servidor sin Claude, con un handshake MCP crudo.

macOS/Linux (bash):

```bash
printf '%s\n' \
'{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"t","version":"0"}}}' \
'{"jsonrpc":"2.0","method":"notifications/initialized"}' \
'{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | python -m hipercampo.server
```

Windows (PowerShell) — canalizar las mismas líneas directamente añade un BOM
UTF-8 que rompe el primer mensaje, así que usa un pequeño script en su lugar:

```powershell
@'
import json, subprocess, sys
p = subprocess.Popen([sys.executable, "-m", "hipercampo.server"], stdin=subprocess.PIPE,
                      stdout=subprocess.PIPE, text=True, bufsize=1, encoding="utf-8")
for msg in [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
]:
    p.stdin.write(json.dumps(msg) + "\n")
    p.stdin.flush()
for _ in range(2):
    print(p.stdout.readline().strip())
p.terminate()
'@ | Set-Content -Encoding utf8 handshake_check.py
python handshake_check.py
```

En ambos casos debe listar las 7 herramientas `hc_*` anunciadas (22 con `HIPERCAMPO_TOOLS=all`).

---

## Modo SINÁPTICO (que la memoria dispare sola en cada turno)

Por defecto, la memoria es *pull*: Claude decide cuándo llamarla. Con un **hook** de
Claude Code puede dispararse **en cada mensaje tuyo**, como una sinapsis.

hipercampo decide solo qué toca (`hipercampo assist`): recordar si preguntas,
inspirar si estás atascado, sugerir guardar/actualizar si afirmas algo nuevo, o
**callarse** si no hay nada relevante. Nunca escribe una memoria por su cuenta.

Lo único que guarda sin que se lo pidas es un **marcapáginas**: en `PreCompact` y
`SessionEnd` lee el registro de la sesión y apunta dónde lo dejaste (el título de la
sesión, lo que se pidió, los ficheros cambiados, los commits y lo último que se dijo).
El siguiente `SessionStart` en ese proyecto lo inyecta (≤250 tokens,
`HIPERCAMPO_CHECKPOINT_BUDGET`). Así cerrar una sesión larga y cara y abrir una nueva
no pierde nada. Hay uno por proyecto, se sobrescribe cada vez y vive en
`hipercampo.checkpoints.json` junto a la base de datos, nunca en la memoria. Es
extractivo (sin LLM): fiable en los hechos, más flojo en la intención. Solo funciona
en Claude Code, porque los demás clientes no tienen esos hooks.

**Reflejos.** Una lección también puede avisar *antes* de la acción que la enseñó.
Cuando una acción causó la lección, `hc_reflex(lesson_id, trigger, example)` le
añade una expresión regular sobre el comando (o sobre el texto que escribe un
Write/Edit), y un hook `PreToolUse` le recuerda la lección a Claude antes de una
acción que case. Avisa; nunca permite ni deniega nada. Un disparador solo se acepta
si casa con la acción que falló y calla con tu trabajo normal reciente (como mucho
un 3% de las últimas sesiones guardadas), porque los escritos a la ligera se
midieron como ruido. Habla una vez por sesión y reflejo, y `hipercampo reflexes`
enseña cuántas veces lo hizo. El hook es Python aislado que no carga el motor:
~90 ms por comando (medido en Windows; ~110 ms cuando avisa).

```bash
hipercampo hook-install --global      # para todos los proyectos a partir de ahora
hipercampo hook-install               # solo este (./.claude/settings.json)
```

Se puede ejecutar más de una vez sin riesgo: solo añade el hook si no está ya, y
deja intactos cualquier otro hook o ajuste. Sin esto, estar en la lista de opt-in
(arriba) no basta — nada llama nunca a `hipercampo hook`, así que una sesión en un
proyecto habilitado puede seguir sin saber que hipercampo existe.

O a mano, en `~/.claude/settings.json` (global) o `.claude/settings.json` (del
proyecto):

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "hipercampo hook",
            "timeout": 15,
            "statusMessage": "consultando la memoria..."
          }
        ]
      }
    ]
  }
}
```

`hipercampo hook` lee el JSON del hook por **stdin**, decide qué toca y devuelve el
contexto a inyectar (`hookSpecificOutput.additionalContext`). Si no hay nada
relevante devuelve `{}`: **no molesta**. Pruébalo a mano antes:

```bash
echo '{"prompt":"¿dónde está alojado el servidor?"}' | hipercampo hook
echo '{"prompt":"mañana compraré pan"}' | hipercampo hook     # -> {} : se calla
```

Tras editarlo, abre `/hooks` una vez (recarga la configuración) o reinicia Claude
Code. Si prefieres no usar hooks, la herramienta **`hc_assist`** hace lo mismo
cuando Claude la llama al principio del turno.

### Ver qué está haciendo (transparencia)

Cada decisión se registra —a stderr (visible en los logs del servidor MCP) y a un
fichero junto a la base de datos:

```bash
hipercampo log -n 20     # qué ha decidido últimamente y por qué
hipercampo doctor        # ruta de la BD, permisos, versión, dependencias
```

```
20:47:05 remember  guardado id=1 · novedad=1.0 · sorpresa=1.0
20:47:06 remember  saltado: redundante · novedad=0.0 · sorpresa=0.57
20:47:07 recall    abstención: nada destaca del ruido · n=14
20:47:07 assist    nothing: nada relevante que aportar en este turno
```

Se desactiva con `HIPERCAMPO_LOG=0`.

### Lo que cuesta en tokens (y cómo bajarlo)

Una memoria que se come la ventana de contexto no ayuda: estorba. hipercampo
gasta por dos sitios muy distintos, y conviene saber cuál es cuál:

```bash
python scripts/tokens.py       # la factura, medida en tu propia máquina
```

| Fuente | Coste | Cuándo se paga |
|---|---:|---|
| Herramientas anunciadas (7, por defecto) | ~1.080 tok | en **cada** petición |
| …con `HIPERCAMPO_TOOLS=all` (las 22) | ~2.810 tok | en cada petición |
| Identidad de trabajo (al arrancar) | ≤500 tok | 1 vez por sesión |
| Inyección del hook | ≤350 tok | solo en los turnos que disparan |

Lo caro **no** es la memoria: son las descripciones de las herramientas, que
viajan en cada petición aunque nunca la uses. Por eso, de entrada solo se anuncian
las seis de uso diario (`hc_remember`, `hc_recall`, `hc_update`, `hc_learn`,
`hc_assist`, `hc_stats`) más `hc_tools`.

**No se pierde nada.** Las otras 15 están a una llamada:

```
hc_tools()                                     -> lista lo que hay, una línea cada una
hc_tools(name="hc_dream", args={"max_bridges": 3})   -> la activa Y la ejecuta
```

Al activarse quedan registradas y el servidor avisa al cliente
(`tools/list_changed`), así que a partir de ahí se llaman como cualquier otra. Se
ejecutan además en la misma llamada a propósito: si un cliente ignora el aviso, la
capacidad tiene que seguir estando disponible igual.

¿Prefieres las 22 anunciadas desde el principio? `"HIPERCAMPO_TOOLS": "all"`.

Los presupuestos de inyección se ajustan con `HIPERCAMPO_HOOK_BUDGET` (350 por
defecto, `0` lo desactiva) y `HIPERCAMPO_IDENTITY_BUDGET` (500). Los recuerdos
entran **enteros o no entran**: uno cortado por la mitad parece información y no lo
es, así que el que no cabe se omite y **se dice cuántos faltan** y cómo pedirlos.

Para ver la factura acumulada: `hipercampo log --accion tokens`, o el campo
`tokens` de `hc_stats`. Aviso honesto: la cuenta es una **estimación** por
caracteres (~3,7 por token); instala `tiktoken` si quieres exactitud.

### ¿Está sana la memoria?

```bash
hipercampo doctor          # entorno: ruta, permisos, dependencias, estado
```

o la herramienta **`hc_health`** desde el chat: comprueba integridad del fichero,
esquema, lectura y permiso de escritura. Si la base de datos falla en medio de una
operación, hipercampo **avisa en el registro, reconecta y reintenta una vez**; si aun
así no puede, devuelve un error legible en vez de tirar el servidor MCP.

### ¿Son reales sus asociaciones? (`relink`, una vez al actualizar a 0.1.0b18)

Los recuerdos anteriores a 0.1.0b18 se enlazaban con un umbral fijo de similitud
(0.58) que, medido en una memoria real de 1404 recuerdos, queda **por debajo del
suelo de ruido** de las notas de una persona: dos recuerdos al azar llegan a
0.62–0.66. La mayoría de esos enlaces no significaban nada, y `muse` y `dream` los
recorrían. `relink` mide el suelo de ruido de cada contexto y rehace el grafo por
encima:

```bash
hipercampo relink --all-namespaces            # solo informa: qué cambiaría
hipercampo relink --all-namespaces --apply    # primero hace copia, luego escribe
```

Quita los enlaces léxicos y de consolidación bajo el suelo medido, añade los enlaces
entre recuerdos que comparten un nombre raro (un hash de commit, un producto, una
persona) y guarda el umbral para que los recuerdos nuevos también enlacen por
encima. Nunca toca los recuerdos, el mapa de navegación ni las propuestas de dream,
y es idempotente: una segunda pasada no cambia nada. El recuerdo normal no recorre
el grafo, así que no le afecta; a `muse`, `dream` y la consolidación sí. En esa
memoria real quitó ~9.3k de ~12k enlaces y añadió ~400. Los contextos con menos de
30 recuerdos se dejan como están (demasiado pocos para medir el ruido).

### Memoria entre proyectos (contextos enlazados)

Cada proyecto sigue teniendo su memoria aislada, pero puedes **enlazar** otros en
solo lectura para que te den ideas:

```jsonc
// .mcp.json del proyecto
"env": { "HIPERCAMPO_NAMESPACE": "mi-proyecto",
         "HIPERCAMPO_LINKED": "otro-proyecto,tercero" }   // o "*" = todos
```

Las respuestas de `hc_recall`/`hc_muse` marcan lo ajeno con `"project": "..."`.
La asimetría es la garantía: lo enlazado **se lee, nunca se toca** — escribir,
reforzar, actualizar, consolidar y olvidar operan solo sobre el proyecto propio,
y un proyecto no enlazado sigue siendo invisible.

### Sueño autónomo

Cada **50 escrituras** (variable `HIPERCAMPO_AUTOSLEEP_EVERY`, `0` lo desactiva)
hipercampo **se mantiene sola**: consolida, adormece lo que ya no vale y propone
puentes. Como un cerebro que duerme sin que se lo manden. También puedes pedírselo:
`hipercampo sleep` o la herramienta `hc_sleep`.

## Controlar y respaldar la memoria

Toda la memoria de hipercampo es **un único fichero SQLite**. Fácil de ver, mover,
copiar o borrar.

### ¿Dónde está?

Por defecto:

- **Local (Windows)**: `C:\Users\<tú>\.hipercampo\hipercampo.db`
- **Local (macOS/Linux)**: `~/.hipercampo/hipercampo.db`
- **Docker**: dentro del volumen `hipercampo_data` (`/data/hipercampo.db`)

Puedes cambiarla con la variable **`HIPERCAMPO_DB`** (en el `env` de la config MCP,
o al lanzar el server). Y puedes preguntárselo a Claude: la herramienta `hc_stats`
devuelve el campo `db` con la ruta absoluta.

### Controlar su uso desde Claude

Las 22 herramientas te dan control total, sin tocar código:

| Quieres… | Pídele a Claude (usa la tool) |
|----------|-------------------------------|
| Ver cuánto recuerda y dónde | `hc_stats` |
| Que guarde algo concreto | `hc_remember` (con `importance` alta para que no se olvide) |
| Que recuerde algo | `hc_recall` |
| Actualizar un hecho que cambió | `hc_update` |
| Condensar (fase de sueño) | `hc_consolidate` |
| Podar lo viejo/trivial | `hc_forget` (usa `dry_run=true` para ver antes qué se iría) |
| Empezar de cero | cierra el server y borra el fichero `.db` |

Los umbrales (cuándo algo es "novedoso", "predecible", cuándo se olvida) están al
inicio de [`hipercampo/cycle/memory.py`](../hipercampo/cycle/memory.py) — comentados y ajustables.

### Mover recuerdos de un cajón a otro

Si empezaste sin namespaces y todo cayó en `default`, o quieres que lo técnico de
un proyecto viva en su propio cajón, se reparte con SQL. **Haz copia primero** —
esto toca la memoria viva:

```bash
python -m hipercampo.backup            # copia de seguridad, siempre lo primero
```

```sql
-- Ver qué hay y dónde:
SELECT namespace, count(*) FROM memories GROUP BY 1;
SELECT id, namespace, substr(text,1,80) FROM memories WHERE namespace='default';

-- Mover unos recuerdos concretos a su proyecto (ids 3, 13, 14 de ejemplo):
UPDATE memories SET namespace='proj-webshop' WHERE id IN (3,13,14);
UPDATE links    SET namespace='proj-webshop' WHERE src IN (3,13,14) AND dst IN (3,13,14);

-- Los enlaces que quedan cruzando entre cajones distintos son ruido: bórralos.
DELETE FROM links
 WHERE (src IN (3,13,14)) != (dst IN (3,13,14));
```

Dos avisos por experiencia propia: **mueve los enlaces con los recuerdos** (si no,
el grafo se queda cojo), y **antes de borrar un duplicado compara el texto entero**,
no solo el principio. Al terminar, comprueba que no quedan huérfanos:

```sql
SELECT src, dst FROM links
 WHERE src NOT IN (SELECT id FROM memories) OR dst NOT IN (SELECT id FROM memories);
```

### Backup y restauración

```bash
# Copia de seguridad (consistente, aunque el server esté activo):
python -m hipercampo.backup                       # -> <db>.YYYYMMDD-HHMMSS.bak
python -m hipercampo.backup C:\copias\hc.db        # -> a la ruta que elijas

# Restaurar desde una copia:
python -m hipercampo.backup --restore C:\copias\hc.db
```

O simplemente **copia el fichero `.db`** con el server parado; es igual de válido.
En Docker: `docker run --rm -v hipercampo_data:/data -v "%cd%":/backup alpine \
cp /data/hipercampo.db /backup/`.

### La misma memoria en varias máquinas tuyas

Copiar el `.db` sirve para **sembrar** una máquina nueva, no para mantener dos al
día. En cuanto las dos han recordado cosas distintas, `--restore` machaca un lado
entero, y una carpeta sincronizada (OneDrive, Dropbox, Drive) hace lo mismo pero
sin avisar: SQLite es un binario, así que ante una divergencia el cliente elige un
lado y **los recuerdos del otro desaparecen sin ningún error**.

Para eso están `export` e `import`. No mueven el fichero: mueven **lo que la base
de datos significa**, en un log de texto (JSON Lines) que se fusiona al llegar.

```bash
# En cada máquina, cuando quieras publicar lo tuyo:
hipercampo export                       # -> hipercampo-<nombre-máquina>.jsonl

# Y para traerte lo de la otra (en seco por defecto: no escribe nada):
hipercampo import hipercampo-portatil.jsonl
hipercampo import hipercampo-portatil.jsonl --apply     # ahora sí
hipercampo reindex                      # retejer el grafo de vecinos
```

El informe del ensayo en seco te dice qué entraría (`new`), qué se funde
(`merged`), qué ya estaba (`unchanged`) y, aparte, **`overwrites`**: los juicios
que tenías aquí y que la otra máquina pisa. Es el único punto de toda la fusión
donde algo que decidiste deja de ser verdad, así que se lista para leerlo, no
solo para contarlo.

**Por qué se puede fusionar y no solo elegir un lado.** Cada registro viaja
identificado por un *hash de su contenido*, nunca por su `id` local — los `id` son
`AUTOINCREMENT`, así que el mismo recuerdo tiene números distintos en cada máquina
y un formato que llevara ids recablearía el grafo hacia recuerdos equivocados, en
silencio. Y las reglas de fusión son monótonas (máximo en `strength`, `access_count`
y `last_access`; el nacimiento más antiguo en `created`; el más reciente manda en
`importance`, `confidence` y `dormant`), que es lo que hace que **importar dos
veces, o en cualquier orden, dé el mismo resultado**.

#### Guardarlo en un repo privado de GitHub

Buen transporte, con dos condiciones:

**No subas el `.db`.** Git tampoco sabe fusionar SQLite: te daría «binary files
differ», elegirías un lado y habrías vuelto al problema de arriba. Sube **un fichero
de export por máquina**. Cada una escribe solo el suyo, así que git nunca tiene un
conflicto y la fusión ocurre en el `import`.

**Privado no es secreto.** En un repo privado el texto plano lo tienen los
servidores de GitHub, cualquiera con acceso al repo y cualquier Action que corra
ahí; y un repo que se hace público por error es un clic. Cifra el export antes de
que salga del disco y GitHub solo custodia texto cifrado:

```bash
# Publicar (con age; sirve igual gpg, o git-crypt si lo quieres transparente)
hipercampo export -                    | age -r <tu-clave-pública> > memoria/sobremesa.age
git -C memoria commit -am "memoria sobremesa" && git -C memoria push

# Traerse lo de la otra máquina
git -C memoria pull
age -d -i ~/.age/clave.txt memoria/portatil.age | hipercampo import -            # míralo primero
age -d -i ~/.age/clave.txt memoria/portatil.age | hipercampo import - --apply
```

`export -` escribe a stdout e `import -` lee de stdin precisamente para que una
copia en claro de toda tu memoria no tenga que pasar nunca por el disco.

> ⚠️ **`purge` no se propaga.** El borrado físico no deja nada que exportar, así
> que un recuerdo purgado en un PC **vuelve** desde el otro en el siguiente
> `import`. Olvidar sí viaja (es el flag `dormant`, un campo normal). Si purgas un
> secreto, púrgalo en **todas** las máquinas y vuelve a exportar en todas antes de
> importar nada.

---

## Semántica opcional (para sinónimos)

Por defecto hipercampo es léxico (CPU, sin GPU). Si quieres que capte sinónimos:

```bash
pip install -e ".[semantic]"     # trae sentence-transformers (Apache-2.0)
```

Y actívala en el servidor con una variable de entorno (en el `env` de tu config MCP):

```json
"env": {
  "HIPERCAMPO_DB": "C:/Users/tu/.hipercampo/hipercampo.db",
  "HIPERCAMPO_SEMANTIC": "1"
}
```

(O en código: `from hipercampo import encoder; encoder.enable_semantic()`.)

Sube el MRR global de recuperación de **0.77 a 0.95** en el banco de estrés
(`python scripts/stress.py --semantic`). La 1ª vez descarga el modelo. Ver
[ATTRIBUTION.md](ATTRIBUTION.md) para licencias del modelo.

---

## Problemas frecuentes

| Síntoma | Causa / solución |
|---|---|
| `No module named hipercampo` | No hiciste `pip install -e .` en la carpeta del proyecto, o la moviste después: la instalación editable guarda la ruta absoluta, así que repítela desde la nueva ubicación (o usa `pip install .`, que copia el código y no depende de dónde esté el repo). |
| Claude no ve las herramientas | Reinicia el cliente tras editar la config; revisa que la ruta/comando sea correcta. |
| El comando `hipercampo` no existe | Usa `python -m hipercampo.server` (el script de consola puede no estar en el PATH). |
| Docker: "cannot access stdin" | Falta `-i` en `docker run` (MCP habla por stdin). |
| La memoria "se pierde" | En Docker, comprueba que montas el volumen `-v hipercampo_data:/data`. |
