"use strict";
/**
 * Showcase data for the Marketplace/README screenshots, in English and Spanish.
 *
 * Generic and invented: a small team building a web shop, with no real project,
 * person or secret in it. On purpose, nothing here looks like a credential — the
 * previous screenshots led with "The payment API key starts with demo_9f", which is
 * the opposite of what a memory that redacts secrets should advertise.
 *
 * Kept apart from preview.js's SAMPLE, which the tests count on (16 of 18, …).
 */
const DAY = 86400;
const now = Date.now() / 1000;

// [id, en, es, kind, namespace, importance, confidence, strength, days since seen, uses, extra]
const ROWS = [
  [1, "Checkout calls the payment service, which retries webhooks three times", "El checkout llama al servicio de pagos, que reintenta los webhooks tres veces", "semantic", "shop", .9, .95, .85, .02, 14, { consolidated: 1 }],
  [2, "Production runs in Frankfurt; staging mirrors it every Monday", "Producción corre en Frankfurt; staging la replica cada lunes", "semantic", "infra", .8, .9, .75, .3, 11, { consolidated: 1 }],
  [3, "Prefer small PRs: one concern each, reviewed within a day", "Preferimos PRs pequeños: un tema cada uno, revisados en un día", "semantic", "team", .7, .9, .7, 1, 9],
  [4, "The cart total is rounded once, at the end, never per line", "El total del carrito se redondea una vez, al final, nunca por línea", "episodic", "shop", .85, .9, .8, .05, 6],
  [5, "Search moved from LIKE queries to the full-text index in v2.3", "La búsqueda pasó de consultas LIKE al índice full-text en la v2.3", "episodic", "shop", .6, .85, .55, 2, 4],
  [6, "Nightly backup runs at 03:00 and is restored as a test every Sunday", "La copia nocturna corre a las 03:00 y se restaura como prueba cada domingo", "semantic", "infra", .75, .9, .65, .5, 7, { consolidated: 1 }],
  [7, "Rollback is one command: deploy --revert to the previous tag", "El rollback es un comando: deploy --revert a la etiqueta anterior", "episodic", "infra", .8, .95, .7, .1, 8],
  [8, "Image uploads are resized in a worker, not in the request", "Las imágenes subidas se redimensionan en un worker, no en la petición", "episodic", "shop", .55, .8, .5, 3, 3],
  [9, "Feature flags live in the config service, not in env vars", "Los feature flags viven en el servicio de configuración, no en variables de entorno", "episodic", "infra", .6, .85, .55, .8, 5],
  [10, "Design review on Thursdays; bring the screen, not the spec", "Revisión de diseño los jueves: trae la pantalla, no la especificación", "episodic", "team", .45, .8, .45, 4, 3],
  [11, "Order emails are queued; a stuck queue shows as late receipts", "Los correos de pedido van en cola; una cola atascada se ve como recibos tardíos", "episodic", "shop", .7, .8, .6, .4, 5],
  [12, "The analytics DB is read-only for the app", "La base de analítica es de solo lectura para la app", "episodic", "infra", .5, .85, .45, 6, 2],
  [13, "Old note: production used to run in Dublin", "Nota antigua: producción estaba en Dublín", "episodic", "infra", .4, .5, .2, 40, 1, { superseded: 1 }],
  [14, "Discount codes are case-insensitive since the March fix", "Los códigos de descuento no distinguen mayúsculas desde el arreglo de marzo", "episodic", "shop", .55, .9, .5, 9, 2],
  [15, "Load tests: p95 under 300 ms up to 400 orders a minute", "Pruebas de carga: p95 por debajo de 300 ms hasta 400 pedidos por minuto", "episodic", "infra", .65, .75, .5, 5, 3],
  [16, "Release notes are written in both English and Spanish", "Las notas de versión se escriben en inglés y en español", "semantic", "team", .5, .9, .55, 2, 4],
  [17, "A rarely used runbook for the old payment gateway", "Un runbook poco usado de la pasarela de pago antigua", "episodic", "shop", .3, .5, .15, 80, 0, { dormant: 1 }],
  [18, "Tax rates come from a table per country, cached for an hour", "Los tipos de IVA salen de una tabla por país, cacheada una hora", "episodic", "shop", .7, .85, .6, 1.5, 5],
  [19, "Idea: color the map by cognitive state, not by folder", "Idea: colorear el mapa por estado cognitivo, no por carpeta", "episodic", "notes", .6, .6, .55, .2, 3],
  [20, "Accessibility check before every release: keyboard and contrast", "Revisión de accesibilidad antes de cada versión: teclado y contraste", "episodic", "team", .6, .85, .5, 3, 3],
  [21, "The staging database is wiped and reseeded every Monday", "La base de staging se borra y se vuelve a sembrar cada lunes", "episodic", "infra", .45, .8, .4, 8, 2],
  [22, "Product photos are served from the CDN with a one-day cache", "Las fotos de producto se sirven desde la CDN con caché de un día", "episodic", "shop", .5, .8, .45, 7, 2],
  [23, "Weekly retro: what slowed us down, one fix to try", "Retro semanal: qué nos frenó y un arreglo a probar", "episodic", "team", .4, .75, .35, 10, 2],
  [24, "Old deploy step, replaced by the pipeline", "Paso de despliegue antiguo, sustituido por el pipeline", "episodic", "infra", .35, .5, .2, 50, 0, { superseded: 1 }],
  [25, "Note: keep the map legible as it grows", "Nota: que el mapa siga legible al crecer", "episodic", "notes", .5, .6, .45, .6, 2],
  [26, "rounded once, at the end", "se redondea una vez, al final", "episodic", "shop", .5, .7, .5, .05, 1],
  [27, "restored as a test every Sunday", "se restaura como prueba cada domingo", "episodic", "infra", .45, .7, .45, .5, 1],
  [28, "Stock is reserved at checkout and released after 15 minutes", "El stock se reserva en el checkout y se libera a los 15 minutos", "episodic", "shop", .75, .85, .65, .3, 6],
  [29, "On-call rotates weekly; handover notes go in the channel", "La guardia rota cada semana; el relevo se deja escrito en el canal", "episodic", "team", .55, .85, .45, 4, 3],
  [30, "A seldom-touched note about the first prototype", "Una nota poco tocada sobre el primer prototipo", "episodic", "notes", .25, .5, .12, 120, 0, { dormant: 1 }],
];

const EDGES = [
  [1, 4, "assoc", .7], [1, 11, "assoc", .5], [1, 28, "assoc", .6], [4, 18, "assoc", .55], [4, 14, "knn", .4],
  [2, 6, "assoc", .5], [2, 21, "assoc", .55], [2, 13, "dream"], [6, 7, "assoc", .5], [7, 9, "knn", .35],
  [9, 12, "knn", .3], [2, 15, "assoc", .4], [15, 1, "knn", .35], [3, 16, "assoc", .5], [3, 23, "assoc", .45],
  [10, 20, "assoc", .5], [20, 16, "knn", .3], [23, 29, "assoc", .4], [29, 7, "knn", .3], [5, 22, "assoc", .4],
  [8, 22, "assoc", .55], [5, 18, "knn", .3], [11, 28, "knn", .35], [19, 25, "assoc", .6], [25, 30, "knn", .3],
  [19, 10, "dream"], [4, 26, "atom", .9], [6, 27, "atom", .9], [7, 24, "dream"], [17, 1, "knn", .3],
  [12, 15, "assoc", .35], [21, 6, "knn", .3], [14, 28, "assoc", .4], [3, 20, "knn", .3],
];

function graph(lang) {
  const i = lang === "es" ? 2 : 1;
  const nodes = ROWS.map((r) => Object.assign({
    id: r[0], text: r[i], kind: r[3], namespace: r[4], importance: r[5], confidence: r[6],
    strength: r[7], last_access: now - r[8] * DAY, access_count: r[9],
  }, r[10] || {}));
  const edges = EDGES.map(([src, dst, type, weight]) => type === "dream"
    ? { src, dst, type, status: "proposed", weight: .3 } : { src, dst, type, weight });
  return { nodes, edges, home: null };
}

const T = {
  en: { dog: ["checkout", "calls", "payment service"], tax: ["tax rates", "cached for", "1 hour"],
    prod: ["production", "runs in", "Frankfurt"], prodOld: ["production", "runs in", "Dublin"],
    backup: ["nightly backup", "runs at", "03:00"], reviews: ["pull requests", "reviewed within", "one day"],
    via1: "Stock is reserved at checkout", via2: "Accessibility check before every release" },
  es: { dog: ["checkout", "llama a", "servicio de pagos"], tax: ["tipos de IVA", "cacheados", "1 hora"],
    prod: ["producción", "corre en", "Frankfurt"], prodOld: ["producción", "corre en", "Dublín"],
    backup: ["copia nocturna", "corre a las", "03:00"], reviews: ["pull requests", "revisados en", "un día"],
    via1: "El stock se reserva en el checkout", via2: "Revisión de accesibilidad antes de cada versión" },
};

function payloads(lang) {
  const t = T[lang], g = graph(lang);
  const text = (id) => g.nodes.find((n) => n.id === id).text;
  const f = (id, [subject, predicate, object], context, current = true, extra = {}) =>
    ({ id, fields: Object.assign({ subject, predicate, object }, extra), current, context });
  return {
    facts: { count: 6, facts: [
      f(31, t.prod, "infra", true, { time: "2026-11", source: "ops" }),
      f(32, t.prodOld, "infra", false, { time: "2025-04", source: "ops" }),
      f(33, t.dog, "shop", true, { source: "design doc" }),
      f(34, t.tax, "shop"),
      f(35, t.backup, "infra", true, { source: "runbook" }),
      f(36, t.reviews, "team"),
    ] },
    ideas: { bridges: [
      { a: text(18), b: text(11), via: t.via1, a_id: 18, b_id: 11, similarity: .61, context: "shop" },
      { a: text(10), b: text(19), via: t.via2, a_id: 10, b_id: 19, similarity: .48, context: "team" },
    ] },
    tokens: {
      summary: { total: 48210, today: 2150, injections: 196, saved_by_budget: 21480,
        avg_per_injection: 246, hook_budget: 350, identity_budget: 500, method: "3.7 characters per token" },
      series: Array.from({ length: 48 }, (_, k) => ({
        ts: `2026-12-02 ${String(9 + Math.floor(k / 6)).padStart(2, "0")}:${String((k % 6) * 10).padStart(2, "0")}`,
        tok: 140 + Math.round(170 * Math.abs(Math.sin(k * 1.7))) + (k % 11 === 0 ? 120 : 0),
        etiqueta: k % 3 ? "hook" : "recall" })),
    },
    status: { version: "0.1.0", python: "3.12.4", paused: false,
      db: { healthy: true, integrity: "ok", schema: 5, schema_expected: 5, writable: true, size: 3480000,
        path: "~/.hipercampo/memory.db" },
      stats: { total: 30, active_episodic: 19, semantic: 5, dormant: 2, archived: 0,
        by_context: { shop: 12, infra: 10, team: 6, notes: 3 }, tokens: { budget_per_turn: 350 } },
      mcp: { running: 2, servers: [
        { pid: 4242, namespace: "shop", db: "memory.db", version: "0.1.0", stale: false, arranque: now - 5400 },
        { pid: 5151, namespace: "infra", db: "memory.db", version: "0.0.9", stale: true, arranque: now - 3 * DAY },
      ] },
      log: { enabled: true, path: "~/.hipercampo/hipercampo.log", last_activity: now - 40 } },
    log: { entries: [
      { ts: "2026-12-02 10:41:07", action: "recall", message: "\"rounding the cart\" -> 3 hits" },
      { ts: "2026-12-02 10:41:52", action: "remember", message: "stored #28 (shop)" },
      { ts: "2026-12-02 10:43:10", action: "tokens", message: "injected 212 tok (of 350)" },
      { ts: "2026-12-02 10:50:00", action: "sleep", message: "consolidated 2, 2 hypotheses(es)" },
    ] },
  };
}

module.exports = { graph, payloads };
