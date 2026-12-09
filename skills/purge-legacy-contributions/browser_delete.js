/**
 * Stars — Borrado masivo de contribuciones legacy (externalId=null) en el navegador.
 * =================================================================================
 * Las contribuciones legacy no se pueden borrar por REST (DELETE → 405). El borrado
 * real es una server action de Next.js: POST a /me/contributions con cabecera
 * "Next-Action", cuyo hash y deployment-id cambian en cada despliegue del sitio.
 *
 * Este script intercepta un borrado MANUAL tuyo para capturar la petición fresca
 * y luego la reenvía (replay) con cada ID objetivo sustituido.
 *
 * USO:
 *   1. Edita TARGETS con los pares [serverId, etiqueta].
 *   2. Pega este script en la consola (F12) de https://stars.github.com/me/contributions
 *      (sesión iniciada) y pulsa Enter.
 *   3. Borra MANUALMENTE en la página UNA de las contribuciones de la lista.
 *   4. Ejecuta  starsDeleteReplay()  → borra el resto automáticamente.
 *      (¿Dudas?  starsDeleteShow()  imprime lo capturado.)
 *
 * Señal de éxito por petición: respuesta RSC de >1 KB. Un cuerpo `{}` o vacío
 * significa que el replay NO hizo nada (hash/deployment caducados): borra una
 * entrada manualmente de nuevo para recapturar.
 */
(() => {
  // >>> EDICIÓN: pares [serverId de stars.github.com, etiqueta legible] <<<
  const TARGETS = [
    // ["cmxxxxxxxxxxxxxxxxxxxxxxx", "Título de la contribución"],
  ];

  const captured = [];
  const SKIP = /\/api\/auth|analytics|_next\/static|favicon|hot-update|vercel/i;

  const normalizeHeaders = (h) => {
    try {
      if (!h) return {};
      if (h instanceof Headers) return Object.fromEntries(h.entries());
      if (Array.isArray(h)) return Object.fromEntries(h);
      return { ...h };
    } catch (_) { return {}; }
  };

  const bodyToText = async (bodyRaw) => {
    try {
      if (bodyRaw == null) return null;
      if (typeof bodyRaw === "string") return bodyRaw;
      if (bodyRaw instanceof URLSearchParams) return bodyRaw.toString();
      if (bodyRaw instanceof Blob) { try { return await bodyRaw.text(); } catch (_) { return "[blob]"; } }
      return String(bodyRaw);
    } catch (_) { return "[body ilegible]"; }
  };

  const registerCapture = async (url, method, headers, bodyRaw) => {
    try {
      if (!url || SKIP.test(url)) return;
      const m = String(method || "GET").toUpperCase();
      if (m === "GET" || m === "HEAD") return;
      const bodyText = await bodyToText(bodyRaw);
      const entry = { url, method: m, headers: normalizeHeaders(headers), bodyText, time: new Date().toISOString() };
      captured.push(entry);
      if (captured.length > 20) captured.shift();
      console.log(`[stars-delete] Petición no-GET capturada #${captured.length}`, entry);
      const idMatch = TARGETS.find(([id]) => (bodyText && bodyText.includes(id)) || url.includes(id));
      if (idMatch) {
        console.log(`[stars-delete] ✔ Captura contiene objetivo ${idMatch[0]} → lanza starsDeleteReplay()`);
      } else {
        console.warn("[stars-delete] La captura no contiene ningún ID objetivo (¿otro tipo de petición?).");
      }
    } catch (_) {}
  };

  // Hook fetch
  const origFetch = window.fetch;
  window.fetch = async function (input, init) {
    try {
      if (typeof input === "string") {
        await registerCapture(input, init?.method, init?.headers, init?.body);
      } else if (input instanceof Request) {
        const clone = input.clone();
        const text = await bodyToText(clone).catch(() => null);
        await registerCapture(input.url, input.method, input.headers, text ?? init?.body ?? null);
      }
    } catch (_) {}
    return origFetch.apply(this, arguments);
  };

  // Hook XMLHttpRequest
  const origOpen = XMLHttpRequest.prototype.open;
  const origSend = XMLHttpRequest.prototype.send;
  const origSetHeader = XMLHttpRequest.prototype.setRequestHeader;
  XMLHttpRequest.prototype.open = function (m, u) {
    this.__starsM = m; this.__starsU = u; this.__starsH = {};
    return origOpen.apply(this, arguments);
  };
  XMLHttpRequest.prototype.setRequestHeader = function (k, v) {
    if (this.__starsH) this.__starsH[k] = v;
    return origSetHeader.apply(this, arguments);
  };
  XMLHttpRequest.prototype.send = function (body) {
    try { registerCapture(this.__starsU, this.__starsM, this.__starsH, body); } catch (_) {}
    return origSend.apply(this, arguments);
  };

  window.starsDeleteShow = function () {
    if (!captured.length) { console.warn("[stars-delete] Nada capturado todavía."); return; }
    captured.forEach((c, i) => {
      console.log(`=== Captura #${i + 1} ===`);
      console.log("URL:", c.url);
      console.log("Método:", c.method);
      console.log("Cabeceras:", JSON.stringify(c.headers, null, 2));
      console.log("Body:", c.bodyText);
      const idMatch = TARGETS.find(([id]) => (c.bodyText && c.bodyText.includes(id)) || c.url.includes(id));
      console.log("Objetivo contenido:", idMatch ? `${idMatch[0]} (${idMatch[1]})` : "ninguno");
    });
  };

  window.starsDeleteReplay = async function () {
    let cap = null, sourceId = null;
    for (let i = captured.length - 1; i >= 0; i--) {
      const c = captured[i];
      for (const [id] of TARGETS) {
        if ((c.bodyText && c.bodyText.includes(id)) || c.url.includes(id)) { cap = c; sourceId = id; break; }
      }
      if (cap) break;
    }
    if (!cap) {
      console.error("[stars-delete] Ninguna captura contiene un ID objetivo. Borra UNA contribución de la lista manualmente y vuelve a intentarlo.");
      return;
    }
    console.log(`[stars-delete] Plantilla = ${cap.method} ${cap.url} (sustituyendo ${sourceId})`);
    const pending = TARGETS.filter(([id]) => id !== sourceId);
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    let ok = 0, fail = 0, silent = 0;
    for (const [id, title] of pending) {
      try {
        const url = cap.url.replaceAll(sourceId, id);
        const body = cap.bodyText ? cap.bodyText.replaceAll(sourceId, id) : null;
        const res = await fetch(url, {
          method: cap.method,
          headers: cap.headers,
          body,
          credentials: "include",
        });
        if (res.status === 401 || res.status === 403) {
          console.error(`[stars-delete] DETENIDO: sesión no válida (${res.status}).`);
          break;
        }
        if (!res.ok) { fail++; console.warn(`✘ ${res.status} — ${id} — ${title}`); }
        else {
          const text = await res.text();
          if (text.length > 1000) { ok++; console.log(`✔ ${res.status} (${text.length} B) — ${id} — ${title}`); }
          else { silent++; console.warn(`✘ respuesta sospechosamente pequeña (${text.length} B, cuerpo: ${text.slice(0, 200)}) — ${id} — ${title}. Recaptura un borrado manual.`); }
        }
      } catch (e) {
        fail++; console.error(`✘ error — ${id} — ${title}`, e);
      }
      await sleep(700);
    }
    console.log(`[stars-delete] FIN: ${ok} borradas, ${fail} fallidas, ${silent} no-op de ${pending.length}.`);
  };

  console.log(
    `[stars-delete] Cargado (${TARGETS.length} objetivos).\n` +
    "PASO 1: borra MANUALMENTE en la página UNA contribución de la lista.\n" +
    "PASO 2: ejecuta starsDeleteReplay() (o starsDeleteShow() para depurar)."
  );
})();
