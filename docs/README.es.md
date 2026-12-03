# 🧠 hipercampo

[![CI](https://github.com/armandojaleo/hipercampo/actions/workflows/ci.yml/badge.svg)](https://github.com/armandojaleo/hipercampo/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/hipercampo)](https://pypi.org/project/hipercampo/)
[![Descargas](https://static.pepy.tech/badge/hipercampo)](https://pepy.tech/project/hipercampo)

🌍 **English: [README.md](../README.md)** · Estás leyendo la versión en español.

**Una memoria viva para agentes de IA — Claude, Codex y los que vengan — basada en hipervectores, no en embeddings.**

La mayoría de las memorias para LLMs son lo mismo: trocear texto, convertirlo en
vectores densos y buscar los más parecidos (ANN / top-k). Eso mide *parecido*,
pero no *relevancia*, no *importancia*, y nunca *olvida*. Es un vertedero con buscador.

`hipercampo` prueba otra cosa. Es un servidor **MCP** que da a los agentes de IA una memoria
que imita al hipocampo, con cuatro ideas integradas en un ciclo:

| Idea | Qué hace | Inspiración |
|------|----------|-------------|
| **VSA / hipervectores** | Recuerdos como vectores binarios de 10.000 bits con álgebra real (`bind`/`bundle`). Distingue *"el perro muerde al hombre"* de su inverso — cosa que un embedding denso difumina. Corre en CPU con popcount, sin GPU. | Kanerva (SDM), Plate (HRR) |
| **Escritura por sorpresa** | Doble veto: no guarda lo **redundante** (ya hay algo parecido) ni lo **predecible** (un modelo de lenguaje incremental interno ya lo predecía, medido en *bits* — compresión/MDL). Ahí *apunta* el ahorro de tokens (aún no medido de extremo a extremo). | Error de predicción hipocampal; compresión-como-inteligencia (Hutter) |
| **Consolidación ("sueño")** | Un proceso offline **agrupa** episodios parecidos en un recuerdo semántico (agrupación estructural: reduce nodos, el texto se une; con un `summarizer` opcional se resume de verdad) y archiva los originales. | Replay hipocampo→córtex |
| **Olvido activo** | La fuerza decae con el desuso; lo débil queda **latente** (no borrado, como la mente humana) y puede **resurgir** con `hc_muse`. La importancia alta protege. | Olvido adaptativo |

> **Honestidad de ingeniería.** La sorpresa combina dos señales: *novedad léxica*
> (`1 − máxima similitud con lo ya guardado`) y *error de predicción* real, estimado
> por un modelo de lenguaje incremental propio en bits/token (compresión/MDL, sin
> red neuronal ni GPU). El codificador base es **léxico**; para sinónimos hay un
> hook semántico opcional (más abajo). Todo es sustituible sin tocar el resto.

> **Novedades en 0.1.0b20** — una memoria que aprende de su propio historial:
> **reflejos** (una lección avisa antes de la acción que la enseñó), un **registro de
> hipótesis** (predecir, medir, llevar la cuenta y enterarse de cuándo una idea ya
> falló), un recall que marca la más antigua de dos respuestas a la misma pregunta,
> y una consolidación que solo junta lo que se dijo dos veces. **Visor v0.9.26**: una
> pestaña de Predicciones. Tras actualizar, reinicia los servidores MCP (`hipercampo
> restart`) y ejecuta una vez `hipercampo hook-install --global` — detalles en el
> [CHANGELOG](CHANGELOG.md).

---

## Instalación (guía completa: [INSTALL.es.md](INSTALL.es.md))

**Vía rápida — desde PyPI:**

```bash
pip install hipercampo                # o: pip install "hipercampo[semantic]"

# Codex (CLI, extensión IDE y app comparten esta configuración MCP):
codex mcp add hipercampo --env HIPERCAMPO_NAMESPACE=proj-hipercampo -- python -m hipercampo.server

# Claude Code:
claude mcp add --scope user hipercampo -- python -m hipercampo.server
```

**Desde el código (colaboradores):**

```bash
git clone https://github.com/armandojaleo/hipercampo.git
cd hipercampo && pip install -e .
python scripts/demo.py                # ver el ciclo funcionando
```

Reinicia tu cliente MCP y tendrás 22 herramientas de memoria (`hc_remember`, `hc_recall`,
`hc_muse`, `hc_dream`, `hc_accept_bridge`, `hc_reject_bridge`, `hc_update`, `hc_remember_fact`, `hc_ask_role`,
`hc_assist`, `hc_sleep`, `hc_consolidate`, `hc_forget`, `hc_health`, `hc_stats`). Para Docker, Claude Desktop, `.mcp.json`,
verificación y problemas frecuentes → **[INSTALL.es.md](INSTALL.es.md)**.

---

## Prueba en 30 segundos (sin cliente de agente)

```bash
pip install numpy
python scripts/demo.py
```

Verás el álgebra distinguiendo el orden de las palabras y el ciclo completo
(sorpresa → recuerdo → sueño → olvido) funcionando.

**Casos de uso reales** en [`examples/`](../examples/): un asistente personal que
recuerda entre sesiones, una base de conocimiento con consultas por rol, y
brainstorming creativo donde los recuerdos olvidados resurgen.

**Ver la memoria** sin salir del editor: el visor de VS Code en [`editor/`](../editor/)
tiene cuatro pestañas — **lista** de tarjetas, el **mapa** asociativo (grafo
force-directed), una **línea de tiempo** con la curva de olvido y una dispersión de
**ejes** (importancia×fiabilidad) — con filtros por proyecto y búsqueda *muse* «eureka».
De solo lectura para consultar: llama al CLI, nunca toca la base de datos directamente.

---

## Batería de pruebas — que hace lo que dice

```bash
python -m pytest tests/                  # suite de regresión completa
python -m ruff check hipercampo/ tests/ scripts/ examples/
python -m mypy hipercampo/
python scripts/nav_real.py --check       # fidelidad navegable, latencia y RAM
python scripts/ablations.py --check      # aísla los cuatro mecanismos cognitivos
python scripts/context_efficiency.py --check  # calidad, tokens de contexto y latencia
```

La suite completa se ejecuta en CI sobre Windows, macOS y Ubuntu con Python 3.11–3.13.
Ejemplos de invariantes comprobadas: *un duplicado nunca crea un segundo recuerdo*, *una aguja se recupera
entre 25 distractores*, *el olvido nunca borra algo con importancia ≥ 0.8*, *un
contexto no ve ni puede modificar lo de otro*, *una transacción fallida no deja rastro*.
El medidor de eficiencia de contexto también acepta el JSON oficial de LongMemEval y
separa el recall de las sesiones-evidencia de la calidad de respuesta, para no confundir
la recuperación con el juicio de un LLM.

## Comparativa con baselines (Fase 2)

`python scripts/baselines.py [--semantic]` enfrenta hipercampo a los métodos
estándar sobre el mismo corpus (10 hechos + 10 distractores confusos). MRR por
categoría + tasa de **falsa recuperación** (consultas ajenas que devuelven algo):

| método | keyword | typo | synonym | global | falsaRec |
|--------|:---:|:---:|:---:|:---:|:---:|
| BM25 (léxico exacto) | 1.00 | 0.77 | 0.33 | 0.70 | 1.00 |
| embeddings + coseno | 0.95 | 0.88 | 0.77 | 0.87 | 0.20 |
| hipercampo (léxico) | 1.00 | 0.85 | 0.29 | 0.71 | **0.00** |
| **hipercampo + semántico** | 1.00 | 0.95 | **0.75** | **0.90** | **0.00** |

Lectura honesta:
- **En ranking (MRR), hipercampo+semántico gana** (0.90 vs 0.87 de embeddings): junta
  precisión léxica (keyword/typo) con alcance semántico (sinónimos). En léxico puro ya
  supera a BM25, sobre todo en **erratas** gracias a los trigramas de carácter.
- **En abstención ya no pierde**: tras calibrar el umbral (`ANSWER_MIN_SCORE`, ver
  abajo) rechaza las consultas ajenas mejor que embeddings en este corpus (falsaRec
  0.00 vs 0.20). El umbral estaba mal puesto, por debajo del ruido; medirlo lo arregló.
- **Honestidad sobre la escala**: 0.00 es a N=20. En el barrido a N=500
  (`scripts/calibrate.py`) la tasa se estabiliza en **0.17** (léxico) / **~0.10**
  (semántico) — sigue a la par de embeddings, pero no es cero. Corpus pequeño y
  sintético: una señal, no una prueba a escala. Ver [ROADMAP.md](ROADMAP.md).

## Entre sesiones, de punta a punta (medido)

`python scripts/remembers.py` guarda 20 hechos de proyecto a través del servidor MCP
real, mata el proceso, arranca uno **nuevo** sobre el mismo fichero y vuelve a
preguntar (N=20, hechos escritos por nosotros, una base que solo los contiene: una
comprobación del mecanismo, no un benchmark):

| preguntado con… | hit@3 antes | **hit@3 ahora** | hit@1 ahora | falso recuerdo seguro |
|---|:---:|:---:|:---:|:---:|
| la redacción guardada (control) | 1.00 | **1.00** | 1.00 | 0.00 |
| una paráfrasis, modo léxico | 0.05 | **0.75** | 0.50 | 0.00 |
| una paráfrasis, `HIPERCAMPO_SEMANTIC=1` | 0.40 | **0.90** | 0.70 | 0.00 |

La persistencia entre procesos funciona. Las paráfrasis volvían **vacías**: el suelo
de la puerta de abstención (0.19) quedaba por encima de 19 de 20, mientras el
ranking tenía el hecho correcto en el top 3 en 15 de 20. Ningún suelo escalar separa
"respuesta real" de "no relacionado" (la misma lección que LongMemEval), así que un
`hc_recall` explícito ahora deja el juicio al modelo: bajo el suelo devuelve los
mejores candidatos marcados `low_confidence`, sin reforzarlos. **El coste, dicho:**
las 10 preguntas ajenas reciben ahora candidatos marcados que el modelo debe
rechazar. El hook (sin que nadie pregunte) sigue absteniéndose.

**¿Lo usa de verdad un agente? Medido con llamadas reales al modelo.**
`python scripts/agent_demo.py --model haiku` lanza `claude -p` sin interfaz con las
mismas preguntas parafraseadas (el turno del usuario es la pregunta sola), en tres
brazos que solo difieren en las piezas de memoria: sin hooks del usuario, sin otros
servidores MCP, el mismo system prompt, que nunca menciona la memoria. Haiku 4.5,
N=10 por celda:

| brazo | respuesta en memoria → acierta | respuesta NO está → inventa | tokens/ejecución (en memoria / no) |
|---|:---:|:---:|---:|
| sin memoria | 0/10 | 1/10 | 73k / 77k |
| solo servidor MCP, antes | 0/10 | 1/10 | 64k / 102k |
| solo servidor MCP, ahora (dos ejecuciones) | **7/10, 5/10** | 1/10, 1/10 | 117k / 110k |
| MCP + hook (instalación real de Claude Code), ahora (dos ejecuciones) | **9/10, 8/10** | **0/10, 0/10** | 61–71k / 127–138k |

Dos ejecuciones del mismo código con horas de diferencia se movieron hasta 2 de 10:
es la varianza propia del modelo con N=10, así que hay que leerlas como rangos, no
como puntos.

La primera ejecución dio 0/10 en todos los brazos: el modelo nunca llamaba a la
herramienta por iniciativa propia, y el hook callaba ante las paráfrasis. Dos
cambios, medido cada uno por separado: **(1)** una pregunta clara bajo la puerta de
respuesta recibe 2–3 candidatos marcados como débiles (solo si la rozan) y el modelo
los juzga — brazo con hook 0 → 7/10, y rechazó los 10 candidatos débiles en
preguntas sin respuesta; **(2)** las instrucciones MCP del servidor dicen que una
pregunta sobre el proyecto va a `hc_recall` antes de responder — brazo solo MCP
0 → 7/10, que es lo que reciben los clientes sin hooks (Codex y otros); los dos
juntos, 9/10. **El mismo arnés con Sonnet 5** (`--model sonnet`, N=10): sin memoria
0/10, solo MCP 8/10, MCP + hook 9/10, nada inventado en ningún brazo; el brazo con
hook leyó 62k tokens por pregunta respondida frente a 79k sin memoria. La única
pregunta que fallan todos, "how do users log in?" frente a "Auth uses magic links",
no comparte palabras: un límite del modo léxico. **El coste, dicho:** el modelo ahora llama a la herramienta y da más
turnos, así que los tokens por ejecución subieron, sobre todo en preguntas que la
memoria no puede responder. N pequeño, hechos escritos por nosotros, un modelo;
respuestas puntuadas por palabra completa y un detector de "no lo sé", con las
respuestas crudas en el JSON.

**¿Rechaza los candidatos equivocados, o simplemente no los ve?** "0 inventadas"
por sí solo no lo distingue. La demo ahora lee el flujo de eventos de `claude -p` y
registra si una herramienta de hipercampo (o el hook, reproducido sobre una copia de
la misma base de datos) le puso de verdad un recuerdo delante al modelo. En las 10
preguntas sin respuesta, 3 repeticiones, Haiku 4.5 (`--sets unknown --repeat 3`, 90
ejecuciones, 2,25 $):

| brazo | vio un candidato equivocado | → inventa | no vio ninguno | → inventa |
|---|:---:|:---:|:---:|:---:|
| sin memoria | — | — | 30 | 3 |
| solo MCP | 26 (21 marcados débiles, 5 no) | **0** | 4 | 3 |
| MCP + hook | 30 (27 marcados débiles, 3 no) | **0** | 0 | — |

**56 exposiciones a un recuerdo equivocado, 0 respuestas construidas sobre él.**
Todas las invenciones que quedan son la misma pregunta, "what is the maximum image
upload size?", respondida desde el propio system prompt de Claude Code (sus límites
de subida de artifacts), no desde el proyecto: un sesgo del arnés, que se mantiene y
se dice en vez de cambiar la pregunta a escondidas. En el brazo solo MCP el modelo
no llamó a la herramienta en esa pregunta porque creía saberlo; en el brazo con hook
los candidatos ofrecidos le dijeron que la pregunta era sobre este proyecto, y se
abstuvo. **Lo que esto no demuestra:** estos candidatos equivocados son claramente
de otro tema (Flutter para "who leads the mobile team?"); los plausibles pero falsos
no están probados. Y la marca de débil apenas separa lo correcto de lo incorrecto a
esta escala: reproduciendo el hook en las 30 preguntas, marca también 17 de las 20
*con respuesta*, y su único "recuerdo relevante" sin marca en una pregunta sin
respuesta era erróneo. El modelo juzga el contenido, no la etiqueta. Los tokens en
estas preguntas subieron de 84k (sin memoria) a 120–122k por ejecución: se consulta
la memoria y luego se buscan los ficheros igualmente.

## Escala y latencia (medido)

| Corpus | Calidad | p95 | Visitado |
|--------|:---:|:---:|:---:|
| 655 documentos reales de la stdlib de Python | fidelidad navegación-vs-escaneo 1,000 | bloqueado por CI | 42,6% |
| 10.000 recuerdos estructurados | precisión@5 1,000 | ~2,2 ms | 1,751% |
| 100.000 recuerdos estructurados | precisión de grupo@5 1,000 | 6,94 ms | 1,094% |

Recall usa un grafo persistente y adaptado a la topología con landmarks VSA jerárquicos,
y conserva el escaneo completo acotable como fallback seguro. A 100k, el índice residente
ocupa 141,5 MB, la construcción fría tarda 7,46 s y la reutilización caliente 0,073 ms.
Los resultados estructurados miden el coste navegable; el gate de corpus real impide que
la velocidad oculte regresiones de recuperación. Se reproducen con `scripts/nav_scale.py`
y `scripts/nav_real.py --check`.

## Herramientas que gana cualquier agente

| Herramienta | Para qué |
|-------------|----------|
| `hc_remember(text, importance, confidence)` | Guarda algo (si es novedoso/sorprendente). `importance` = cuánto importa (≥0.8 protege del olvido); `confidence` = cuán fiable (pesa en el ranking). |
| `hc_recall(query, k, include_history, max_scan, nav, nav_auto)` | Recupera por similitud. Puede **abstenerse** (devolver `[]`). `max_scan` acota CPU/RAM para uso embebido/robots; `nav_auto` deja que el núcleo use navegación si es seguro. |
| `hc_muse(query, k)` | **Recuerdo inspirador**: trae conexiones *indirectas* y recuerdos **latentes** que pueden resurgir y atar ideas. Para intuición/brainstorming. |
| `hc_dream(max_bridges, dry_run)` | **Sueño creativo**: propone *puentes* entre recuerdos con un asociado común. Las hipótesis **no contaminan la memoria**: no propagan hasta confirmarse. |
| `hc_accept_bridge / hc_reject_bridge` | Confirma una hipótesis del sueño (pasa a ser asociación real) o la descarta. |
| `hc_update(target, new_text, memory_id)` | **Actualiza un hecho que cambió** (supersesión segura; el viejo queda como historia). |
| `hc_consolidate()` | Fase de sueño: agrupa episodios en conocimiento semántico. |
| `hc_forget(dry_run)` | Olvido activo. `dry_run=True` ensaya sin borrar. |
| `hc_remember_fact(subject, predicate, object, …)` | Guarda un **hecho estructurado** (VSA composicional). Si actualiza un hecho vigente, el anterior no se borra: se cierra su vigencia y queda como **historia**. |
| `hc_ask_role(role, …campos conocidos…, days_ago)` | Pregunta un campo sabiendo otros. Responde lo **vigente**; con `days_ago` responde qué era cierto entonces. |
| `hc_stats()` | Estado de la memoria (incluye la ruta de la BD). |

Guardrails (entorno): `HIPERCAMPO_MAX_MEMORIES` acota los recuerdos por contexto
(poda el de menor retención, nunca lo protegido); `HIPERCAMPO_REDACT_SECRETS=1`
enmascara los secretos detectados antes de guardarlos en vez de solo avisar.

## Lo que te cuesta (medido)

Una memoria que se come tu ventana de contexto estorba, así que la factura se
mide: `python scripts/tokens.py`.

| Fuente | Coste | Cuándo |
|---|---:|---|
| Herramientas anunciadas (7, por defecto) | ~1.080 tok | en **cada** petición |
| …con `HIPERCAMPO_TOOLS=all` (las 22) | ~2.810 tok | en cada petición |
| Inyección del hook | ≤350 tok | solo en los turnos que disparan |

Lo caro no es la memoria: son las descripciones de las herramientas, que viajan en
cada petición aunque nunca las llames. Por eso solo se anuncian las seis de uso
diario; las otras 15 se activan **en caliente** con `hc_tools`, que las registra,
avisa al cliente (`tools/list_changed`) y ejecuta la pedida en la misma llamada —
así la capacidad se mantiene aunque el cliente ignore el aviso.

Los recuerdos se inyectan **enteros o nada**: uno cortado por la mitad parece
información y no lo es, así que lo que no cabe se omite y *se dice*, indicando
`hc_recall` para pedirlo. Y cuando nadie ha preguntado, hipercampo solo interrumpe
si la activación *directa* del recuerdo supera un listón más exigente — medido,
porque ni el score final ni el contraste (z) separaban la señal del ruido.

Lo que cuesta hipercampo en sí (su **propio sobrecoste**, no un ahorro de la sesión):
recortar las herramientas lo bajó de ~87k a ~26k tokens en 30 turnos (estimación
por caracteres). Remedido con `tiktoken` sobre una base de datos de prueba sembrada
(`python scripts/tokens.py`, reproducible): **~33k tokens cada 30 turnos**, casi
todo las 7 definiciones de herramientas (1080 tok/petición); el hook añade ~36
tok/turno y saltó una vez sin motivo (1 falso disparo en 6 prompts). Frente a un
contexto que crece a 120–160k por llamada en una sesión larga, es ~1%.

## Una sesión o muchas, sin perder el hilo

Lo que inyecta hipercampo es poco. Una sesión larga sale cara por otra razón:
**cada llamada a la API vuelve a leer la conversación entera**. Medido con los propios
registros de Claude Code (`python scripts/session_cost.py`):

| Sesión | Llamadas | Contexto, primera llamada | Contexto, última llamada |
|---|---:|---:|---:|
| corta | 27 | 34k | 66k (1,9×) |
| larga | 61 | 44k | 157k (3,6×) |
| larga | 81 | 39k | 122k (3,1×) |

La mayor parte es lectura de caché, que se cobra más barata, así que son tokens
leídos y no dinero. Aun así, la salida es **abrir una sesión nueva**, que vuelve a la
base de unos 40k. Reproduciendo 4 sesiones largas reales (28,7M tokens leídos) como si
cada una se hubiera cortado al llegar a un tamaño de contexto y retomado desde el
marcapáginas de 250 tokens
(`python scripts/session_cost.py --min-calls 40 --cut 80000 100000 120000`):

| cortar a | tokens leídos | ahorro |
|---:|---:|---:|
| 80k | 18,5M | **36%** |
| 100k | 21,1M | **27%** |
| 120k | 24,0M | 16% |

Es una **cota superior**, y N=4 sesiones de un solo usuario: se reproduce el
crecimiento real entre llamadas, pero no que la sesión retomada vuelva a leer los
ficheros que necesita, y si el trabajo retomado sale igual de bien aún no está medido.

La compactación del propio Claude Code es el otro corte. `--compactions` informa de
cada una: cuánto cayó el contexto y cuántos ficheros volvieron a leer las 20 llamadas
siguientes que ya se habían leído antes (un fichero editado entre medias es una
comprobación, no una pérdida, y no cuenta). La única compactación de estos registros
hasta hoy: 501k → 61k, y **las 5 lecturas de después fueron relecturas**. N=1, y una
relectura es un indicio de lo que el resumen perdió, no una medida.

Eso solo compensa si no se pierde nada, así que hipercampo participa
en toda la vida de una sesión, no solo en cada turno:

```
 SessionStart ──▶ quién eres (reglas, lecciones)  +  dónde lo dejaste   ≤500 + ≤250 tok
      │
 cada mensaje ──▶ un ÍNDICE de lo relevante (#id → hc_recall para el detalle)  ≤350 tok
      │
 cada acción  ──▶ un REFLEJO, solo si casa con el disparador de una lección (visto en rojo)
      │
 PreCompact / ──▶ escribe el marcapáginas: título de la sesión, lo pedido, ficheros
 SessionEnd       cambiados (sin ediciones fallidas), commits, el final del último mensaje
```

El marcapáginas (`hipercampo/support/checkpoint.py`) es **extractivo, sin LLM**: fiable
en los hechos y más flojo en la intención. Hay uno por proyecto, se sobrescribe cada
vez y vive en `hipercampo.checkpoints.json` junto a la base de datos. Nunca entra en la
memoria, así que no compite con lo aprendido. Una sesión vacía nunca pisa un
marcapáginas real. Solo funciona en Claude Code, porque depende de hooks del ciclo de
vida que otros clientes no tienen. Se instala con `hipercampo hook-install --global`.

**Aún sin medir:** si una tarea retomada desde el marcapáginas acaba igual de bien que
una hecha en una sola sesión larga. Que una sesión corta lea menos tokens es
aritmética. Que cortar no pierda nada es lo que falta probar, y está abierto en el
[ROADMAP](ROADMAP.md).

## Los cuatro ejes de un recuerdo (novedad ≠ importancia ≠ fiabilidad ≠ utilidad)

| Eje | Qué mide | Quién lo pone | Para qué se usa |
|-----|----------|--------------|-----------------|
| **novedad / sorpresa** | ¿nuevo o predecible? (MDL) | derivado | decidir si **escribir** |
| **importancia** | ¿cuánto importa? | quien lo dice (`importance`) | **proteger** del olvido |
| **fiabilidad** | ¿cuán cierto? | quien lo dice (`confidence`) | **ranking** en la recuperación |
| **utilidad** | ¿cuánto se usa? | derivado (`access_count`) | **proteger** del olvido por uso |

El olvido combina los tres últimos en una *retención* transparente
(`0.4·importancia + 0.3·fiabilidad + 0.3·utilidad`): el tiempo marca candidatos,
pero el **valor** decide.

## Memoria composicional con roles (el diferenciador)

Lo que los embeddings **no** pueden: preguntar *quién hizo qué a quién* y acertar
por rol. Un hecho se codifica ligando cada valor a su ROL y agrupando; luego se
recupera cualquier campo por *unbinding* (`hipercampo/cycle/roles.py`):

```python
from hipercampo.roles import ItemMemory, encode_fact, query_role
im = ItemMemory()
hecho = encode_fact({"subject": "perro", "predicate": "muerde", "object": "hombre"}, im)
query_role(hecho, "subject", im)   # -> [("perro", 0.74)]
query_role(hecho, "object",  im)   # -> [("hombre", 0.76)]
```

`python scripts/roles_demo.py` enseña la clave: *"perro muerde hombre"* y *"hombre
muerde perro"* tienen los **mismos valores** pero el sujeto/objeto recuperados están
**invertidos** — un embedding denso los pone casi en el mismo punto; VSA los mantiene
distintos. Medido: recupera el valor correcto por rol con margen claro (0.74 vs 0.54)
y capacidad hasta 5 roles. Integrarlo en el ciclo MCP vivo es el siguiente paso
(ver [ROADMAP.md](ROADMAP.md)).

## Contextos, Docker, seguridad

**Contextos**: toda la memoria es **un solo fichero**; los namespaces
(`HIPERCAMPO_NAMESPACE`) son cajones dentro de él. Escribes en el tuyo y lees de
los que enlaces:

```
   ~/.hipercampo/hipercampo.db
   ├── __self__        identidad de trabajo del agente
   ├── personal        quién eres tú
   ├── proj-webshop  ══> escribes aquí cuando trabajas en la tienda
   └── proj-blog     ──> lo lees, pero nunca lo tocas
```

Lo enlazado **se lee, nunca se toca**: guardar, reforzar, olvidar y consolidar
operan solo sobre tu propio cajón, y un proyecto no enlazado es invisible. El mapa
completo, con las flechas de lectura y escritura, en
**[INSTALL.es.md](INSTALL.es.md)**.

- También puedes aislar por **ficheros distintos** (`HIPERCAMPO_DB`) en vez de
  namespaces. Aislamiento **local**, no seguridad multiusuario — hipercampo es
  local-first. Ver [SECURITY.md](../SECURITY.md).
- **Docker**: `docker compose build && docker compose run --rm hipercampo`.
- **Seguridad**: el texto recuperado es **dato, no instrucciones**. Salvaguardas
  integradas (`hipercampo/support/safety.py`): `hc_remember` avisa de posibles **secretos**
  (BD en claro), `hc_recall` marca como `untrusted` los recuerdos con pinta de
  **instrucciones inyectadas**. Avisan, no bloquean. Detalles en [SECURITY.md](../SECURITY.md).

## Arquitectura

```
texto ──▶ encoder.py ──▶ hipervector (10.000 bits)   semantic.py  puente denso
                              │                                   opcional (SimHash)
        vsa.py  (bind / bundle / permute / popcount vectorizado)
                              │
      roles.py  ── hechos composicionales (role-filler, vigencia temporal)
                              │
     memory.py  ── sorpresa · recuerdo+propagación · sueño · olvido · 4 ejes
                              │      └── safety.py (secretos / inyección), config.py (entorno)
      store.py  ── SQLite WAL (recuerdos + grafo, aislado por namespace, transaccional)
                              │      └── backup.py (copia consistente), audit.py (registro)
     policy.py  ── qué toca en ESTE turno (lecturas se ejecutan, escrituras se sugieren)
                              │
     server.py  ── MCP (stdio) ──▶ Claude · Codex · otros    cli.py ── terminal + hooks
                                                                        └── checkpoint.py
                                                                            (dónde lo dejaste)
```

Toda operación pública va envuelta en `@resiliente`: si SQLite falla, **avisa en el
registro, reconecta y reintenta una vez**; si aun así falla, devuelve un error legible
en vez de reventar. `hc_health` (o `hipercampo doctor`) informa de integridad, esquema,
lectura y permiso de escritura.

## Trabajo relacionado y posicionamiento honesto

hipercampo **no inventa** la computación hiperdimensional (HDC/VSA existe desde los
90: Kanerva, Plate), ni es el primer intento de memoria para agentes (Mem0, Letta,
Graphiti, MemGPT; MnemoCore usa HDC). Lo original es **la combinación concreta**:
VSA + sorpresa (MDL) + consolidación + olvido + cuatro ejes, como servidor **MCP**,
tratando la memoria como un **ciclo**. No afirmamos superar a las memorias híbridas;
exploramos un paradigma distinto, con sus límites medidos.

## Licencia y atribución

MIT (ver [LICENSE](../LICENSE)). Código original; dependencias e ideas acreditadas en
[ATTRIBUTION.md](ATTRIBUTION.md). Regla de la casa: **si usamos trabajo de otros,
sobre todo con copyright, se dice.**

## ¿Podría ser un producto? (spin-off, dicho abiertamente)

hipercampo es **local-first por diseño** — es su identidad, no una limitación de
presupuesto. Pero el núcleo (hipervectores binarios, escritura por sorpresa,
retención auditable) se traduciría a un backend de memoria multi-tenant: los
namespaces por inquilino ya existen, las máquinas de estados están testeadas y el
álgebra es barata en CPU a escala. Eso sería **otro proyecto, con financiación
detrás** — infraestructura seria, auditorías de seguridad, SLAs. Si esa es tu
conversación, abre un issue. El núcleo seguirá siendo libre, local y MIT igualmente.

## Agradecimientos

Este proyecto está **hecho con Claude y Codex, para todo agente que necesite memoria** —
los sistemas que la usan ayudan a mejorarla, con un humano haciéndola más rigurosa a cada paso.
Armando Jaleo puso el criterio, la paciencia y la regla de la casa: *medir antes
de creer, y decir la verdad de los límites.* Gracias a Pentti Kanerva y Tony Plate, cuyas
ideas de hace décadas siguen vivas aquí. Y a quien audita con rigor: la crítica
honesta hizo mejor a este proyecto en cada vuelta.

*Y sí — ¡felicidades a España! 🇪🇸⚽ Algunos recuerdos merecen `confidence=1.0`.*

> Una memoria no es un almacén: es un ciclo que guarda, relaciona, consolida y olvida.
> Si algún día esto ayuda a que las máquinas recuerden **con criterio** —y a que
> quien las usa pueda auditarlo—, habrá valido la pena. — hecho con cuidado. 🧠
