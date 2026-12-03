// Viewer webview. No frameworks or external libraries (the CSP blocks CDNs):
// hand-written DOM and canvas code. It communicates with the extension via messages.
(function () {
  const vscode = acquireVsCodeApi();
  const $ = (id) => document.getElementById(id);

  // --- language (es/en), set by the extension from vscode.env.language -----------
  // Bilingual community: default to English, use Spanish when VS Code does.
  const lang = (document.documentElement.lang || "en").toLowerCase().startsWith("es")
    ? "es" : "en";
  const DICT = {
    es: {
      filtrar: "Filtrar por texto…", comoBuscar: "Cómo buscar",
      filtrarTipo: "Filtrar por tipo", ordenar: "Ordenar",
      tipoTodos: "todos los tipos", ordReciente: "reciente", ordImp: "importancia",
      ordUsos: "usos", ordFuerza: "fuerza",
      vecindario: "vecindario", vecindarioTit: "Mostrar solo el nodo elegido y sus vecinos a N saltos (más legible que todo el grafo)",
      saltos: (n) => `${n} salto${n > 1 ? "s" : ""}`, elegirNodo: "Elige un nodo para ver su vecindario",
      optText: "Filtrar", optRecall: "Recall", optRecallAuto: "Recall · auto", optRecallNav: "Recall · grafo", optMuse: "Muse",
      pausar: "Pausar la memoria (modo 'no recordar')", reanudar: "Reanudar la memoria",
      refrescar: "Refrescar", cambiarBD: "Cambiar base de datos", todosContextos: "todos los contextos",
      banner: "Memoria <b>en pausa</b>: no se graban recuerdos nuevos ni se refuerzan (leer sí funciona).",
      optinOff: "hipercampo está <b>desactivado</b> en este proyecto. Aquí ni lee ni escribe.",
      optinOn: "Activar aquí",
      optinDisable: "Desactivar aquí",
      optinNotAdopted: "hipercampo está activo allí donde ya tiene memoria. Activar o "
        + "desactivar cualquier proyecto pasa al modo opt-in: desde entonces, el proyecto "
        + "que no esté en la lista queda apagado.",
      tabs: { list: "Lista", graph: "Mapa", timeline: "Tiempo", axes: "Ejes",
        ideas: "Ideas", facts: "Hechos", predictions: "Predicciones", tokens: "Tokens",
        log: "Registro", status: "Estado" },
      factsCargando: "Leyendo los hechos…",
      factsVacio: "Sin hechos estructurados. Se crean con hc_remember_fact (SUJETO⊗PREDICADO⊗OBJETO): el diferenciador VSA, consultable por rol.",
      factsIntro: "Hechos estructurados por ROL (sujeto·predicado·objeto·tiempo·fuente), con validez temporal: un hecho nuevo cierra la verdad anterior sin borrarla.",
      factsCerrado: "cerrado",
      predCargando: "Leyendo las predicciones…",
      predVacio: "Sin predicciones todavía. Antes de un experimento, hc_predict lo que esperas (y por qué, y con qué confianza); al medir, hc_outcome. Con el tiempo esto dice cuánto aciertas y para cuándo una idea ya se probó.",
      predIntro: "Lo que se esperaba ANTES de cada experimento y lo que pasó. La calibración compara la confianza declarada con los aciertos: si dices 80% y aciertas la mitad, tu intuición va sobrada.",
      predEstado: { open: "abierta", right: "acertada", partly: "a medias", wrong: "fallida" },
      predResumen: (n, hit, conf) => `${n} medida${n === 1 ? "" : "s"}: aciertos ${hit} con una confianza media de ${conf}`,
      predSesgo: { over: "sobreconfiada", under: "infraconfiada", ok: "bien calibrada" },
      predAbiertas: (n, dias) => `${n} abierta${n === 1 ? "" : "s"}` + (dias != null ? ` · la más antigua hace ${dias} d` : ""),
      predTramo: "confianza", predBrier: "Brier (0 es perfecto, 0,25 es tirar una moneda)",
      predPorque: "porque", predPaso: "resultado",
      vacio: "Nada que mostrar.",
      vacioHint: "Prueba a limpiar el buscador o activa «todos los contextos».",
      guion: "—", hoy: "hoy", dias: (n) => `hace ${n} d`, mes: (n) => `hace ${n} mes`,
      anos: (x) => `hace ${x} a`,
      deTotal: (n, t) => `${n} de ${t}`,
      escribeConsulta: (m) => `Escribe una consulta y pulsa Enter para buscar con ${m}.`,
      noEncontro: "No encontró nada. En modo recall puede haberse abstenido (sabe decir «no tengo nada»); prueba muse para conexiones indirectas.",
      nadaMostrar: "Nada que mostrar. Prueba a limpiar el buscador o activa «todos los contextos».",
      mImp: "imp", mFiab: "fiab", mFuerza: "fuerza", mUsos: "usos", mVisto: "visto",
      relevancia: "relevancia",
      nodosVisitados: (n) => `${n} nodos visitados`,
      actMuse: "Conexiones (muse)", actWake: "Despertar", actMove: "Mover a otro contexto",
      actForget: "Olvidar (reversible)", actPurge: "Borrar del todo (irreversible)",
      leyAsociacion: "asociación", leyPuente: "puente onírico", leyAtomo: "átomo → fuente",
      detMuse: "Conexiones", detWake: "Despertar", detForget: "Olvidar", detMove: "Mover",
      detPurge: "Borrar",
      tlLatente: "latente", tlPronto: "pronto latente",
      axImportancia: "importancia →", axFiabilidad: "fiabilidad →",
      consultandoEstado: "Consultando estado…",
      hCLI: "CLI", hBD: "Base de datos", hMemoria: "Memoria", hMCP: "Servidor MCP",
      hRegistro: "Registro (hooks y decisiones)",
      sVersion: "versión", sPython: "python", sMemoria: "memoria",
      sEnPausa: "EN PAUSA (no recuerda)", sActiva: "activa (recordando)",
      sEstado: "estado", sSana: "sana", sConProblemas: "con problemas",
      sIntegridad: "integridad", sEsquema: "esquema",
      sEsperada: (v, e) => `v${v} / esperada v${e}`,
      sEscribible: "escribible", sSi: "sí", sNo: "no", sTamano: "tamaño", sRuta: "ruta",
      sTotal: "total", sRecuerdos: (n) => `${n} recuerdos`,
      sEpisodicos: "episódicos activos", sSemanticos: "semánticos",
      sLatentes: "latentes", sArchivados: "archivados",
      sTokensTurno: "tokens/turno (presup.)",
      sEnMarcha: "en marcha", sMcpSi: (n) => `sí (${n})`, sMcpNo: "no (se arranca al usarse)",
      sDesde: (f) => `desde ${f}`,
      sActivo: "activo", sLogNo: "no (HIPERCAMPO_LOG=0)", sUltima: "última actividad",
      estadoHint: "El estado se consulta al abrir esta pestaña.",
      calculandoFactura: "Calculando la factura…",
      tGastados: "tokens gastados", tAhorrados: "ahorrados por el presupuesto",
      tInyecciones: "inyecciones", tHoy: "hoy",
      tMediaVs: "Media por inyección vs. presupuesto",
      tMedia: "media", tPresupHook: "presupuesto hook", tPresupId: "presupuesto identidad",
      tReset: "reset", matarServidor: "Cerrar este servidor (el cliente lo relanza al usarlo)",
      tTok: "tok", tTokTurno: "tok/turno", tSinLimite: "sin límite",
      tHistoria: (n) => `Historia (${n} inyecciones · rojo = sobre presupuesto)`,
      tEstimacion: (m) => `Siempre es una <b>estimación</b> y lo dice: ${m}. El tokenizador de Claude no es público; solo su API es exacta.`,
      leyendoRegistro: "Leyendo el registro…",
      registroVacio: "El registro está vacío o desactivado (HIPERCAMPO_LOG=0).",
      phRecall: "Escribe una consulta…",
      phMuse: "Escribe una semilla…",
      buscandoCon: (m) => `buscando con ${m}…`,
      tokRecall: (n) => `~${n} tok`,
      tokRecallTit: "Estimación de los tokens de este resultado (lo que cruzaría al agente por MCP). Siempre es aproximada.",
      errorLeer: "No se pudo leer la memoria:\n\n",
      issueTitle: "Reportar un problema (GitHub)",
      tejer: "Tejer el grafo de vecinos (densifica el mapa)",
      abrirLog: "Abrir el fichero de registro",
      backup: "Copia de seguridad",
      backupHint: "Crea una copia consistente del .db",
      sMcpDb: "memoria", sMcpCtx: "contexto",
      reiniciarActualizar: "Sirve código VIEJO — reiniciar para actualizar",
      sMcpViejo: (v) => `⚠ código viejo (${v || "?"})`,
      sMcpViejoAviso: "Este servidor arrancó antes de la última actualización de "
        + "hipercampo: sigue sirviendo el código anterior. Pulsa «Reiniciar» para "
        + "que cargue lo nuevo; el cliente lo relanza al usarlo.",
      sMcpDesconocida: "(no legible en este sistema)",
      ideasCargando: "Buscando ideas (puentes entre recuerdos)…",
      ideasVacio: "Sin ideas nuevas por ahora. El sueño propone puentes cuando dos recuerdos comparten un asociado común pero no están conectados; con poca memoria aún no hay qué cruzar.",
      ideasIntro: "Conexiones que la memoria descubrió SOLA entre recuerdos lejanos: dos notas que no guardaste juntas pero que comparten un 'puente' común. Son pistas para ideas nuevas, no verdades — no se graban. En cada una: los dos recuerdos y el puente que los enlaza.",
      ideasVia: "ambos evocan",
      ideasHipotesis: (a, b, via) => `«${a}» y «${b}» quizá se relacionan`,
      ideasSim: "afinidad",
      ideasDiag: "Diagnóstico",
      ideasRazones: { too_few_memories: "pocos recuerdos", no_links: "sin enlaces", graph_too_closed: "grafo demasiado cerrado", candidates_below_quality: "candidatos descartados por calidad", ok: "hay candidatos" },
      actAnalizando: "analizando…", actRecordando: "recordando…",
      actGuardando: "guardando recuerdo…", actOlvidando: "olvidando recuerdo…",
      actBuscandoIdeas: "buscando ideas nuevas…", actSonando: "soñando…",
      actIdeaEncontrada: "he encontrado una idea que te podría servir — ¿la miras?",
      actAhorrado: (n) => `has ahorrado ${n} tokens en el contexto…`,
      // --- usabilidad: cada control dice qué es y para qué sirve -------------------
      mas: "Más", masAcciones: "Más acciones", buscar: "Buscar",
      tejerCorto: "Tejer el grafo de vecinos", tejerHint: "Densifica el mapa (puede tardar)",
      cambiarBDCorto: "Cambiar base de datos…", cambiarBDHint: "Abrir otro fichero .db",
      issueCorto: "Reportar un problema…", issueHint: "Abre GitHub",
      tipo: "Tipo", orden: "Orden", tipoTodosCorto: "todos",
      todos: "Todos", todosTit: "Ver los recuerdos de todos los contextos",
      chipSolo: (ns) => `Ver solo «${ns}» (otro clic: volver a todos)`,
      contextos: (n) => `${n} contextos`,
      recuerdos: (n) => `${n} recuerdo${n === 1 ? "" : "s"}`,
      deTotalTit: "Recuerdos que se ven, del total cargado",
      modeHints: {
        recall: "Busca por significado, como el agente (con su presupuesto). Pulsa Enter.",
        "recall-auto": "Recall que decide solo si recorrer el grafo de vecinos o escanear. Pulsa Enter.",
        "recall-nav": "Recall que parte del grafo de vecinos para encontrar candidatos. Pulsa Enter.",
        muse: "Conexiones indirectas («eureka») a partir de una semilla. Pulsa Enter.",
      },
      optTextTit: "Filtra al instante por texto, contexto o tipo",
      kindLbl: { episodic: "episódico", semantic: "semántico" },
      fLatente: "latente", fLatenteTit: "Dormido: no aparece en recall hasta que se despierte",
      fConsol: "consolidado", fConsolTit: "Resumen semántico creado al consolidar varios recuerdos",
      fReempl: "reemplazado", fReemplTit: "Una verdad posterior lo sustituyó; se conserva como historia",
      fPronto: "pronto latente", fProntoTit: "Débil y sin usar: si nadie lo recupera, se dormirá (estimación)",
      mImpL: "importancia", mFiabL: "fiabilidad", mFuerzaL: "fuerza", mUsosL: "usos", mVistoL: "visto",
      mImpTit: "Importancia (0–1): cuánto pesa al decidir qué recordar",
      mFiabTit: "Fiabilidad (0–1): confianza en que sea cierto",
      mFuerzaTit: "Fuerza (0–1): baja con el tiempo, sube cada vez que se usa",
      mUsosTit: "Veces que se ha recuperado",
      mVistoTit: "Último acceso",
      scoreTit: "Puntuación de relevancia de esta búsqueda",
      cerrar: "Cerrar",
      encajar: "Encajar en la vista (o doble clic en el fondo)", leyenda: "Leyenda",
      mapaAyuda: "Rueda: zoom · arrastrar: mover · doble clic: encajar · clic en un nodo: detalle",
      saltosTit: "Distancia del vecindario (activa «vecindario» para usarla)",
      ejesNota: "Arriba a la derecha: importante y fiable. Abajo a la derecha: importante pero dudoso, conviene revisarlo. El tamaño es la fuerza.",
      reiniciar: "Reiniciar", cerrarSrv: "Cerrar",
      bajar: "Bajar 50", subir: "Subir 50", resetTit: "Volver al presupuesto por defecto",
      sinNada: "Aún no hay recuerdos aquí.",
      sinNadaHint: "Se crean cuando el agente usa hc_remember, o con «hipercampo remember».",
    },
    en: {
      filtrar: "Filter by text…", comoBuscar: "How to search",
      filtrarTipo: "Filter by type", ordenar: "Sort",
      tipoTodos: "all types", ordReciente: "recent", ordImp: "importance",
      ordUsos: "uses", ordFuerza: "strength",
      vecindario: "neighborhood", vecindarioTit: "Show only the chosen node and its neighbors N hops away (more legible than the whole graph)",
      saltos: (n) => `${n} hop${n > 1 ? "s" : ""}`, elegirNodo: "Pick a node to see its neighborhood",
      optText: "Filter", optRecall: "Recall", optRecallAuto: "Recall · auto", optRecallNav: "Recall · graph", optMuse: "Muse",
      pausar: "Pause the memory ('don't remember' mode)", reanudar: "Resume the memory",
      refrescar: "Refresh", cambiarBD: "Change database", todosContextos: "all contexts",
      banner: "Memory <b>paused</b>: no new memories are written or reinforced (reading still works).",
      optinOff: "hipercampo is <b>off</b> in this project. It neither reads nor writes here.",
      optinOn: "Enable here",
      optinDisable: "Disable here",
      optinNotAdopted: "hipercampo is on everywhere it already has memory. Enabling or "
        + "disabling any project switches to opt-in: from then on, a project that is not "
        + "on the list is off.",
      tabs: { list: "List", graph: "Map", timeline: "Timeline", axes: "Axes",
        ideas: "Ideas", facts: "Facts", predictions: "Predictions", tokens: "Tokens",
        log: "Log", status: "Status" },
      factsCargando: "Reading facts…",
      factsVacio: "No structured facts yet. Created with hc_remember_fact (SUBJECT⊗PREDICATE⊗OBJECT): the VSA differentiator, queryable by role.",
      factsIntro: "Facts structured by ROLE (subject·predicate·object·time·source), with temporal validity: a new fact closes the previous truth without deleting it.",
      factsCerrado: "closed",
      predCargando: "Reading predictions…",
      predVacio: "No predictions yet. Before an experiment, hc_predict what you expect (and why, and how sure); once measured, hc_outcome. Over time this says how often you are right, and stops an idea that was already tried.",
      predIntro: "What was expected BEFORE each experiment, and what happened. Calibration compares the stated confidence with the hits: say 80% and be right half the time, and intuition is running hot.",
      predEstado: { open: "open", right: "right", partly: "partly", wrong: "wrong" },
      predResumen: (n, hit, conf) => `${n} measured: right ${hit} at a mean stated confidence of ${conf}`,
      predSesgo: { over: "overconfident", under: "underconfident", ok: "well calibrated" },
      predAbiertas: (n, days) => `${n} open` + (days != null ? ` · oldest ${days} d ago` : ""),
      predTramo: "confidence", predBrier: "Brier (0 is perfect, 0.25 is a coin toss)",
      predPorque: "because", predPaso: "outcome",
      vacio: "Nothing to show.",
      vacioHint: "Try clearing the search or turn on “all contexts”.",
      guion: "—", hoy: "today", dias: (n) => `${n}d ago`, mes: (n) => `${n}mo ago`,
      anos: (x) => `${x}y ago`,
      deTotal: (n, t) => `${n} of ${t}`,
      escribeConsulta: (m) => `Type a query and press Enter to search with ${m}.`,
      noEncontro: "Nothing found. In recall mode it may have abstained (it can say “I have nothing”); try muse for indirect connections.",
      nadaMostrar: "Nothing to show. Try clearing the search or turn on “all contexts”.",
      mImp: "imp", mFiab: "conf", mFuerza: "strength", mUsos: "uses", mVisto: "seen",
      relevancia: "relevance",
      nodosVisitados: (n) => `${n} nodes visited`,
      actMuse: "Connections (muse)", actWake: "Wake", actMove: "Move to another context",
      actForget: "Forget (reversible)", actPurge: "Delete for good (irreversible)",
      leyAsociacion: "association", leyPuente: "dream bridge", leyAtomo: "atom → source",
      detMuse: "Connections", detWake: "Wake", detForget: "Forget", detMove: "Move",
      detPurge: "Delete",
      tlLatente: "dormant", tlPronto: "soon dormant",
      axImportancia: "importance →", axFiabilidad: "reliability →",
      consultandoEstado: "Checking status…",
      hCLI: "CLI", hBD: "Database", hMemoria: "Memory", hMCP: "MCP server",
      hRegistro: "Log (hooks and decisions)",
      sVersion: "version", sPython: "python", sMemoria: "memory",
      sEnPausa: "PAUSED (not remembering)", sActiva: "active (remembering)",
      sEstado: "state", sSana: "healthy", sConProblemas: "has problems",
      sIntegridad: "integrity", sEsquema: "schema",
      sEsperada: (v, e) => `v${v} / expected v${e}`,
      sEscribible: "writable", sSi: "yes", sNo: "no", sTamano: "size", sRuta: "path",
      sTotal: "total", sRecuerdos: (n) => `${n} memories`,
      sEpisodicos: "active episodic", sSemanticos: "semantic",
      sLatentes: "dormant", sArchivados: "archived",
      sTokensTurno: "tokens/turn (budget)",
      sEnMarcha: "running", sMcpSi: (n) => `yes (${n})`, sMcpNo: "no (starts on use)",
      sDesde: (f) => `since ${f}`,
      sActivo: "enabled", sLogNo: "no (HIPERCAMPO_LOG=0)", sUltima: "last activity",
      estadoHint: "Status is fetched when you open this tab.",
      calculandoFactura: "Computing the bill…",
      tGastados: "tokens spent", tAhorrados: "saved by the budget",
      tInyecciones: "injections", tHoy: "today",
      tMediaVs: "Average per injection vs. budget",
      tMedia: "average", tPresupHook: "hook budget", tPresupId: "identity budget",
      tReset: "reset", matarServidor: "Close this server (the client relaunches it on use)",
      tTok: "tok", tTokTurno: "tok/turn", tSinLimite: "no limit",
      tHistoria: (n) => `History (${n} injections · red = over budget)`,
      tEstimacion: (m) => `Always an <b>estimate</b>, and it says so: ${m}. Claude's tokenizer isn't public; only its API is exact.`,
      leyendoRegistro: "Reading the log…",
      registroVacio: "The log is empty or disabled (HIPERCAMPO_LOG=0).",
      phRecall: "Type a query…",
      phMuse: "Type a seed…",
      buscandoCon: (m) => `searching with ${m}…`,
      tokRecall: (n) => `~${n} tok`,
      tokRecallTit: "Estimated tokens for this result (what would cross to the agent over MCP). Always approximate.",
      errorLeer: "Couldn't read the memory:\n\n",
      issueTitle: "Report a problem (GitHub)",
      tejer: "Weave the neighbor graph (densifies the map)",
      abrirLog: "Open the log file",
      backup: "Backup",
      backupHint: "Make a consistent copy of the .db",
      sMcpDb: "memory", sMcpCtx: "context",
      reiniciarActualizar: "Running OLD code — restart to update",
      sMcpViejo: (v) => `⚠ old code (${v || "?"})`,
      sMcpViejoAviso: "This server started before hipercampo's last update: it's still "
        + "serving the old code. Press “Restart” to load the new one; the client "
        + "relaunches it on use.",
      sMcpDesconocida: "(not readable on this system)",
      ideasCargando: "Looking for ideas (bridges between memories)…",
      ideasVacio: "No new ideas yet. Dreaming proposes bridges when two memories share a common associate but aren't connected; with little memory there's nothing to cross yet.",
      ideasIntro: "Hypotheses the memory suggests — connections you didn't know yet. They're proposals, not truths: nothing has been saved.",
      ideasVia: "both evoke",
      ideasHipotesis: (a, b, via) => `“${a}” and “${b}” might be related`,
      ideasSim: "affinity",
      ideasDiag: "Diagnostic",
      ideasRazones: { too_few_memories: "too few memories", no_links: "no links", graph_too_closed: "graph too closed", candidates_below_quality: "candidates below quality", ok: "has candidates" },
      actAnalizando: "analyzing…", actRecordando: "recalling…",
      actGuardando: "saving a memory…", actOlvidando: "forgetting a memory…",
      actBuscandoIdeas: "looking for new ideas…", actSonando: "dreaming…",
      actIdeaEncontrada: "found an idea that might help you — take a look?",
      actAhorrado: (n) => `saved ${n} tokens off the context…`,
      // --- usability: every control says what it is and what it is for -----------
      mas: "More", masAcciones: "More actions", buscar: "Search",
      tejerCorto: "Weave the neighbor graph", tejerHint: "Densifies the map (may take a while)",
      cambiarBDCorto: "Change database…", cambiarBDHint: "Open another .db file",
      issueCorto: "Report a problem…", issueHint: "Opens GitHub",
      tipo: "Type", orden: "Sort", tipoTodosCorto: "all",
      todos: "All", todosTit: "Show memories from every context",
      chipSolo: (ns) => `Show only “${ns}” (click again: back to all)`,
      contextos: (n) => `${n} contexts`,
      recuerdos: (n) => `${n} memor${n === 1 ? "y" : "ies"}`,
      deTotalTit: "Memories shown, of the total loaded",
      modeHints: {
        recall: "Searches by meaning, like the agent does (with its budget). Press Enter.",
        "recall-auto": "Recall that decides on its own whether to walk the neighbor graph or scan. Press Enter.",
        "recall-nav": "Recall that starts from the neighbor graph to find candidates. Press Enter.",
        muse: "Indirect (“eureka”) connections from a seed. Press Enter.",
      },
      optTextTit: "Filters instantly by text, context or type",
      kindLbl: { episodic: "episodic", semantic: "semantic" },
      fLatente: "dormant", fLatenteTit: "Asleep: left out of recall until woken",
      fConsol: "consolidated", fConsolTit: "Semantic summary created by consolidating several memories",
      fReempl: "superseded", fReemplTit: "A later truth replaced it; kept as history",
      fPronto: "soon dormant", fProntoTit: "Weak and unused: unless recalled, it will fall asleep (estimate)",
      mImpL: "importance", mFiabL: "confidence", mFuerzaL: "strength", mUsosL: "uses", mVistoL: "seen",
      mImpTit: "Importance (0–1): how much it weighs when deciding what to recall",
      mFiabTit: "Confidence (0–1): how sure we are it's true",
      mFuerzaTit: "Strength (0–1): fades with time, grows each time it's used",
      mUsosTit: "Times it has been recalled",
      mVistoTit: "Last access",
      scoreTit: "Relevance score for this search",
      cerrar: "Close",
      encajar: "Fit to view (or double-click the background)", leyenda: "Legend",
      mapaAyuda: "Wheel: zoom · drag: pan · double-click: fit · click a node: details",
      saltosTit: "Neighborhood distance (turn on “neighborhood” to use it)",
      ejesNota: "Top right: important and reliable. Bottom right: important but doubtful, worth reviewing. Size is strength.",
      reiniciar: "Restart", cerrarSrv: "Close",
      bajar: "Lower by 50", subir: "Raise by 50", resetTit: "Back to the default budget",
      sinNada: "No memories here yet.",
      sinNadaHint: "They're created when the agent uses hc_remember, or with “hipercampo remember”.",
    },
  };
  const L = DICT[lang];

  // --- icons ------------------------------------------------------------------
  // Hand-drawn 16px line icons in the spirit of VS Code's codicons. They replace the
  // emoji the panel used to use (💡📁💤🗑️🕸🐛): emoji render differently on every
  // OS — 🕸 came out as a pentagon on Windows — ignore the theme's colors and say
  // nothing to a screen reader. These follow currentColor, so they take the theme.
  const P = (d) => `<path d="${d}"/>`;
  const ICONS = {
    pause: P("M5.5 3.5v9M10.5 3.5v9"),
    play: P("M5 3.2v9.6L12.5 8z"),
    refresh: P("M13 8a5 5 0 1 1-1.5-3.6M13 2.5v2.5h-2.5"),
    more: '<circle cx="3.5" cy="8" r="1"/><circle cx="8" cy="8" r="1"/><circle cx="12.5" cy="8" r="1"/>',
    weave: '<circle cx="4" cy="4" r="1.6"/><circle cx="12" cy="5" r="1.6"/><circle cx="7" cy="12" r="1.6"/>'
      + P("M5.5 4.3l4.9.5M4.7 5.4l1.6 5.1M10.9 6.2l-2.8 4.6"),
    database: '<ellipse cx="8" cy="3.8" rx="5" ry="1.8"/>' + P("M3 3.8v8.4c0 1 2.2 1.8 5 1.8s5-.8 5-1.8V3.8M3 8c0 1 2.2 1.8 5 1.8s5-.8 5-1.8"),
    bug: P("M5.5 6.5a2.5 2.5 0 0 1 5 0v3a2.5 2.5 0 0 1-5 0zM8 7v5M2.5 8h3M10.5 8h3M3 5l2.5 1.5M13 5l-2.5 1.5M3 12l2.5-1.5M13 12l-2.5-1.5M6.5 4L5.5 2.5M9.5 4l1-1.5"),
    bulb: P("M6 12.5h4M6.5 14.5h3M8 1.5a4.5 4.5 0 0 0-2.6 8.2c.4.3.6.7.6 1.1v.7h4v-.7c0-.4.2-.8.6-1.1A4.5 4.5 0 0 0 8 1.5z"),
    move: P("M1.5 4.5v8h13v-7H8L6.5 3.5h-5zM6 9h5M9 7l2 2-2 2"),
    moon: P("M13 9.5A5.5 5.5 0 1 1 6.5 3a4.5 4.5 0 0 0 6.5 6.5z"),
    sun: '<circle cx="8" cy="8" r="2.6"/>' + P("M8 1.5v1.6M8 12.9v1.6M1.5 8h1.6M12.9 8h1.6M3.4 3.4l1.1 1.1M11.5 11.5l1.1 1.1M3.4 12.6l1.1-1.1M11.5 4.5l1.1-1.1"),
    trash: P("M2.5 4h11M6 4V2.5h4V4M4 4l.7 9.5h6.6L12 4M6.8 6.5v5M9.2 6.5v5"),
    fit: P("M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4"),
    info: '<circle cx="8" cy="8" r="6.2"/>' + P("M8 7.2v4M8 4.6v.4"),
    close: P("M3.5 3.5l9 9M12.5 3.5l-9 9"),
    save: P("M2.5 2.5h9l2 2v9h-11zM5 2.5v3.5h5V2.5M5 13.5V9.5h6v4"),
    file: P("M3.5 1.5h6l3 3v10h-9zM9.5 1.5v3h3M5.5 8h5M5.5 10.5h5"),
    restart: P("M2.5 8a5.5 5.5 0 1 0 1.6-3.9M2.5 2.5v2.5H5"),
  };
  const icon = (name) => `<svg width="16" height="16" viewBox="0 0 16 16" fill="none" `
    + `stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" `
    + `aria-hidden="true">${ICONS[name] || ""}</svg>`;
  // Dot icons are drawn with circles: fill them so three dots read as "more".
  const iconFilled = (name) => icon(name).replace('fill="none"', 'fill="currentColor"');
  const own = (obj, k) => Object.prototype.hasOwnProperty.call(obj, k);

  // --- state ----------------------------------------------------------------
  let MEM = [];          // Memory nodes from the latest fetch.
  let EDGES = [];        // Graph edges.
  let SCOPE = "";
  let HITS = null;       // Recall/muse results; null means no agent search.
  let ACTIVE = null;     // Set of active namespace chips; null means all.
  let FIRST_LOAD = true; // Only the first load picks the filter; refreshes keep the user's.
  let VIEW = "list";
  let PAUSED = false;    // "Don't remember" mode.
  let NBHD = false;      // Map neighborhood mode: selected node plus N hops.
  let HOPS = 2;          // Neighborhood hop count.
  let MAP_FOCUS = null;    // ID of the neighborhood's center node.

  // --- utilities ------------------------------------------------------------
  const norm = (s) => String(s || "").toLowerCase()
    .normalize("NFD").replace(/[̀-ͯ]/g, "");

  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[c]);
  }

  // Stable color per namespace: the same project always gets the same hue.
  function hue(ns) {
    let h = 0;
    for (const ch of String(ns || "")) h = (h * 31 + ch.charCodeAt(0)) % 360;
    return h;
  }
  // --- theme kind -------------------------------------------------------------
  // Colors the panel computes itself (one hue per context, the map's states, the log)
  // were tuned for a dark background: on a light theme a 55%-lightness yellow context
  // name is unreadable. VS Code tags <body> with the theme kind; when it is absent
  // (the standalone preview) the background's luminance decides.
  let THEME = null;   // "light" | "dark" | "hc-dark" | "hc-light"
  function themeKind() {
    if (THEME) return THEME;
    const c = document.body.classList;
    if (c.contains("vscode-high-contrast-light")) THEME = "hc-light";
    else if (c.contains("vscode-high-contrast")) THEME = "hc-dark";
    else if (c.contains("vscode-light")) THEME = "light";
    else if (c.contains("vscode-dark")) THEME = "dark";
    else {
      const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)/.exec(getComputedStyle(document.body).backgroundColor || "");
      const lum = m ? (0.2126 * m[1] + 0.7152 * m[2] + 0.0722 * m[3]) / 255 : 0;
      THEME = lum > 0.5 ? "light" : "dark";
    }
    return THEME;
  }
  const isLight = () => themeKind() === "light" || themeKind() === "hc-light";
  // Darker, more saturated on light backgrounds so text in that color stays readable.
  const nsColor = (ns) => isLight() ? `hsl(${hue(ns)} 70% 36%)` : `hsl(${hue(ns)} 60% 58%)`;

  // Color by the memory's COGNITIVE STATE (the differentiator: Obsidian colors by
  // folder; here color tells the memory's LIFE). Priority: dormant/superseded overrides
  // kind; an atom (document fragment) is green, matching its edge.
  const STATE_COLORS_DARK = {
    episodic: "#5cc8e8",     // Cyan: hippocampus, fresh.
    semantic: "#d9a648",     // Gold: cortex, consolidated knowledge.
    atom: "#78be8c",         // Green: fragment → source, matching the atom edge.
    superseded: "#c98a8a",   // Muted red: closed truth.
    dormant: "#7a7f8a",      // Gray: dormant.
  };
  // Same hues, darkened until they hold contrast on white.
  const STATE_COLORS_LIGHT = {
    episodic: "#1683a8", semantic: "#a8740c", atom: "#2f8a4c",
    superseded: "#b04a4a", dormant: "#8a8f99",
  };
  let STATE_COLORS = STATE_COLORS_DARK;
  function applyThemeColors() {
    THEME = null;
    STATE_COLORS = isLight() ? STATE_COLORS_LIGHT : STATE_COLORS_DARK;
  }
  const STATE_LABELS = {
    es: { episodic: "episódico", semantic: "semántico", atom: "átomo",
      superseded: "reemplazado", dormant: "latente" },
    en: { episodic: "episodic", semantic: "semantic", atom: "atom",
      superseded: "superseded", dormant: "dormant" },
  };
  function estadoNodo(m, atomSet) {
    if (m.dormant) return "dormant";
    if (m.superseded) return "superseded";
    if (atomSet && atomSet.has(m.id)) return "atom";
    if (m.kind === "semantic" || m.consolidated) return "semantic";
    return "episodic";
  }

  function fecha(ts) {
    if (!ts) return L.guion;
    const d = (Date.now() / 1000 - ts) / 86400;
    if (d < 1) return L.hoy;
    if (d < 30) return L.dias(Math.round(d));
    if (d < 365) return L.mes(Math.round(d / 30));
    return L.anos((d / 365).toFixed(1));
  }

  // "Soon dormant" heuristic: weak, old, and still awake. It is approximate (actual
  // decay lives in the engine) and is labeled accordingly in the UI.
  function soonDormant(m) {
    if (m.dormant) return false;
    const edad = (Date.now() / 1000 - (m.last_access || 0)) / 86400;
    return (m.strength || 0) < 0.4 && edad > 7 && (m.importance || 0) < 0.8;
  }

  // Atoms are destinations of type='atom' edges. Compute once per filter/render pass.
  function atomSetGlobal() {
    const s = new Set();
    for (const e of EDGES) if (e.type === "atom") s.add(e.dst);
    return s;
  }

  // Visible memories: namespace chips + kind (cognitive state) filter + text in text
  // mode. Kind uses the SAME classification as the Map color.
  function visibleMemories() {
    let base = HITS !== null ? HITS : MEM;
    if (ACTIVE) base = base.filter((m) => ACTIVE.has(m.namespace));
    const kind = ($("kind") && $("kind").value) || "";
    if (kind) {
      const atomSet = atomSetGlobal();
      base = base.filter((m) => estadoNodo(m, atomSet) === kind);
    }
    const q = norm($("q").value.trim());
    if (q && $("mode").value === "text") {
      base = base.filter((m) => norm(m.text).includes(q)
        || norm(m.namespace).includes(q) || norm(m.kind).includes(q));
    }
    return base;
  }

  // LIST ordering is client-side. Recall results are NEVER reordered: their order is
  // the engine's relevance decision, and overriding it would misrepresent its priorities.
  const SORTERS = {
    recent: (a, b) => (b.last_access || 0) - (a.last_access || 0),
    importance: (a, b) => (b.importance || 0) - (a.importance || 0),
    uses: (a, b) => (b.access_count || 0) - (a.access_count || 0),
    strength: (a, b) => (b.strength || 0) - (a.strength || 0),
  };

  // The browsing list hides atom fragments by default, but an explicit atom filter
  // must reveal them. Keep this transformation separate so the counter, empty state,
  // and rendered cards all describe the same set.
  function listMemories(items) {
    if (HITS === null) {
      if ((($("kind") && $("kind").value) || "") !== "atom") {
        const children = atomSetGlobal();
        if (children.size) items = items.filter((m) => !children.has(m.id));
      }
      const compare = SORTERS[($("sort") && $("sort").value) || "recent"];
      if (compare) items = [...items].sort(compare);
    }
    return items;
  }

  // --- static labels, applied in the selected language at startup -----------
  const labelled = (el, text) => { if (el) { el.title = text; el.setAttribute("aria-label", text); } };
  function menuItem(el, iconName, text, hint) {
    if (!el) return;
    el.querySelector(".mi-icon").innerHTML = icon(iconName);
    el.querySelector(".mi-text").textContent = text;
    el.querySelector(".mi-hint").textContent = hint;
  }
  function applyLanguage() {
    $("q").placeholder = L.filtrar;
    labelled($("q"), L.buscar);
    labelled($("mode"), L.comoBuscar);
    const opts = $("mode").options;
    opts[0].textContent = L.optText; opts[0].title = L.optTextTit;
    opts[1].textContent = L.optRecall; opts[1].title = L.modeHints.recall;
    opts[2].textContent = L.optRecallAuto; opts[2].title = L.modeHints["recall-auto"];
    opts[3].textContent = L.optRecallNav; opts[3].title = L.modeHints["recall-nav"];
    opts[4].textContent = L.optMuse; opts[4].title = L.modeHints.muse;
    const ksel = $("kind");
    if (ksel) {
      ksel.title = L.filtrarTipo;
      $("kind-label").textContent = L.tipo;
      const klbl = STATE_LABELS[lang];
      ksel.options[0].textContent = L.tipoTodosCorto;
      for (const o of ksel.options) if (o.value && own(klbl, o.value)) o.textContent = klbl[o.value];
    }
    const ssel = $("sort");
    if (ssel) {
      ssel.title = L.ordenar;
      $("sort-label").textContent = L.orden;
      const st = { recent: L.ordReciente, importance: L.ordImp, uses: L.ordUsos, strength: L.ordFuerza };
      for (const o of ssel.options) if (st[o.value]) o.textContent = st[o.value];
    }
    const nl = $("nbhd-label"); if (nl) nl.textContent = L.vecindario;
    const nb = $("nbhd-ctl"); if (nb) nb.title = L.vecindarioTit;
    const hp = $("hops");
    if (hp) { hp.title = L.saltosTit; for (const o of hp.options) o.textContent = L.saltos(Number(o.value)); }
    labelled($("map-fit"), L.encajar); $("map-fit").innerHTML = icon("fit");
    labelled($("legend-toggle"), L.leyenda); $("legend-toggle").innerHTML = icon("info");
    labelled($("refresh"), L.refrescar); $("refresh").innerHTML = icon("refresh");
    labelled($("more-actions"), L.masAcciones); $("more-actions").innerHTML = iconFilled("more");
    menuItem($("weave"), "weave", L.tejerCorto, L.tejerHint);
    menuItem($("choose-db"), "database", L.cambiarBDCorto, L.cambiarBDHint);
    menuItem($("issue"), "bug", L.issueCorto, L.issueHint);
    $("paused-banner").innerHTML = L.banner;
    $("all-label").textContent = L.todos;
    $("all-chip").title = L.todosTit;
    $("count").title = L.deTotalTit;
    $("tab-more-label").textContent = L.mas;
    document.querySelectorAll(".tab[data-view]").forEach((t) => {
      const k = t.dataset.view;
      if (L.tabs[k]) t.textContent = L.tabs[k];
    });
    const emptyPs = $("empty").querySelectorAll("p");
    if (emptyPs[0]) emptyPs[0].textContent = L.vacio;
    if (emptyPs[1]) emptyPs[1].textContent = L.vacioHint;
    renderPause();   // Set the pause-button title from the language and state.
  }

  // --- namespace chips ------------------------------------------------------
  function renderChips() {
    const cont = $("chips");
    const todos = [...new Set(MEM.map((m) => m.namespace))].sort();
    // With one context there is nothing to choose: the row (and "All") would be noise.
    $("ctx-row").classList.toggle("hidden", todos.length <= 1);
    if (todos.length <= 1) { cont.innerHTML = ""; return; }
    cont.innerHTML = "";
    for (const ns of todos) {
      // Highlighted only when it is a deliberate choice: with "All" on, every chip
      // lit up said nothing, and the click (which isolates) looked like a toggle-off.
      const on = !!ACTIVE && ACTIVE.has(ns);
      const el = document.createElement("button");
      el.type = "button";
      el.className = "chip" + (on ? " on" : "");
      el.setAttribute("aria-pressed", String(on));
      el.style.setProperty("--chip", nsColor(ns));
      const sw = document.createElement("span"); sw.className = "sw";
      const lb = document.createElement("span"); lb.className = "lbl"; lb.textContent = ns;
      el.append(sw, lb);
      el.title = L.chipSolo(ns);
      el.onclick = () => {
        // Click to show ONLY this context; click it again when isolated to show all.
        const soloEste = ACTIVE && ACTIVE.size === 1 && ACTIVE.has(ns);
        ACTIVE = soloEste ? null : new Set([ns]);
        syncAll(todos); renderChips(); repaint();
      };
      cont.appendChild(el);
    }
  }

  // The "all contexts" checkbox reflects whether all are visible and never leaves the
  // screen empty. Checking shows all; clearing isolates ONE (the first), never none.
  function syncAll(todos) {
    const chk = $("all");
    if (chk) chk.checked = (ACTIVE === null);
  }

  // --- header / counter -----------------------------------------------------
  // What is on screen, in words. The host sends a fixed "all contexts" string as
  // SCOPE, which is what the panel used to print — even after it had opened filtered
  // to this project's context. The truth is in ACTIVE, so the label is built from it.
  function scopeLabel() {
    if (!ACTIVE) return SCOPE || L.todosContextos;
    const names = [...ACTIVE];
    return names.length === 1 ? names[0] : L.contextos(names.length);
  }
  function renderHeader(n) {
    const total = (HITS !== null ? HITS : MEM).length;
    const sc = $("scope");
    sc.textContent = "";
    const where = document.createElement("span");
    where.className = ACTIVE ? "scope-ns" : "";
    where.textContent = scopeLabel();
    sc.appendChild(where);
    sc.title = scopeLabel();
    if (HITS !== null) {
      // Cost of the payload that would cross to the agent over MCP. An honest estimate
      // (~4 chars/token), labeled approximate because Claude's exact tokenizer is private.
      const tok = Math.max(0, Math.round(JSON.stringify(HITS).length / 4));
      const sel = $("mode").selectedOptions[0];
      sc.appendChild(document.createTextNode(" · " + (sel ? sel.textContent : $("mode").value)));
      const tk = document.createElement("span");
      tk.className = "toktag"; tk.textContent = " · " + L.tokRecall(tok); tk.title = L.tokRecallTit;
      sc.appendChild(tk);
    }
    $("count").textContent = n === total ? L.recuerdos(total) : L.deTotal(n, total);
  }

  // --- repaint the active view ---------------------------------------------
  // [headline, hint]. The panel used to print the hint twice: once inside the
  // headline ("Nothing to show. Try clearing…") and again in the static second line.
  function emptyMessage() {
    const m = $("mode").value;
    if (m !== "text" && HITS === null) {
      const sel = $("mode").selectedOptions[0];
      return [L.escribeConsulta(sel ? sel.textContent : m), ""];
    }
    if (HITS !== null) return [L.vacio, L.noEncontro];
    if (!MEM.length) return [L.sinNada, L.sinNadaHint];
    return [L.vacio, L.vacioHint];
  }

  // Facts and Ideas arrive from every context (--all-namespaces) and follow the same
  // context filter as the list: kept here and re-rendered whenever ACTIVE changes.
  // They used to show every context's even after the list opened on this project.
  let FACTS_DATA = null, IDEAS_DATA = null, PRED_DATA = null;
  const inScope = (ctx) => !ACTIVE || !ctx || ACTIVE.has(ctx);

  function repaint() {
    if (FACTS_DATA) renderFacts(FACTS_DATA);
    if (IDEAS_DATA) renderIdeas(IDEAS_DATA);
    if (PRED_DATA) renderPredictions(PRED_DATA);
    if (REQUEST_VIEW[VIEW]) return;   // Status/tokens/log are not rendered from here.
    let items = visibleMemories();
    if (VIEW === "list") items = listMemories(items);
    const vacio = items.length === 0;
    $("empty").classList.toggle("hidden", !vacio);
    if (vacio) {
      const [head, hint] = emptyMessage();
      const ps = $("empty").querySelectorAll("p");
      ps[0].textContent = head; ps[1].textContent = hint;
      ps[1].classList.toggle("hidden", !hint);
    }
    $("error").classList.add("hidden");
    renderHeader(items.length);
    if (VIEW === "list") renderList(items);
    else if (VIEW === "graph") renderGraph(items);
    else if (VIEW === "timeline") renderTimeline(items);
    else if (VIEW === "axes") renderAxes(items);
    else if (VIEW === "status") { /* Requested separately; see activateView. */ }
  }

  // ==========================================================================
  // LIST
  // ==========================================================================
  // A metric cell: the FULL word on top, the value below, the meaning in the title.
  // "imp 0.90 · fiab 0.95" told nobody what they were looking at.
  function metric(label, tip, v) {
    if (typeof v !== "number" || !isFinite(v)) return "";
    const pct = Math.max(0, Math.min(1, v)) * 100;
    return `<div class="metric" title="${esc(tip)}"><span class="ml">${label}</span>`
      + `<span class="mv">${v.toFixed(2)}</span><span class="bar"><i style="width:${pct.toFixed(0)}%"></i></span></div>`;
  }
  const metricText = (label, tip, v) =>
    `<div class="metric" title="${esc(tip)}"><span class="ml">${label}</span><span class="mv">${v}</span></div>`;

  // Kind in the reader's language. Own keys only: a kind named "constructor" would
  // otherwise print Object's constructor function.
  const kindLabel = (k) => (own(L.kindLbl, k) ? L.kindLbl[k] : String(k || "?"));
  const flagBadge = (text, tip, warn) =>
    `<span class="badge flag${warn ? " warn" : ""}" title="${esc(tip)}">${text}</span>`;
  const actBtn = (act, ico, tip, extra) =>
    `<button type="button" class="icon-btn${extra ? " " + extra : ""}" data-act="${act}" `
    + `title="${esc(tip)}" aria-label="${esc(tip)}">${icon(ico)}</button>`;

  function card(m) {
    const el = document.createElement("div");
    el.className = "card" + (m.dormant ? " dormant" : "") + (m.superseded ? " superseded" : "");
    el.style.setProperty("--accent", nsColor(m.namespace));
    const flags = (m.dormant ? flagBadge(L.fLatente, L.fLatenteTit) : "")
      + (m.consolidated ? flagBadge(L.fConsol, L.fConsolTit) : "")
      + (m.superseded ? flagBadge(L.fReempl, L.fReemplTit) : "")
      + (soonDormant(m) ? flagBadge(L.fPronto, L.fProntoTit, true) : "");
    const ns = m.namespace ? `<span class="ns" style="color:${nsColor(m.namespace)}" title="${esc(m.namespace)}">${esc(m.namespace)}</span>` : "";
    const comp = m.score_components || {};
    const compTitle = Object.keys(comp).length
      ? L.scoreTit + " — " + Object.entries(comp).map(([k, v]) => `${k}: ${(+v).toFixed(2)}`).join(" · ")
      : L.scoreTit;
    const score = (m.score != null)
      ? `<span class="badge" title="${esc(compTitle)}">${L.relevancia} ${(+m.score).toFixed(2)}</span>` : "";
    const route = (m.recall_mode && Number.isInteger(m.visited))
      ? `<span class="badge" title="${esc(L.nodosVisitados(m.visited))}">`
        + `${esc(m.recall_mode)} · ${m.visited}</span>`
      : "";
    const metrics = [metric(L.mImpL, L.mImpTit, m.importance), metric(L.mFiabL, L.mFiabTit, m.confidence),
      metric(L.mFuerzaL, L.mFuerzaTit, m.strength),
      (m.access_count != null ? metricText(L.mUsosL, L.mUsosTit, esc(m.access_count)) : ""),
      (m.last_access != null ? metricText(L.mVistoL, L.mVistoTit, fecha(m.last_access)) : "")]
      .filter(Boolean).join("");
    el.innerHTML =
      // Labels wrap inside .meta; the actions keep the top-right corner instead of
      // dropping to a row of their own when a card carries one badge too many.
      `<div class="head"><span class="meta"><span class="id">#${m.id}</span>`
      + `<span class="badge">${esc(kindLabel(m.kind))}</span>${ns}${flags}${score}${route}</span>`
      + `<span class="actions">`
      + actBtn("muse", "bulb", L.actMuse)
      + actBtn("move", "move", L.actMove)
      + (m.dormant ? actBtn("wake", "sun", L.actWake) : actBtn("forget", "moon", L.actForget))
      + actBtn("purge", "trash", L.actPurge, "danger")
      + `</span></div>`
      + `<div class="text">${esc(m.text || "")}</div>`
      + (metrics ? `<div class="metrics">${metrics}</div>` : "");
    el.querySelectorAll("button[data-act]").forEach((b) => {
      b.onclick = () => accion(b.dataset.act, m);
    });
    return el;
  }

  function accion(act, m) {
    if (act === "muse") {
      $("mode").value = "muse"; $("q").value = m.text.slice(0, 60);
      runAgentSearch();
    } else if (act === "move") {
      vscode.postMessage({ type: "reclassify", id: m.id, namespace: m.namespace });
    } else {
      vscode.postMessage({ type: "mutate", id: m.id, namespace: m.namespace, action: act });
    }
  }

  function renderList(items) {
    // While BROWSING (not in recall results), hide atoms: an isolated fragment such as
    // "', queryable by role." is not a memory. Show its coherent SOURCE instead. The atom
    // remains available for precise recall and appears on the Map (green edge). Apply the
    // chosen SORT too; recall relevance remains untouched.
    const c = $("view-list");
    c.innerHTML = "";
    const frag = document.createDocumentFragment();
    for (const m of items) frag.appendChild(card(m));
    c.appendChild(frag);
  }

  // ==========================================================================
  // MAP (force-directed graph on canvas)
  // ==========================================================================
  let G = null;             // Graph state: positioned nodes, camera, and animation.
  const GPOS = new Map();   // id -> {x,y}, PERSISTENT across refreshes (no reshuffling).

  const nodeSignature = (items) => items.map((m) => m.id).sort((a, b) => a - b).join(",");

  // Atoms are type='atom' edge targets (src=source, dst=atom). Color them separately.
  const atomsFrom = (aristas) => new Set(aristas.filter((e) => e.type === "atom").map((e) => e.dst));

  // A node's N-hop neighborhood (BFS over visible edges in both directions).
  // This is essential for legibility: a neighborhood of a 222-node graph is readable;
  // the entire graph is not.
  function neighborhoodIds(focoId, items, hops) {
    const idset = new Set(items.map((m) => m.id));
    if (!idset.has(focoId)) return idset;   // The focus is gone: do not filter.
    const ady = new Map();
    const une = (a, b) => { if (!ady.has(a)) ady.set(a, []); ady.get(a).push(b); };
    for (const e of EDGES) {
      if (!idset.has(e.src) || !idset.has(e.dst)) continue;
      une(e.src, e.dst); une(e.dst, e.src);
    }
    const vistos = new Set([focoId]);
    let frente = [focoId];
    for (let h = 0; h < hops; h++) {
      const sig = [];
      for (const id of frente) for (const v of (ady.get(id) || [])) {
        if (!vistos.has(v)) { vistos.add(v); sig.push(v); }
      }
      frente = sig;
    }
    return vistos;
  }

  // Most-connected node, used to start a neighborhood before the user selects one.
  function hubNode(items) {
    const grado = new Map();
    const idset = new Set(items.map((m) => m.id));
    for (const e of EDGES) {
      if (!idset.has(e.src) || !idset.has(e.dst)) continue;
      grado.set(e.src, (grado.get(e.src) || 0) + 1);
      grado.set(e.dst, (grado.get(e.dst) || 0) + 1);
    }
    let mejor = null, max = -1;
    for (const [id, g] of grado) if (g > max) { max = g; mejor = id; }
    return mejor != null ? mejor : (items[0] && items[0].id);
  }

  function renderGraph(items) {
    const canvas = $("graph-canvas");
    // NEIGHBORHOOD MODE: reduce the full tangle to one readable neighborhood.
    if (NBHD) {
      if (MAP_FOCUS == null || !items.some((m) => m.id === MAP_FOCUS)) MAP_FOCUS = hubNode(items);
      if (MAP_FOCUS != null) {
        const barrio = neighborhoodIds(MAP_FOCUS, items, HOPS);
        items = items.filter((m) => barrio.has(m.id));
      }
    }
    const vis = new Set(items.map((m) => m.id));
    const aristas = EDGES.filter((e) => vis.has(e.src) && vis.has(e.dst));
    const sig = nodeSignature(items);

    // SAME node set (the typical auto-refresh): do NOT reseed or resimulate—that made
    // the map jump. Refresh data and redraw only.
    if (G && G.sig === sig) {
      const byId = new Map(items.map((m) => [m.id, m]));
      for (const n of G.nodos) n.m = byId.get(n.id) || n.m;
      G.aristas = aristas; G.atomSet = atomsFrom(aristas);
      renderLegend(items); resizeCanvas(canvas); drawGraph();
      return;
    }

    // NEW set: seed from saved positions. Existing nodes stay where they were; only new
    // ones enter around the circle.
    if (G) cancelAnimationFrame(G.raf);
    const camPrev = G ? { scale: G.scale, ox: G.ox, oy: G.oy, touched: G.camTouched } : null;
    const nodos = items.map((m) => ({ m, id: m.id }));
    const idx = new Map(nodos.map((n, i) => [n.id, i]));
    let nuevos = 0;
    const R = 180;
    nodos.forEach((n, i) => {
      const g = GPOS.get(n.id);
      if (g) { n.x = g.x; n.y = g.y; } else {
        nuevos++;
        const a = (i / Math.max(1, nodos.length)) * Math.PI * 2;
        n.x = Math.cos(a) * R; n.y = Math.sin(a) * R;
      }
      n.vx = 0; n.vy = 0;
    });
    // PROPORTIONAL REHEATING: if nearly everything was already positioned (a refresh
    // with a couple of new nodes), disturb it minimally. Only a fresh layout heats fully.
    // This stops the map from moving continuously while the agent writes in the background.
    const alpha0 = nuevos === 0 ? 0.12 : Math.min(1, 0.3 + nuevos / nodos.length);
    // Auto-fit initially (or while the user has never moved the camera), centering the
    // graph instead of leaving it clustered in a corner.
    const camTouched = camPrev ? camPrev.touched : false;
    G = { canvas, ctx: canvas.getContext("2d"), nodos, idx, aristas, sig,
      atomSet: atomsFrom(aristas),
      scale: (camPrev && camPrev.scale) || 1, ox: (camPrev && camPrev.ox) || 0, oy: (camPrev && camPrev.oy) || 0,
      sel: null, hover: null, drag: null, alpha: alpha0, raf: 0,
      camTouched, fitPending: !camTouched };
    renderLegend(items);
    resizeCanvas(canvas);
    runSimulation(alpha0);
    bindGraphEvents();
  }

  function renderLegend(items) {
    // STATE legend (node colors): include only states that are present to avoid noise.
    // Namespaces remain in the chips above because they are filters.
    const atomSet = G ? G.atomSet : new Set();
    const presentes = [...new Set(items.map((m) => estadoNodo(m, atomSet)))];
    const orden = ["episodic", "semantic", "atom", "superseded", "dormant"];
    const lbl = STATE_LABELS[lang];
    const l = $("graph-legend");
    l.innerHTML = orden.filter((k) => presentes.includes(k)).map((k) =>
      `<div class="k"><span class="dot" style="background:${STATE_COLORS[k]}"></span>${esc(lbl[k])}</div>`).join("")
      + `<div class="k"><span class="ln" style="border-color:var(--vscode-foreground);opacity:.5"></span>${L.leyAsociacion}</div>`
      + `<div class="k"><span class="ln" style="border-color:var(--vscode-textLink-foreground);border-top-style:dashed"></span>${L.leyPuente}</div>`
      + `<div class="k"><span class="ln" style="border-color:${STATE_COLORS.atom}"></span>${L.leyAtomo}</div>`
      + `<div class="lh">${L.mapaAyuda}</div>`;
  }

  // The legend is a toggle: open by default where there is room for it, closed in the
  // side bar, where it used to sit on top of a third of the nodes.
  let LEGEND_OPEN = null;   // null: not decided by the user yet.
  function syncLegend() {
    const open = LEGEND_OPEN === null ? window.innerWidth >= 560 : LEGEND_OPEN;
    $("graph-legend").classList.toggle("hidden", !open);
    $("legend-toggle").setAttribute("aria-pressed", String(open));
  }

  function resizeCanvas(c) {
    const r = c.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    c.width = Math.max(1, r.width * dpr); c.height = Math.max(1, r.height * dpr);
    if (G) { G.ctx.setTransform(dpr, 0, 0, dpr, 0, 0); G.w = r.width; G.h = r.height; }
  }

  function runSimulation(alpha0) {
    if (!G) return;
    cancelAnimationFrame(G.raf);
    if (alpha0 != null) G.alpha = alpha0;
    const paso = () => {
      // Stop outside the map or while its panel is hidden: zero idle CPU usage.
      if (!G || VIEW !== "graph" || document.hidden) { G.raf = 0; return; }
      if (!G.drag) tick();
      G.alpha *= 0.94;   // Cool quickly so the map settles sooner and stops vibrating.
      // On SETTLE: fit once (unless the user moved the camera), then FREEZE.
      if (G.alpha <= 0.03 && !G.drag) {
        if (G.fitPending && !G.camTouched) { G.fitPending = false; fitGraph(); }
        else drawGraph();
        G.raf = 0;                       // Frozen: no more frames until requested.
        return;
      }
      drawGraph();
      G.raf = requestAnimationFrame(paso);
    };
    G.raf = requestAnimationFrame(paso);
  }

  function tick() {
    const N = G.nodos, E = G.aristas, a = G.alpha;
    const K = 6000;   // Repulsion.
    for (let i = 0; i < N.length; i++) {
      let fx = 0, fy = 0;
      const ni = N[i];
      for (let j = 0; j < N.length; j++) {
        if (i === j) continue;
        const nj = N[j];
        let dx = ni.x - nj.x, dy = ni.y - nj.y;
        let d2 = dx * dx + dy * dy;
        if (d2 < 25) { d2 = 25; if (dx === 0 && dy === 0) { dx = Math.random() - 0.5; dy = Math.random() - 0.5; } }
        const f = Math.min(K / d2, 400);   // Cap: overlapping nodes cannot create infinite force.
        const d = Math.sqrt(dx * dx + dy * dy) || 0.01;
        fx += (dx / d) * f; fy += (dy / d) * f;
      }
      // Center gravity grows STRONGER with distance, preventing weakly connected nodes
      // from flying out of view as distant outliers.
      const dist = Math.hypot(ni.x, ni.y);
      const g = 0.03 + (dist > 700 ? (dist - 700) * 0.0004 : 0);
      fx += -ni.x * g; fy += -ni.y * g;
      ni.fx = fx; ni.fy = fy;
    }
    for (const e of E) {                          // One spring per edge.
      const s = N[G.idx.get(e.src)], t = N[G.idx.get(e.dst)];
      if (!s || !t) continue;
      let dx = t.x - s.x, dy = t.y - s.y;
      const d = Math.hypot(dx, dy) || 0.01;
      // k-NN edges are numerous: use longer, looser springs so clusters breathe instead
      // of collapsing into a ball. Meaningful links pull harder and draw nodes together.
      const knn = e.type === "knn";
      const rest = knn ? 130 : 70;
      const f = (d - rest) * (knn ? 0.006 : 0.02) * (0.4 + (e.weight || 0.5));
      const ux = dx / d, uy = dy / d;
      s.fx += ux * f; s.fy += uy * f; t.fx -= ux * f; t.fy -= uy * f;
    }
    for (const n of N) {
      if (n === (G.drag && G.drag.node)) continue;
      let vx = (n.vx + n.fx * a) * 0.85, vy = (n.vy + n.fy * a) * 0.85;
      if (!isFinite(vx)) vx = 0; if (!isFinite(vy)) vy = 0;   // Never let NaN propagate.
      const sp = Math.hypot(vx, vy);                          // Speed limit prevents snapping.
      if (sp > 40) { vx *= 40 / sp; vy *= 40 / sp; }
      n.vx = vx; n.vy = vy;
      n.x += vx; n.y += vy;
      const rad = Math.hypot(n.x, n.y);                       // Hard boundary: keep everything on canvas.
      if (rad > 1600) { n.x *= 1600 / rad; n.y *= 1600 / rad; n.vx = 0; n.vy = 0; }
      GPOS.set(n.id, { x: n.x, y: n.y });   // Preserve the position for the next refresh.
    }
  }

  function toScreen(n) { return { x: G.w / 2 + G.ox + n.x * G.scale, y: G.h / 2 + G.oy + n.y * G.scale }; }

  const radioNodo = (n) => (4 + (n.m.importance || 0.3) * 7) * Math.max(0.6, Math.min(1.6, G.scale));

  function drawGraph() {
    const { ctx, w, h } = G;
    // The focused NODE controls neighbor highlighting; hover takes priority over selection.
    const foco = G.hover || G.sel;
    ctx.clearRect(0, 0, w, h);
    // Edges.
    for (const e of G.aristas) {
      const s = G.nodos[G.idx.get(e.src)], t = G.nodos[G.idx.get(e.dst)];
      if (!s || !t) continue;
      const a = toScreen(s), b = toScreen(t);
      const puente = e.status === "proposed" || e.type === "bridge" || e.type === "dream";
      const knn = e.type === "knn";   // Navigation structure: thin and subtle.
      const atomo = e.type === "atom"; // Atom → source text: draw clearly.
      ctx.beginPath(); ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = puente ? getVar("--vscode-textLink-foreground")
        : atomo ? (isLight() ? "rgba(47,138,76,.7)" : "rgba(120,190,140,.6)")
          : (knn ? (isLight() ? "rgba(90,90,90,.16)" : "rgba(140,140,140,.13)")
            : (isLight() ? "rgba(90,90,90,.45)" : "rgba(140,140,140,.45)"));
      ctx.lineWidth = puente ? 1.2 : atomo ? 1.5 : (knn ? 0.5 : Math.min(2.5, 0.5 + (e.weight || 0.5) * 1.5));
      if (puente) ctx.setLineDash([4, 4]); else ctx.setLineDash([]);
      const resaltar = foco && (e.src === foco || e.dst === foco);
      ctx.globalAlpha = foco && !resaltar ? 0.12 : 1;
      ctx.stroke(); ctx.globalAlpha = 1;
    }
    ctx.setLineDash([]);
    // Nodes: circles with a soft state-colored GLOW for a constellation appearance.
    // LABELS: only the focused node and its direct neighbors. As in Obsidian, text
    // appears on hover rather than all at once—222 simultaneous labels were illegible.
    const etiquetar = [];
    for (const n of G.nodos) {
      const p = toScreen(n);
      const r = radioNodo(n);
      const enFoco = foco && (foco === n.id || areNeighbors(foco, n.id));
      const atenua = foco && !enFoco;
      const col = STATE_COLORS[estadoNodo(n.m, G.atomSet)];
      ctx.globalAlpha = atenua ? 0.18 : 1;
      ctx.shadowColor = col;
      // A glow reads as light on dark; on white it only smudges the node.
      ctx.shadowBlur = isLight() ? (enFoco ? 6 : 0)
        : (enFoco ? 16 : 7) * Math.max(0.6, Math.min(1.4, G.scale));
      ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2);
      ctx.fillStyle = col;
      ctx.fill();
      ctx.shadowBlur = 0;
      if (n.id === foco) { ctx.lineWidth = 2; ctx.strokeStyle = getVar("--vscode-focusBorder"); ctx.stroke(); }
      ctx.globalAlpha = 1;
      if (enFoco) etiquetar.push({ n, p, r, principal: n.id === foco });
    }
    // Draw labels above everything, with a halo that remains readable in any theme.
    if (etiquetar.length) {
      ctx.font = "11px " + (getVar("--vscode-font-family") || "sans-serif");
      ctx.textBaseline = "middle";
      for (const { n, p, r } of etiquetar) {
        const txt = (n.m.text || "").replace(/\s+/g, " ").trim().slice(0, 26)
          + ((n.m.text || "").length > 26 ? "…" : "");
        if (!txt) continue;
        const x = p.x + r + 4, y = p.y;
        ctx.lineWidth = 3; ctx.strokeStyle = getVar("--vscode-editor-background");
        ctx.globalAlpha = 0.9; ctx.strokeText(txt, x, y); ctx.globalAlpha = 1;
        ctx.fillStyle = getVar("--vscode-foreground");
        ctx.fillText(txt, x, y);
      }
    }
  }

  // Fit the BULK of nodes on canvas. Use the 5th–95th percentiles instead of min/max so
  // one distant outlier does not shrink the entire map to a point.
  function fitGraph() {
    if (!G || !G.nodos.length) return;
    const xs = G.nodos.map((n) => n.x).filter(isFinite).sort((a, b) => a - b);
    const ys = G.nodos.map((n) => n.y).filter(isFinite).sort((a, b) => a - b);
    if (!xs.length || !ys.length) { G.scale = 1; G.ox = 0; G.oy = 0; drawGraph(); return; }
    const q = (arr, p) => arr[Math.min(arr.length - 1, Math.max(0, Math.floor(p * (arr.length - 1))))];
    const minX = q(xs, 0.05), maxX = q(xs, 0.95), minY = q(ys, 0.05), maxY = q(ys, 0.95);
    const bw = Math.max(1, maxX - minX), bh = Math.max(1, maxY - minY);
    const pad = 60;
    let scale = Math.min((G.w - pad * 2) / bw, (G.h - pad * 2) / bh);
    if (!isFinite(scale) || scale <= 0) scale = 1;
    G.scale = Math.max(0.2, Math.min(2.5, scale));
    G.ox = -((minX + maxX) / 2) * G.scale;
    G.oy = -((minY + maxY) / 2) * G.scale;
    if (!isFinite(G.ox)) G.ox = 0;
    if (!isFinite(G.oy)) G.oy = 0;
    drawGraph();
  }

  function areNeighbors(a, b) {
    return G.aristas.some((e) => (e.src === a && e.dst === b) || (e.src === b && e.dst === a));
  }

  function getVar(name) {
    return getComputedStyle(document.body).getPropertyValue(name).trim() || "#8ab4f8";
  }

  function nodeAt(mx, my) {
    for (let i = G.nodos.length - 1; i >= 0; i--) {
      const p = toScreen(G.nodos[i]);
      const r = (4 + (G.nodos[i].m.importance || 0.3) * 7) * Math.max(0.6, Math.min(1.6, G.scale)) + 3;
      if ((mx - p.x) ** 2 + (my - p.y) ** 2 <= r * r) return G.nodos[i];
    }
    return null;
  }

  function bindGraphEvents() {
    const c = G.canvas;
    c.onpointerdown = (e) => {
      const rect = c.getBoundingClientRect();
      const mx = e.clientX - rect.left, my = e.clientY - rect.top;
      const n = nodeAt(mx, my);
      if (n) {
        G.sel = n.id; renderDetail(n.m);
        // In neighborhood mode, clicking a node recenters the neighborhood on it.
        if (NBHD) { MAP_FOCUS = n.id; renderGraph(visibleMemories()); return; }
        G.drag = { node: n, dx: 0, dy: 0 };
        runSimulation();
      } else { G.drag = { pan: true, sx: mx - G.ox, sy: my - G.oy }; G.sel = null; $("graph-detail").classList.add("hidden"); }
      c.setPointerCapture(e.pointerId);
    };
    c.onpointermove = (e) => {
      const rect = c.getBoundingClientRect();
      const mx = e.clientX - rect.left, my = e.clientY - rect.top;
      if (G.drag) {
        if (G.drag.pan) { G.camTouched = true; G.ox = mx - G.drag.sx; G.oy = my - G.drag.sy; drawGraph(); }
        else { const n = G.drag.node; n.x = (mx - G.w / 2 - G.ox) / G.scale; n.y = (my - G.h / 2 - G.oy) / G.scale; n.vx = n.vy = 0; GPOS.set(n.id, { x: n.x, y: n.y }); drawGraph(); }
        return;
      }
      // HOVER without dragging: highlight the node and its neighbors; dim the rest.
      const n = nodeAt(mx, my);
      const id = n ? n.id : null;
      c.style.cursor = n ? "pointer" : "default";
      if (id !== G.hover) { G.hover = id; if (!G.raf || G.alpha <= 0.02) drawGraph(); }
    };
    c.onpointerleave = () => { if (G.hover) { G.hover = null; drawGraph(); } };
    c.onpointerup = () => { const drag = G.drag; G.drag = null; runSimulation(drag && !drag.pan ? 0.15 : null); };
    c.ondblclick = (e) => {
      const rect = c.getBoundingClientRect();
      if (!nodeAt(e.clientX - rect.left, e.clientY - rect.top)) fitGraph();
    };
    c.onwheel = (e) => {
      e.preventDefault();
      G.camTouched = true;
      const f = e.deltaY < 0 ? 1.1 : 0.9;
      G.scale = Math.max(0.2, Math.min(4, G.scale * f));
      drawGraph();
    };
  }

  function renderDetail(m) {
    const d = $("graph-detail");
    d.classList.remove("hidden");
    // Labelled buttons here (there is room): icon + word, the destructive one last.
    const b = (act, ico, text, tip, extra) =>
      `<button type="button" class="secondary${extra ? " " + extra : ""}" data-act="${act}" title="${esc(tip)}">${icon(ico)}${text}</button>`;
    d.innerHTML = `<div class="head"><span class="id">#${m.id}</span>`
      + `<span class="badge">${esc(kindLabel(m.kind))}</span>`
      + `<span class="ns" style="color:${nsColor(m.namespace)}">${esc(m.namespace)}</span>`
      + `<button type="button" class="icon-btn close" data-close="1" title="${L.cerrar}" aria-label="${L.cerrar}">${icon("close")}</button></div>`
      + `<div class="text">${esc(m.text)}</div>`
      + `<div class="row-actions">`
      + b("muse", "bulb", L.detMuse, L.actMuse)
      + b("move", "move", L.detMove, L.actMove)
      + (m.dormant ? b("wake", "sun", L.detWake, L.actWake) : b("forget", "moon", L.detForget, L.actForget))
      + b("purge", "trash", L.detPurge, L.actPurge, "danger") + `</div>`;
    d.querySelectorAll("button[data-act]").forEach((x) => x.onclick = () => accion(x.dataset.act, m));
    d.querySelector("[data-close]").onclick = () => {
      d.classList.add("hidden");
      if (G) { G.sel = null; drawGraph(); }
    };
  }

  // ==========================================================================
  // TIMELINE
  // ==========================================================================
  function renderTimeline(items) {
    const c = $("view-timeline");
    const orden = [...items].sort((a, b) => (b.last_access || 0) - (a.last_access || 0));
    c.innerHTML = orden.map((m) => {
      const s = Math.max(0, Math.min(1, m.strength || 0));
      const col = nsColor(m.namespace);
      const flag = m.dormant ? `<span class="tl-flag" title="${esc(L.fLatenteTit)}">${L.tlLatente}</span>`
        : (soonDormant(m) ? `<span class="tl-flag warn" title="${esc(L.fProntoTit)}">${L.tlPronto}</span>` : "");
      return `<div class="tl">`
        + `<span class="tl-date" title="${esc(L.mVistoTit)}">${fecha(m.last_access)}</span>`
        + `<span class="tl-bar" title="${esc(L.mFuerzaTit)}: ${s.toFixed(2)}"><span class="tl-fill" style="width:${(s * 100).toFixed(0)}%;background:${col}"></span></span>`
        + `<span class="tl-txt" title="${esc((m.text || "").slice(0, 300))}">#${m.id} ${esc((m.text || "").slice(0, 70))}</span>`
        + `${flag}</div>`;
    }).join("") || "";
  }

  // ==========================================================================
  // AXES (importance × reliability scatter plot)
  // ==========================================================================
  let AX = null;
  function renderAxes(items) {
    const canvas = $("axes-canvas");
    resizeSimpleCanvas(canvas);
    const ctx = canvas.getContext("2d");
    const r = canvas.getBoundingClientRect();
    const pad = 40, W = r.width, H = r.height;
    let note = $("axes-note");
    if (!note) {
      note = document.createElement("div"); note.id = "axes-note"; note.className = "axes-note";
      $("view-axes").appendChild(note);
    }
    note.textContent = L.ejesNota;
    ctx.clearRect(0, 0, W, H);
    const px = (v) => pad + v * (W - pad * 1.5);
    const py = (v) => (H - pad) - v * (H - pad * 2.4);   // room at the top for the note
    // Axes.
    ctx.strokeStyle = "rgba(140,140,140,.5)"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(pad, H - pad); ctx.lineTo(W - pad / 2, H - pad);
    ctx.moveTo(pad, H - pad); ctx.lineTo(pad, pad / 2); ctx.stroke();
    ctx.fillStyle = getVar("--vscode-descriptionForeground"); ctx.font = "12px " + (getVar("--vscode-font-family") || "sans-serif");
    ctx.textAlign = "right"; ctx.fillText(L.axImportancia, W - pad / 2, H - pad + 18); ctx.textAlign = "left";
    ctx.save(); ctx.translate(16, pad + 90); ctx.rotate(-Math.PI / 2);
    ctx.fillText(L.axFiabilidad, 0, 0); ctx.restore();
    // Diagonal guide: important but unreliable runs from top-left to bottom-right.
    AX = { canvas, pts: [] };
    for (const m of items) {
      const x = px(m.importance || 0), y = py(m.confidence || 0);
      const rad = 3 + (m.strength || 0) * 6;
      ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2);
      ctx.fillStyle = nsColor(m.namespace);
      ctx.globalAlpha = m.dormant ? 0.35 : 0.85; ctx.fill(); ctx.globalAlpha = 1;
      AX.pts.push({ x, y, r: rad + 3, m });
    }
    canvas.onpointermove = (e) => {
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left, my = e.clientY - rect.top;
      const hit = AX.pts.find((p) => (mx - p.x) ** 2 + (my - p.y) ** 2 <= p.r * p.r);
      const tip = $("axes-tip");
      if (hit) {
        tip.classList.remove("hidden");
        tip.style.left = Math.min(mx + 12, rect.width - 300) + "px";
        tip.style.top = (my + 12) + "px";
        tip.innerHTML = `#${hit.m.id} <b>${esc(hit.m.namespace)}</b><br>${esc((hit.m.text || "").slice(0, 160))}`
          + `<br><small>${L.mImp} ${(hit.m.importance || 0).toFixed(2)} · ${L.mFiab} ${(hit.m.confidence || 0).toFixed(2)} · ${L.mFuerza} ${(hit.m.strength || 0).toFixed(2)}</small>`;
      } else tip.classList.add("hidden");
    };
    canvas.onpointerleave = () => $("axes-tip").classList.add("hidden");
  }

  function resizeSimpleCanvas(c) {
    const r = c.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    c.width = Math.max(1, r.width * dpr); c.height = Math.max(1, r.height * dpr);
    c.getContext("2d").setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  // ==========================================================================
  // STATUS (health of the CLI, database, MCP server, and log)
  // ==========================================================================
  function bytes(n) {
    if (n == null) return L.guion;
    if (n < 1024) return n + " B";
    if (n < 1048576) return (n / 1024).toFixed(0) + " KB";
    return (n / 1048576).toFixed(1) + " MB";
  }
  const statusLight = (ok) => `<span class="sem ${ok ? "ok" : "no"}">${ok ? "●" : "○"}</span>`;

  function renderStatus(s) {
    const c = $("view-status");
    if (!s) { c.innerHTML = `<p class="hint">${L.consultandoEstado}</p>`; return; }
    const db = s.db || {}, mcp = s.mcp || {}, log = s.log || {}, st = s.stats || {};
    const schemaOk = db.schema === db.schema_expected;
    // ALWAYS reserve the status-light slot, even for rows without a state, so labels
    // align in one column rather than appearing jagged.
    const fila = (label, val, ok) =>
      `<div class="strow"><span class="sem ${ok === undefined ? "none" : ok ? "ok" : "no"}">`
      + `${ok === undefined ? "" : ok ? "●" : "○"}</span>`
      + `<span class="slabel">${label}</span><span class="sval">${val}</span></div>`;
    c.innerHTML =
      `<div class="scard"><h3>${L.hCLI}</h3>`
      + fila(L.sVersion, esc(s.version || "?"), true)
      + fila(L.sPython, esc(s.python || "?"))
      + fila(L.sMemoria, s.paused ? L.sEnPausa : L.sActiva, !s.paused)
      + `</div>`
      + `<div class="scard"><h3>${L.hBD}</h3>`
      + fila(L.sEstado, db.healthy ? L.sSana : L.sConProblemas, !!db.healthy)
      + fila(L.sIntegridad, esc(db.integrity || "?"), db.integrity === "ok")
      + fila(L.sEsquema, L.sEsperada(db.schema, db.schema_expected), schemaOk)
      + fila(L.sEscribible, db.writable ? L.sSi : L.sNo, !!db.writable)
      + fila(L.sTamano, bytes(db.size))
      + fila(L.sRuta, `<code>${esc(db.path || "?")}</code>`)
      + `<div class="btnrow"><button type="button" class="secondary" data-cmd="backup" title="${L.backupHint}">${icon("save")}${L.backup}</button></div>`
      + `</div>`
      + `<div class="scard"><h3>${L.hMemoria}</h3>`
      + fila(L.sTotal, L.sRecuerdos(st.total ?? "?"))
      + fila(L.sEpisodicos, st.active_episodic ?? L.guion)
      + fila(L.sSemanticos, st.semantic ?? L.guion)
      + fila(L.sLatentes, st.dormant ?? L.guion)
      + fila(L.sArchivados, st.archived ?? L.guion)
      + (st.by_context ? Object.entries(st.by_context).sort((a, b) => b[1] - a[1])
          .map(([ns, n]) => fila(`· ${esc(ns)}`,
            `<span style="color:${nsColor(ns)}">${n}</span>`)).join("") : "")
      + (st.tokens ? fila(L.sTokensTurno, st.tokens.budget_per_turn ?? L.guion) : "")
      + `</div>`
      + `<div class="scard"><h3>${L.hMCP}</h3>`
      + fila(L.sEnMarcha, mcp.running ? L.sMcpSi(mcp.running) : L.sMcpNo, mcp.running > 0)
      + ((mcp.servers || []).map((p) => {
          const fichero = (p.db || "").split(/[\\/]/).pop();
          const ctx = p.namespace ? `${L.sMcpCtx}: ${esc(p.namespace)}` : "";
          const quien = ctx
            ? ctx + (fichero ? ` · ${esc(fichero)}` : "")
            : (fichero ? `${L.sMcpDb}: ${esc(fichero)}` : L.sMcpDesconocida);
          // A stale server needs a restart (primary); a current one may be closed
          // (secondary). Words, not a 7px ↻/✕ that read as decoration.
          const cerrar = `<button type="button" class="${p.stale ? "" : "secondary"} kill" data-cmd="kill" data-pid="${p.pid}" `
            + `title="${p.stale ? L.reiniciarActualizar : L.matarServidor}">`
            + `${p.stale ? L.reiniciar : L.cerrarSrv}</button>`;
          const aviso = p.stale
            ? ` <span class="sbadge-old" title="${L.sMcpViejoAviso}">${L.sMcpViejo(esc(p.version || ""))}</span>`
            : "";
          return `<div class="srv"><span class="who">${quien}${aviso}</span>`
            + `<span class="when">${L.sDesde(p.started_at ? fecha(p.started_at) : "?")} · pid ${p.pid}</span>${cerrar}</div>`;
        }).join(""))
      + `</div>`
      + `<div class="scard"><h3>${L.hRegistro}</h3>`
      + fila(L.sActivo, log.enabled ? L.sSi : L.sLogNo, !!log.enabled)
      + (log.last_activity ? fila(L.sUltima, fecha(log.last_activity)) : "")
      + (log.path ? fila(L.sRuta, `<code>${esc(log.path)}</code>`) : "")
      + (log.path ? `<div class="btnrow"><button type="button" class="secondary" data-cmd="open-log" data-path="${esc(log.path)}">${icon("file")}${L.abrirLog}</button></div>` : "")
      + `</div>`
      + `<p class="hint">${L.estadoHint}</p>`
      + `<div class="btnrow"><button type="button" class="secondary" data-cmd="refresh-status">${icon("refresh")}${L.refrescar}</button></div>`;
    c.querySelectorAll("button[data-cmd]").forEach((b) => {
      b.onclick = () => {
        if (b.dataset.cmd === "backup") vscode.postMessage({ type: "backup" });
        else if (b.dataset.cmd === "open-log")
          vscode.postMessage({ type: "open-log", path: b.dataset.path || "" });
        else if (b.dataset.cmd === "refresh-status") {
          renderStatus(null);                 // "Checking…"
          vscode.postMessage({ type: "status-request" });
        }
        else if (b.dataset.cmd === "kill")
          vscode.postMessage({ type: "kill-server", pid: Number(b.dataset.pid) });
      };
    });
  }

  // ==========================================================================
  // TOKENS (making the project's bill visible)
  // ==========================================================================
  function renderTokens(d) {
    const c = $("view-tokens");
    if (!d) { c.innerHTML = `<p class="hint">${L.calculandoFactura}</p>`; return; }
    const s = d.summary || {}, serie = d.series || [];
    // 0 means NO limit in the hook. `|| 350` displayed it as the default, so a
    // memory injecting without a brake looked capped.
    const sinLimite = s.hook_budget === 0;
    const media = s.avg_per_injection || 0, presup = s.hook_budget || 350;
    const usoPct = Math.min(100, Math.round((media / presup) * 100));
    const ult = serie.slice(-48);
    const maxTok = Math.max(1, ...ult.map((x) => x.tok));
    // Mini-chart: the latest ~48 injections as bars. Hover reads the value above via
    // data-* attributes; writing a value on every bar would be illegible.
    const barras = ult.map((x, i) => {
      const h = Math.round((x.tok / maxTok) * 100);
      const over = x.tok > presup;
      return `<span class="tbar" data-i="${i}" style="height:${Math.max(3, h)}%;`
        + `background:${over ? "var(--vscode-charts-red, #e06c75)" : "var(--vscode-textLink-foreground)"}"></span>`;
    }).join("");
    c.innerHTML =
      `<div class="hero">`
      + `<div class="hnum"><span class="hbig">${s.total ?? 0}</span><span class="hlbl">${L.tGastados}</span></div>`
      + `<div class="hnum good"><span class="hbig">${s.saved_by_budget ?? 0}</span><span class="hlbl">${L.tAhorrados}</span></div>`
      + `<div class="hnum"><span class="hbig">${s.injections ?? 0}</span><span class="hlbl">${L.tInyecciones}</span></div>`
      + `<div class="hnum"><span class="hbig">${s.today ?? 0}</span><span class="hlbl">${L.tHoy}</span></div>`
      + `</div>`
      + `<div class="scard"><h3>${L.tMediaVs}</h3>`
      + `<div class="gauge"><span class="gfill" style="width:${usoPct}%"></span>`
      + `</div>`
      + `<div class="strow"><span></span><span class="slabel">${L.tMedia}</span><span class="sval">${media} ${L.tTok}</span></div>`
      + `<div class="strow"><span></span><span class="slabel">${L.tPresupHook}</span><span class="sval budget-row">`
      + `<span class="stepper"><button type="button" class="secondary" data-budget="-50" title="${L.bajar}" aria-label="${L.bajar}">−</button>`
      + `<b>${sinLimite ? L.tSinLimite : presup}</b>`
      + `<button type="button" class="secondary" data-budget="50" title="${L.subir}" aria-label="${L.subir}">+</button></span>`
      + `<span class="unit">${L.tTokTurno}</span>`
      + `<button type="button" class="secondary" data-budget="reset" title="${L.resetTit}">${L.tReset}</button></span></div>`
      + `<div class="strow"><span></span><span class="slabel">${L.tPresupId}</span><span class="sval">${s.identity_budget ?? L.guion} ${L.tTok}</span></div>`
      + `</div>`
      + (serie.length
          ? `<div class="scard"><h3>${L.tHistoria(serie.length)}</h3>`
            + `<div id="tok-readout" class="tok-readout">&nbsp;</div>`
            + `<div class="chart">${barras}</div></div>`
          : "")
      + `<p class="hint">${L.tEstimacion(esc(s.method || ""))}</p>`;
    // Read each bar's value on hover through container-level event delegation.
    const chart = c.querySelector(".chart"), ro = $("tok-readout");
    if (chart && ro) {
      chart.addEventListener("pointermove", (e) => {
        const b = e.target.closest(".tbar");
        if (!b) { ro.innerHTML = "&nbsp;"; return; }
        const x = ult[+b.dataset.i]; if (!x) return;
        ro.textContent = `${x.tok} ${L.tTok} · ${x.label || ""} · ${x.ts}`;
      });
      chart.addEventListener("pointerleave", () => { ro.innerHTML = "&nbsp;"; });
    }
    c.querySelectorAll("button[data-budget]").forEach((b) => {
      b.onclick = () => {
        const op = b.dataset.budget;
        if (op === "reset") vscode.postMessage({ type: "set-budget", reset: true });
        // Floor at 50: reaching 0 from the stepper would silently mean "no limit".
        else vscode.postMessage({ type: "set-budget", value: Math.max(50, presup + Number(op)) });
      };
    });
  }

  // ==========================================================================
  // LOG (live, color-coded decision log)
  // ==========================================================================
  // The theme's own chart colors: they exist in every theme, light and dark included.
  const C = (name, fb) => `var(--vscode-charts-${name}, ${fb})`;
  const LOG_COL = {
    recall: C("blue", "#4aa3df"), remember: C("green", "#7ec36b"), update: C("green", "#7ec36b"),
    sleep: C("purple", "#c48ae0"), dream: C("orange", "#d08770"), forget: C("yellow", "#e0a33f"),
    purge: C("red", "#e06c75"), unlearn: C("red", "#e06c75"), tokens: C("blue", "#56b6c2"),
    assist: "var(--vscode-descriptionForeground)", learn: C("green", "#7ec36b"), ERROR: C("red", "#e06c75"),
  };
  function renderLog(d) {
    const c = $("view-log");
    if (!d) { c.innerHTML = `<p class="hint">${L.leyendoRegistro}</p>`; return; }
    const ent = (d.entries || []).slice().reverse();   // Newest first.
    if (!ent.length) {
      c.innerHTML = `<p class="hint">${L.registroVacio}</p>`;
      return;
    }
    c.innerHTML = ent.map((e) => {
      // Own keys only: "constructor" would otherwise inherit Object's.
      const col = (Object.hasOwn(LOG_COL, e.action) && LOG_COL[e.action])
        || "var(--vscode-descriptionForeground)";
      const hora = (e.ts || "").slice(11);
      return `<div class="lrow"><span class="ltime">${esc(hora)}</span>`
        + `<span class="lact" style="color:${col};border-color:${col}">${esc(e.action || "?")}</span>`
        + `<span class="lmsg">${esc(e.message || "")}</span></div>`;
    }).join("");
  }

  // ==========================================================================
  // IDEAS (bridges proposed by dreaming: hypotheses, not evidence)
  // ==========================================================================
  function renderIdeasDiagnostic(diag) {
    if (!diag) return "";
    const ctxs = diag.contexts || null;
    if (ctxs) {
      const rows = Object.entries(ctxs).map(([ns, x]) => {
        const r = L.ideasRazones[x.reason] || x.reason || "-";
        return `<div class="strow"><span></span><span class="slabel"><code>${esc(ns)}</code></span>`
          + `<span class="sval">${esc(r)} · ${x.memories || 0} mem · ${x.links || 0} links · ${x.open_wedges || 0} wedges</span></div>`;
      }).join("");
      return `<div class="scard"><h3>${L.ideasDiag}</h3>${rows}</div>`;
    }
    const r = L.ideasRazones[diag.reason] || diag.reason || "-";
    return `<div class="scard"><h3>${L.ideasDiag}</h3>`
      + `<div class="strow"><span></span><span class="slabel">${esc(r)}</span>`
      + `<span class="sval">${diag.memories || 0} mem · ${diag.links || 0} links · ${diag.open_wedges || 0} wedges · ${diag.scored || 0} scored</span></div></div>`;
  }
  function renderIdeas(d) {
    const c = $("view-ideas");
    if (!d) { c.innerHTML = `<p class="hint">${L.ideasCargando}</p>`; return; }
    IDEAS_DATA = d;
    const br = (d.bridges || []).filter((b) => inScope(b.context));
    if (!br.length) { c.innerHTML = `<p class="hint">${L.ideasVacio}</p>`; return; }
    // Consolidated memories can be multi-line bulleted summaries ("[grouped x2]\n· …");
    // sliced raw they read as a garbled mid-sentence fragment, not an idea. Collapse
    // whitespace first, THEN cut, and say plainly when something was cut.
    const corta = (s, max) => {
      const flat = (s || "").replace(/\s+/g, " ").trim();
      return esc(flat.length > max ? flat.slice(0, max - 1) + "…" : flat);
    };
    c.innerHTML = `<p class="intro">${L.ideasIntro}</p>` + br.map((b) =>
      `<div class="idea">`
      // corta() already escapes: escaping the sentence again showed "didn&#39;t".
      + `<div class="idea-h">${L.ideasHipotesis(corta(b.a, 70), corta(b.b, 70), corta(b.via, 70))}</div>`
      + `<div class="idea-pair">`
      + `<span class="idea-node">#${b.a_id} ${corta(b.a, 220)}</span>`
      + `<span class="idea-node">#${b.b_id} ${corta(b.b, 220)}</span></div>`
      + `<div class="idea-via"><small>${L.ideasVia}: «${corta(b.via, 90)}» · `
      + `${L.ideasSim} ${(+b.similarity || 0).toFixed(2)}</small></div>`
      + `</div>`).join("");
  }

  // ==========================================================================
  // FACTS (role records: making the VSA differentiator visible)
  // ==========================================================================
  const _ROLES = ["subject", "predicate", "object", "time", "source"];
  function renderFacts(d) {
    const c = $("view-facts");
    if (!d) { c.innerHTML = `<p class="hint">${L.factsCargando}</p>`; return; }
    FACTS_DATA = d;
    // A fact without `fields` (a hand-edited or half-imported row) used to throw
    // here and leave the whole view stuck on "Reading facts…".
    const fs = (Array.isArray(d.facts) ? d.facts : [])
      .filter((f) => f && typeof f === "object")
      .map((f) => (f.fields && typeof f.fields === "object" ? f : { ...f, fields: {} }))
      .filter((f) => inScope(f.context));
    if (!fs.length) { c.innerHTML = `<p class="hint">${L.factsVacio}</p>`; return; }
    const chip = (f) => {
      const s = f.fields.subject, p = f.fields.predicate, o = f.fields.object;
      return (s ? `<b>${esc(s)}</b> ` : "") + (p ? `<i>${esc(p)}</i> ` : "")
        + (o ? `<b>${esc(o)}</b>` : "");
    };
    c.innerHTML = `<p class="intro">${L.factsIntro}</p>` + fs.map((f) => {
      const extra = _ROLES.slice(3).filter((r) => f.fields[r])
        .map((r) => `${esc(r)}: ${esc(f.fields[r])}`).join(" · ");
      const estado = f.current ? "" : `<span class="fact-old">${L.factsCerrado}</span>`;
      const ctx = f.context ? `<span class="fact-ctx" style="color:${nsColor(f.context)}">${esc(f.context)}</span>` : "";
      return `<div class="fact${f.current ? "" : " cerrado"}">`
        + `<div class="fact-head"><span class="id">#${f.id}</span>${ctx}${estado}</div>`
        + `<div class="fact-triple">${chip(f)}</div>`
        + (extra ? `<div class="fact-extra"><small>${extra}</small></div>` : "")
        + `</div>`;
    }).join("");
  }

  // ==========================================================================
  // PREDICTIONS (the hypothesis log: expected before, measured after, scored)
  // ==========================================================================
  const pct = (x) => (Number.isFinite(+x) ? Math.round(+x * 100) + "%" : L.guion);
  function renderCalibration(ns, cal, showCtx) {
    const ctx = showCtx ? ` <span class="fact-ctx" style="color:${nsColor(ns)}">${esc(ns)}</span>` : "";
    const rows = [];
    if (cal.resolved) {
      const gap = (+cal.mean_confidence || 0) - (+cal.hit_rate || 0);
      const sesgo = gap > 0.1 ? "over" : gap < -0.1 ? "under" : "ok";
      rows.push(`<div class="pred-sum pred-${sesgo}">${esc(L.predResumen(+cal.resolved || 0,
        pct(cal.hit_rate), pct(cal.mean_confidence)))} <b>(${L.predSesgo[sesgo]})</b></div>`);
      // Stated confidence against the hit rate, bucket by bucket: the gap between
      // the two bars is the miscalibration, which is the thing to read here.
      for (const b of Array.isArray(cal.by_confidence) ? cal.by_confidence : []) {
        const hit = Math.max(0, Math.min(1, +b.hit_rate || 0));
        rows.push(`<div class="pred-bucket"><span class="slabel">${L.predTramo} ${esc(b.range)}</span>`
          + `<span class="pred-bar" title="${pct(hit)} · n=${+b.n || 0}"><span style="width:${(hit * 100).toFixed(0)}%"></span></span>`
          + `<span class="sval">${pct(hit)} <small>n=${+b.n || 0}</small></span></div>`);
      }
      rows.push(`<div class="pred-brier"><small>${L.predBrier}: ${(+cal.brier || 0).toFixed(3)}</small></div>`);
    }
    if (cal.open) {
      const dias = Number.isFinite(+cal.oldest_open_days) ? Math.round(+cal.oldest_open_days) : null;
      rows.push(`<div class="pred-brier"><small>${esc(L.predAbiertas(+cal.open, dias))}</small></div>`);
    }
    return `<div class="scard pred-cal"><h3>${L.tabs.predictions}${ctx}</h3>${rows.join("")}</div>`;
  }
  function renderPredictions(d) {
    const c = $("view-predictions");
    if (!d) { c.innerHTML = `<p class="hint">${L.predCargando}</p>`; return; }
    PRED_DATA = d;
    const ps = (Array.isArray(d.predictions) ? d.predictions : [])
      .filter((p) => p && typeof p === "object" && inScope(p.context));
    if (!ps.length) { c.innerHTML = `<p class="hint">${L.predVacio}</p>`; return; }
    const cals = Object.entries(d.calibration && typeof d.calibration === "object" ? d.calibration : {})
      .filter(([ns, cal]) => cal && typeof cal === "object" && inScope(ns));
    const estados = Object.keys(L.predEstado);
    c.innerHTML = `<p class="intro">${L.predIntro}</p>`
      + cals.map(([ns, cal]) => renderCalibration(ns, cal, cals.length > 1)).join("")
      + ps.map((p) => {
        // Own keys only, so a hostile status cannot pick up an inherited name.
        const st = estados.includes(p.status) ? p.status : "open";
        const ctx = p.context ? `<span class="fact-ctx" style="color:${nsColor(p.context)}">${esc(p.context)}</span>` : "";
        const when = st === "open" ? fecha(p.created) : fecha(p.resolved_at);
        return `<div class="pred pred-${st}">`
          + `<div class="fact-head"><span class="id">#${+p.id || 0}</span>${ctx}`
          + `<span class="pred-st">${L.predEstado[st]}</span>`
          + `<span>${pct(p.confidence)}</span><span>${esc(when)}</span></div>`
          + `<div class="pred-claim">${esc(p.claim || "")}</div>`
          + (p.because ? `<div class="fact-extra"><small>${L.predPorque}: ${esc(p.because)}</small></div>` : "")
          + (p.outcome ? `<div class="pred-out"><small>${L.predPaso}: ${esc(p.outcome)}</small></div>` : "")
          + `</div>`;
      }).join("");
  }

  // ==========================================================================
  // Tabs, search, and messages.
  // ==========================================================================
  const REQUEST_VIEW = {
    status: () => vscode.postMessage({ type: "status-request" }),
    tokens: () => vscode.postMessage({ type: "tokens-request" }),
    log: () => vscode.postMessage({ type: "log-request" }),
    ideas: () => vscode.postMessage({ type: "ideas-request" }),
    facts: () => vscode.postMessage({ type: "facts-request" }),
    predictions: () => vscode.postMessage({ type: "predictions-request" }),
  };
  const EMPTY_PLACEHOLDER = { status: renderStatus, tokens: renderTokens, log: renderLog,
    ideas: renderIdeas, facts: renderFacts, predictions: renderPredictions };

  function activateView(v) {
    VIEW = v;
    closeMenus();
    // The body knows the view so the CSS can hide controls that do nothing there
    // (search on Status, sort on the Map…): a control that does nothing reads as broken.
    document.body.dataset.activeView = v;
    document.querySelectorAll(".tab[data-view]").forEach((t) => {
      const on = t.dataset.view === v;
      t.classList.toggle("active", on);
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
    });
    document.querySelectorAll(".view").forEach((s) => s.classList.toggle("active", s.id === "view-" + v));
    layoutTabs();
    if (v === "graph") syncLegend();
    if (REQUEST_VIEW[v]) {
      $("empty").classList.add("hidden");
      EMPTY_PLACEHOLDER[v](null);   // "Loading…"
      REQUEST_VIEW[v]();
    } else repaint();
  }

  const PLACEHOLDER = {
    text: L.filtrar,
    recall: L.phRecall,
    "recall-auto": L.phRecall,
    "recall-nav": L.phRecall,
    muse: L.phMuse,
  };

  function updateMode(foco) {
    const m = $("mode").value;
    $("q").placeholder = PLACEHOLDER[m] || PLACEHOLDER.text;
    // Say what the chosen mode does, right under the box: "recall nav" alone meant
    // nothing to anyone who had not read the CLI's help.
    const hint = own(L.modeHints, m) ? L.modeHints[m] : "";
    $("mode-hint").textContent = hint;
    $("mode-hint").classList.toggle("hidden", !hint);
    if (foco) $("q").focus();
  }

  // --- popup menus ----------------------------------------------------------
  // One open at a time; closed by Escape, a click elsewhere, or choosing an item.
  let OPEN_MENU = null;
  function closeMenus() {
    if (!OPEN_MENU) return;
    OPEN_MENU.menu.classList.add("hidden");
    OPEN_MENU.button.setAttribute("aria-expanded", "false");
    OPEN_MENU = null;
  }
  function toggleMenu(button, menu) {
    const wasOpen = OPEN_MENU && OPEN_MENU.menu === menu;
    closeMenus();
    if (wasOpen) return;
    menu.classList.remove("hidden");
    button.setAttribute("aria-expanded", "true");
    OPEN_MENU = { button, menu };
    const first = menu.querySelector("button:not(:disabled)");
    if (first) first.focus();
  }
  document.addEventListener("pointerdown", (e) => {
    if (OPEN_MENU && !OPEN_MENU.menu.contains(e.target) && !OPEN_MENU.button.contains(e.target)) closeMenus();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && OPEN_MENU) { const b = OPEN_MENU.button; closeMenus(); b.focus(); return; }
    if (OPEN_MENU && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      const items = [...OPEN_MENU.menu.querySelectorAll("button:not(:disabled)")];
      const i = items.indexOf(document.activeElement);
      const n = items.length;
      if (n) items[(i + (e.key === "ArrowDown" ? 1 : n - 1)) % n].focus();
      e.preventDefault();
    }
  });
  $("more-actions").addEventListener("click", () => toggleMenu($("more-actions"), $("actions-menu")));
  $("actions-menu").addEventListener("click", (e) => { if (e.target.closest("button")) closeMenus(); });

  // --- tabs: priority+ overflow -------------------------------------------------
  // In the side bar (~300px) only two of the nine tabs fit; the other seven sat behind
  // a horizontal scroll with no visible cue, so most users never found Status, Tokens
  // or Facts. Now the tabs that fit are shown in order, the rest go to "More ▾", and
  // the active tab is always one of the visible ones.
  const TAB_W = new Map();   // natural width per view, measured once all are visible
  function layoutTabs() {
    const strip = document.querySelector(".tabstrip");
    const tabs = [...strip.querySelectorAll(".tab[data-view]")];
    const more = $("tab-more");
    if (!TAB_W.size || [...TAB_W.values()].some((w) => !w)) {
      tabs.forEach((t) => t.classList.remove("overflowed"));
      tabs.forEach((t) => TAB_W.set(t.dataset.view, t.getBoundingClientRect().width));
    }
    const nav = $("tabs");
    const cs = getComputedStyle(nav);
    const avail = nav.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    const total = tabs.reduce((a, t) => a + TAB_W.get(t.dataset.view), 0);
    if (!avail || total <= avail) {
      tabs.forEach((t) => t.classList.remove("overflowed"));
      more.classList.add("hidden");
      return;
    }
    more.classList.remove("hidden");
    const room = avail - more.getBoundingClientRect().width - 4;
    const active = tabs.find((t) => t.dataset.view === VIEW) || tabs[0];
    let used = TAB_W.get(active.dataset.view);
    const shown = new Set([active]);
    for (const t of tabs) {
      if (t === active) continue;
      const w = TAB_W.get(t.dataset.view);
      if (used + w > room) break;
      used += w; shown.add(t);
    }
    tabs.forEach((t) => t.classList.toggle("overflowed", !shown.has(t)));
    const menu = $("tab-menu");
    menu.innerHTML = "";
    for (const t of tabs) {
      if (shown.has(t)) continue;
      const b = document.createElement("button");
      b.type = "button"; b.setAttribute("role", "menuitem");
      b.dataset.goto = t.dataset.view;
      b.textContent = t.textContent;
      b.style.gridTemplateColumns = "1fr";
      b.onclick = () => activateView(t.dataset.view);
      menu.appendChild(b);
    }
  }
  $("tab-more").addEventListener("click", () => toggleMenu($("tab-more"), $("tab-menu")));
  if (window.ResizeObserver) new ResizeObserver(() => layoutTabs()).observe($("tabs"));

  // Arrow keys move between tabs, as in any tablist.
  document.querySelector(".tabstrip").addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const views = [...document.querySelectorAll(".tab[data-view]")].map((t) => t.dataset.view);
    const i = views.indexOf(VIEW);
    const next = views[(i + (e.key === "ArrowRight" ? 1 : views.length - 1)) % views.length];
    activateView(next);
    const t = document.querySelector(`.tab[data-view="${next}"]`);
    if (t && !t.classList.contains("overflowed")) t.focus();
    e.preventDefault();
  });

  function runAgentSearch() {
    const q = $("q").value.trim();
    if (!q) { HITS = null; repaint(); return; }   // No seed: repaint displays guidance.
    $("scope").textContent = L.buscandoCon($("mode").value);
    vscode.postMessage({ type: "search", query: q, mode: $("mode").value });
  }

  window.addEventListener("message", (ev) => {
    const msg = ev.data;
    if (msg.type === "project") {
      PROJECT = msg.data || null; renderOptIn(); return;
    }
    if (msg.type === "data") {
      MEM = msg.memories || []; EDGES = msg.edges || []; SCOPE = msg.scope || "";
      HITS = null;
      // Open on THIS project's context, not on the whole shared memory: with many
      // projects in one .db, "everything, newest first" is mostly someone else's.
      // Only when that context actually has memories, so the screen never opens empty.
      const nss = new Set(MEM.map((m) => m.namespace));
      if (FIRST_LOAD) ACTIVE = (msg.home && nss.has(msg.home)) ? new Set([msg.home]) : null;
      else if (ACTIVE && ![...ACTIVE].some((ns) => nss.has(ns))) ACTIVE = null;
      FIRST_LOAD = false;
      syncAll();
      PAUSED = !!msg.paused; renderPause();
      const w = $("weave"); if (w) w.disabled = false;   // Re-enable after weaving.
      renderChips();
      if (relanzarBusqueda) { relanzarBusqueda = false; runAgentSearch(); return; }
      if (REQUEST_VIEW[VIEW]) REQUEST_VIEW[VIEW]();   // Re-request status/tokens/log on every refresh.
      else repaint();
    } else if (msg.type === "search-result") {
      HITS = msg.memories || [];
      repaint();
    } else if (msg.type === "status") {
      renderStatus(msg.data);
    } else if (msg.type === "tokens") {
      renderTokens(msg.data);
    } else if (msg.type === "log") {
      renderLog(msg.data);
    } else if (msg.type === "facts") {
      renderFacts(msg.data);
    } else if (msg.type === "predictions") {
      renderPredictions(msg.data);
    } else if (msg.type === "ideas") {
      renderIdeas(msg.data);
    } else if (msg.type === "activity") {
      pushActivity(msg.entries || []);
    } else if (msg.type === "error") {
      $("error").classList.remove("hidden");
      $("error").textContent = L.errorLeer + msg.message;
    }
  });

  // UI events.
  document.querySelectorAll(".tab[data-view]").forEach((t) => t.onclick = () => activateView(t.dataset.view));
  $("q").addEventListener("input", () => {
    if ($("mode").value === "text") repaint();   // Instant client-side filter.
  });
  $("q").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && $("mode").value !== "text") runAgentSearch();
  });
  $("mode").addEventListener("change", () => {
    HITS = null;
    updateMode(true);   // Change the placeholder and focus the input.
    if ($("mode").value === "text") repaint(); else runAgentSearch();
  });
  $("kind").addEventListener("change", () => repaint());
  $("sort").addEventListener("change", () => { if (VIEW === "list") repaint(); });
  $("map-fit").addEventListener("click", () => {
    if (G) { G.camTouched = false; fitGraph(); }
  });
  $("legend-toggle").addEventListener("click", () => {
    LEGEND_OPEN = $("graph-legend").classList.contains("hidden");
    syncLegend();
  });
  $("hops").disabled = true;   // Only means something in neighborhood mode.
  $("nbhd").addEventListener("change", () => {
    NBHD = $("nbhd").checked;
    $("hops").disabled = !NBHD;
    if (NBHD && MAP_FOCUS == null && G && G.sel) MAP_FOCUS = G.sel;
    if (!NBHD) MAP_FOCUS = null;
    if (VIEW === "graph") renderGraph(visibleMemories());
  });
  $("hops").addEventListener("change", () => {
    HOPS = Number($("hops").value) || 2;
    if (NBHD && VIEW === "graph") renderGraph(visibleMemories());
  });
  // Refresh reloads from disk WITHOUT clearing the search. If an agent search was active,
  // a flag reruns it when data arrives. Clearing the input is a separate explicit action,
  // not what users expect from a refresh button.
  let relanzarBusqueda = false;
  $("refresh").onclick = () => {
    relanzarBusqueda = ($("mode").value !== "text" && !!$("q").value.trim());
    vscode.postMessage({ type: "refresh" });
  };
  $("choose-db").addEventListener("click", () =>
    vscode.postMessage({ type: "choose-db" }));
  $("all").addEventListener("change", () => {
    const todos = [...new Set(MEM.map((m) => m.namespace))].sort();
    // Checking shows all; clearing isolates ONE and never leaves the screen empty.
    ACTIVE = ($("all").checked || !todos.length) ? null : new Set([todos[0]]);
    renderChips(); repaint();
  });
  $("pause").addEventListener("click", () =>
    vscode.postMessage({ type: "setPaused", value: !PAUSED }));
  $("optin-enable").addEventListener("click", () =>
    vscode.postMessage({ type: "setProjectEnabled",
                         value: !(PROJECT && PROJECT.enabled_here) }));
  $("issue").addEventListener("click", () =>
    vscode.postMessage({ type: "open-external",
      url: "https://github.com/armandojaleo/hipercampo/issues/new" }));
  $("weave").addEventListener("click", () => {
    $("weave").disabled = true;
    vscode.postMessage({ type: "reindex" });
  });

  // Per-project opt-in. Two states have to be told apart and the difference matters:
  // "off here" (nothing happens in this project) and "not configured yet" (an install
  // from before opt-in existed, still on wherever it has memory). Showing them the
  // same would leave an upgraded user unable to tell why it works, or why it stopped.
  let PROJECT = null;

  function renderOptIn() {
    const banner = $("optin-banner"), btn = $("optin-enable"), text = $("optin-text");
    if (!PROJECT || PROJECT.none) { banner.classList.add("hidden"); return; }
    const on = !!PROJECT.enabled_here, adopted = !!PROJECT.opt_in_adopted;
    // The banner is for when something needs saying: off, or on-but-unconfigured.
    // A project deliberately enabled needs no permanent sign.
    banner.classList.toggle("hidden", on && adopted);
    text.innerHTML = on ? L.optinNotAdopted : L.optinOff;
    btn.textContent = on ? L.optinDisable : L.optinOn;
    btn.classList.toggle("on", !on);
  }

  // --- ambient activity footer -----------------------------------------------
  // Turns raw decision-log entries into a short, non-intrusive phrase: what the
  // memory is doing right now. No popups, no sound — just the footer, one line
  // at a time, that fades back out once the queue is empty.
  let activityQueue = [];
  let activityTimer = null;

  function activityPhrase(e) {
    const msg = e.message || "";
    switch (e.action) {
      case "assist": return { text: L.actAnalizando };
      case "recall": return { text: L.actRecordando };
      case "muse": return { text: L.actBuscandoIdeas };
      case "remember": case "learn": return { text: L.actGuardando };
      case "unlearn": case "forget": case "purge": return { text: L.actOlvidando };
      case "dream": case "bridge": case "sleep": case "autosleep": {
        const m = /(\d+)\s+hypothes[ei]s\(es\)/.exec(msg);
        if (m && Number(m[1]) > 0) return { text: L.actIdeaEncontrada, idea: true };
        return { text: L.actSonando };
      }
      case "tokens": {
        const m = /injected (\d+) tok \(of (\d+)/.exec(msg);
        if (!m) return null;
        const saved = Number(m[2]) - Number(m[1]);
        return saved > 0 ? { text: L.actAhorrado(saved) } : null;
      }
      default: return null;
    }
  }

  function pumpActivity() {
    const bar = $("activity-bar"), text = $("activity-text");
    if (!activityQueue.length) {
      bar.classList.remove("visible", "idea");
      activityTimer = null;
      return;
    }
    const next = activityQueue.shift();
    text.textContent = next.text;
    bar.classList.remove("hidden");
    bar.classList.add("visible");
    bar.classList.toggle("idea", !!next.idea);
    activityTimer = setTimeout(pumpActivity, next.idea ? 7000 : 2600);
  }

  function pushActivity(entries) {
    for (const e of entries) {
      const p = activityPhrase(e);
      if (p) activityQueue.push(p);
    }
    // Ambient means current, not a backlog to catch up on.
    if (activityQueue.length > 6) activityQueue = activityQueue.slice(-6);
    if (!activityTimer && activityQueue.length) pumpActivity();
  }

  $("activity-bar").addEventListener("click", () => {
    if ($("activity-bar").classList.contains("idea")) activateView("ideas");
  });

  function renderPause() {
    $("paused-banner").classList.toggle("hidden", !PAUSED);
    const b = $("pause");
    b.innerHTML = icon(PAUSED ? "play" : "pause");
    labelled(b, PAUSED ? L.reanudar : L.pausar);
    b.setAttribute("aria-pressed", String(PAUSED));
    b.classList.toggle("on", PAUSED);
  }

  window.addEventListener("resize", () => {
    layoutTabs();
    if (VIEW === "graph") syncLegend();
    if (VIEW === "graph" && G) { resizeCanvas(G.canvas); drawGraph(); }
    else if (VIEW === "axes") repaint();
  });

  applyThemeColors();
  // VS Code switches theme live: it rewrites <body>'s class and <html>'s variables.
  if (window.MutationObserver) {
    const onTheme = () => {
      const before = THEME;
      applyThemeColors();
      if (themeKind() !== before) { renderChips(); repaint(); }
    };
    const mo = new MutationObserver(onTheme);
    mo.observe(document.body, { attributes: true, attributeFilter: ["class"] });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["style", "class"] });
  }
  applyLanguage();
  layoutTabs();
  $("all").checked = true;
  vscode.postMessage({ type: "ready" });
})();
