var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// assets/carte/[nom].js
async function onRequestGet({ request, env }) {
  const plage = /^bytes=(\d+)-(\d*)$/.exec(request.headers.get("Range") || "");
  const res = await env.ASSETS.fetch(new Request(request.url));
  if (!plage || !res.ok) return res;
  const octets = await res.arrayBuffer();
  const debut = Number(plage[1]), fin = Math.min(plage[2] ? Number(plage[2]) : Infinity, octets.byteLength - 1);
  if (debut > fin) return new Response(null, { status: 416, headers: { "Content-Range": "bytes */" + octets.byteLength } });
  return new Response(octets.slice(debut, fin + 1), { status: 206, headers: {
    "Content-Type": "application/octet-stream",
    "Content-Range": "bytes " + debut + "-" + fin + "/" + octets.byteLength,
    "Accept-Ranges": "bytes",
    "Cache-Control": "public, max-age=86400"
  } });
}
__name(onRequestGet, "onRequestGet");

// api/contact.js
var SUJETS = /* @__PURE__ */ new Set(["question", "fiche", "partenariat", "presse", "autre"]);
var UN_AN = 365 * 24 * 3600;
function lire(champs) {
  if (champs.get("site")) return null;
  const texte = /* @__PURE__ */ __name((nom, max) => String(champs.get(nom) || "").trim().slice(0, max), "texte");
  const m = { nom: texte("nom", 80), email: texte("email", 120), sujet: texte("sujet", 20), message: texte("message", 4e3) };
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(m.email) || m.message.length < 10) return null;
  if (!SUJETS.has(m.sujet)) m.sujet = "autre";
  return m;
}
__name(lire, "lire");
async function onRequestPost({ request, env }) {
  const retour = /* @__PURE__ */ __name((ancre) => Response.redirect(new URL(`/fr/contact/#${ancre}`, request.url).toString(), 303), "retour");
  let m = null;
  try {
    m = lire(await request.formData());
  } catch (e) {
  }
  if (!m) return retour("erreur");
  const empreinte = [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${m.email}
${m.message}`)))].slice(0, 12).map((o) => o.toString(16).padStart(2, "0")).join("");
  if (env.CONTACTS) {
    try {
      if (await env.CONTACTS.get(`doublon:${empreinte}`)) return retour("envoye");
      await env.CONTACTS.put(`doublon:${empreinte}`, "1", { expirationTtl: 600 });
    } catch (e) {
    }
  }
  const date = (/* @__PURE__ */ new Date()).toISOString();
  let garde = false, envoye = false;
  if (env.CONTACTS) {
    try {
      await env.CONTACTS.put(
        `${date}:${crypto.randomUUID().slice(0, 8)}`,
        JSON.stringify({ ...m, date }),
        { expirationTtl: UN_AN, metadata: { sujet: m.sujet, email: m.email } }
      );
      garde = true;
    } catch (e) {
    }
  }
  if (env.COURRIER) {
    try {
      const r = await env.COURRIER.fetch("https://courrier/", { method: "POST", body: JSON.stringify({ ...m, date }) });
      envoye = r.ok;
    } catch (e) {
    }
  }
  return retour(garde || envoye ? "envoye" : "erreur");
}
__name(onRequestPost, "onRequestPost");

// api/entreprise-verification.js
var reponse = /* @__PURE__ */ __name((statut, corps) => new Response(JSON.stringify(corps), { status: statut, headers: { "Content-Type": "application/json" } }), "reponse");
function entetesService(env) {
  const h = { apikey: env.SUPABASE_SERVICE, "Content-Type": "application/json" };
  if (env.SUPABASE_SERVICE.startsWith("eyJ")) h.Authorization = `Bearer ${env.SUPABASE_SERVICE}`;
  return h;
}
__name(entetesService, "entetesService");
function message(code) {
  return {
    subject: `Portolea : votre code de v\xE9rification ${code}`,
    text: `Bonjour,

Votre code de v\xE9rification Portolea est : ${code}

Saisissez-le dans \xAB Mon entreprise \xBB de votre espace membre. Il est valable 15 minutes. Si vous n\u2019avez rien demand\xE9, ignorez ce message : sans ce code, rien ne change.

Your Portolea verification code is ${code} (valid for 15 minutes).

\u2014 Portolea`
  };
}
__name(message, "message");
async function onRequestPost2({ request, env }) {
  const url = (env.SUPABASE_URL || "").replace(/\/$/, "");
  if (!url || !env.SUPABASE_SERVICE || !env.RESEND_CLE) {
    return reponse(503, { erreur: "envoi_non_configure", message: "Envoi non configur\xE9 : l\u2019\xE9quipe Portolea peut valider votre entreprise \xE0 la main, \xE9crivez-nous depuis la page Contact." });
  }
  const jeton = (request.headers.get("Authorization") || "").replace(/^Bearer /, "");
  let email = "";
  try {
    email = String((await request.json()).email || "").trim().slice(0, 120);
  } catch (e) {
  }
  if (!jeton || !email) return reponse(400, { message: "Adresse e-mail manquante." });
  const u = await fetch(`${url}/auth/v1/user`, { headers: { apikey: env.SUPABASE_SERVICE, Authorization: `Bearer ${jeton}` } });
  if (!u.ok) return reponse(401, { message: "Session expir\xE9e : reconnectez-vous." });
  const membre = await u.json();
  const r = await fetch(`${url}/rest/v1/rpc/demander_code`, {
    method: "POST",
    headers: entetesService(env),
    body: JSON.stringify({ p_membre: membre.id, p_email: email })
  });
  const code = await r.json().catch(() => null);
  if (!r.ok) return reponse(400, { message: code && code.message || "Demande refus\xE9e." });
  const envoi = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${env.RESEND_CLE}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from: env.VERIFICATION_EXPEDITEUR || "Portolea <onboarding@resend.dev>", to: [email.toLowerCase()], ...message(code) })
  });
  if (!envoi.ok) return reponse(502, { message: "L\u2019e-mail n\u2019a pas pu partir. R\xE9essayez dans quelques minutes." });
  return reponse(200, { ok: true });
}
__name(onRequestPost2, "onRequestPost");

// api/flotte-analyse.js
var reponse2 = /* @__PURE__ */ __name((statut, corps) => new Response(JSON.stringify(corps), { status: statut, headers: { "Content-Type": "application/json" } }), "reponse");
async function onRequestPost3({ request, env }) {
  const url = (env.SUPABASE_URL || "").replace(/\/$/, "");
  if (!url || !env.SUPABASE_SERVICE) return reponse2(503, { erreur: "non_configure", message: "Analyse non configur\xE9e sur ce site." });
  const jeton = (request.headers.get("Authorization") || "").replace(/^Bearer /, "");
  if (!jeton) return reponse2(401, { message: "Session expir\xE9e : reconnectez-vous." });
  const r = await fetch(`${url}/rest/v1/rpc/demander_analyse_flotte`, {
    method: "POST",
    body: "{}",
    headers: { apikey: env.SUPABASE_SERVICE, Authorization: `Bearer ${jeton}`, "Content-Type": "application/json" }
  });
  const id = await r.json().catch(() => null);
  if (r.status === 401) return reponse2(401, { message: "Session expir\xE9e : reconnectez-vous." });
  if (!r.ok) return reponse2(400, { message: id && id.message || "Demande refus\xE9e." });
  let lance = false;
  if (env.GITHUB_JETON && env.GITHUB_DEPOT) {
    const g = await fetch(`https://api.github.com/repos/${env.GITHUB_DEPOT}/actions/workflows/flotte.yml/dispatches`, {
      method: "POST",
      body: JSON.stringify({ ref: env.GITHUB_BRANCHE || "main" }),
      headers: { Authorization: `Bearer ${env.GITHUB_JETON}`, Accept: "application/vnd.github+json", "User-Agent": "Portolea" }
    });
    lance = g.status === 204;
  }
  return reponse2(200, { ok: true, id, lance });
}
__name(onRequestPost3, "onRequestPost");

// api/recherche-vide.js
var LANGUES = /* @__PURE__ */ new Set(["fr", "en", "es", "it", "de", "nl"]);
function nettoyer(texte) {
  return String(texte || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim().slice(0, 60);
}
__name(nettoyer, "nettoyer");
async function onRequestPost4({ request, env }) {
  const rien = new Response(null, { status: 204 });
  if (!env.RECHERCHES) return rien;
  let corps;
  try {
    corps = await request.json();
  } catch (e) {
    return new Response(null, { status: 400 });
  }
  const q = nettoyer(corps.q);
  if (q.length < 3) return rien;
  const cle = `${LANGUES.has(corps.l) ? corps.l : "fr"}:${q}`;
  try {
    const n = parseInt(await env.RECHERCHES.get(cle), 10) || 0;
    await env.RECHERCHES.put(cle, String(n + 1), { metadata: { n: n + 1, vu: (/* @__PURE__ */ new Date()).toISOString().slice(0, 10) } });
  } catch (e) {
  }
  return rien;
}
__name(onRequestPost4, "onRequestPost");

// index.js
var LANGUES2 = ["fr", "en", "es", "de", "pl"];
function langue(entete) {
  const voulues = String(entete || "").split(",").map((m) => {
    const [code, q] = m.trim().split(";q=");
    return { lg: code.slice(0, 2).toLowerCase(), q: q ? Number(q) : 1 };
  }).filter((v) => v.lg && v.q > 0).sort((a, b) => b.q - a.q);
  const trouvee = voulues.find((v) => LANGUES2.includes(v.lg));
  return trouvee ? trouvee.lg : voulues.length ? "fr" : null;
}
__name(langue, "langue");
async function onRequestGet2({ request, env }) {
  const lg = langue(request.headers.get("Accept-Language"));
  if (!lg) return env.ASSETS.fetch(request);
  const url = new URL(request.url);
  return new Response(null, { status: 302, headers: { Location: `/${lg}/${url.search}`, Vary: "Accept-Language", "Cache-Control": "private, no-store" } });
}
__name(onRequestGet2, "onRequestGet");

// ../.wrangler/tmp/pages-g9vB8h/functionsRoutes-0.0965070046904648.mjs
var routes = [
  {
    routePath: "/assets/carte/:nom",
    mountPath: "/assets/carte",
    method: "GET",
    middlewares: [],
    modules: [onRequestGet]
  },
  {
    routePath: "/api/contact",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [onRequestPost]
  },
  {
    routePath: "/api/entreprise-verification",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [onRequestPost2]
  },
  {
    routePath: "/api/flotte-analyse",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [onRequestPost3]
  },
  {
    routePath: "/api/recherche-vide",
    mountPath: "/api",
    method: "POST",
    middlewares: [],
    modules: [onRequestPost4]
  },
  {
    routePath: "/",
    mountPath: "/",
    method: "GET",
    middlewares: [],
    modules: [onRequestGet2]
  }
];

// ../../../home/vscode/.npm/_npx/83e5302537703562/node_modules/path-to-regexp/dist.es2015/index.js
function lexer(str) {
  var tokens = [];
  var i = 0;
  while (i < str.length) {
    var char = str[i];
    if (char === "*" || char === "+" || char === "?") {
      tokens.push({ type: "MODIFIER", index: i, value: str[i++] });
      continue;
    }
    if (char === "\\") {
      tokens.push({ type: "ESCAPED_CHAR", index: i++, value: str[i++] });
      continue;
    }
    if (char === "{") {
      tokens.push({ type: "OPEN", index: i, value: str[i++] });
      continue;
    }
    if (char === "}") {
      tokens.push({ type: "CLOSE", index: i, value: str[i++] });
      continue;
    }
    if (char === ":") {
      var name = "";
      var j = i + 1;
      while (j < str.length) {
        var code = str.charCodeAt(j);
        if (
          // `0-9`
          code >= 48 && code <= 57 || // `A-Z`
          code >= 65 && code <= 90 || // `a-z`
          code >= 97 && code <= 122 || // `_`
          code === 95
        ) {
          name += str[j++];
          continue;
        }
        break;
      }
      if (!name)
        throw new TypeError("Missing parameter name at ".concat(i));
      tokens.push({ type: "NAME", index: i, value: name });
      i = j;
      continue;
    }
    if (char === "(") {
      var count = 1;
      var pattern = "";
      var j = i + 1;
      if (str[j] === "?") {
        throw new TypeError('Pattern cannot start with "?" at '.concat(j));
      }
      while (j < str.length) {
        if (str[j] === "\\") {
          pattern += str[j++] + str[j++];
          continue;
        }
        if (str[j] === ")") {
          count--;
          if (count === 0) {
            j++;
            break;
          }
        } else if (str[j] === "(") {
          count++;
          if (str[j + 1] !== "?") {
            throw new TypeError("Capturing groups are not allowed at ".concat(j));
          }
        }
        pattern += str[j++];
      }
      if (count)
        throw new TypeError("Unbalanced pattern at ".concat(i));
      if (!pattern)
        throw new TypeError("Missing pattern at ".concat(i));
      tokens.push({ type: "PATTERN", index: i, value: pattern });
      i = j;
      continue;
    }
    tokens.push({ type: "CHAR", index: i, value: str[i++] });
  }
  tokens.push({ type: "END", index: i, value: "" });
  return tokens;
}
__name(lexer, "lexer");
function parse(str, options) {
  if (options === void 0) {
    options = {};
  }
  var tokens = lexer(str);
  var _a = options.prefixes, prefixes = _a === void 0 ? "./" : _a, _b = options.delimiter, delimiter = _b === void 0 ? "/#?" : _b;
  var result = [];
  var key = 0;
  var i = 0;
  var path = "";
  var tryConsume = /* @__PURE__ */ __name(function(type) {
    if (i < tokens.length && tokens[i].type === type)
      return tokens[i++].value;
  }, "tryConsume");
  var mustConsume = /* @__PURE__ */ __name(function(type) {
    var value2 = tryConsume(type);
    if (value2 !== void 0)
      return value2;
    var _a2 = tokens[i], nextType = _a2.type, index = _a2.index;
    throw new TypeError("Unexpected ".concat(nextType, " at ").concat(index, ", expected ").concat(type));
  }, "mustConsume");
  var consumeText = /* @__PURE__ */ __name(function() {
    var result2 = "";
    var value2;
    while (value2 = tryConsume("CHAR") || tryConsume("ESCAPED_CHAR")) {
      result2 += value2;
    }
    return result2;
  }, "consumeText");
  var isSafe = /* @__PURE__ */ __name(function(value2) {
    for (var _i = 0, delimiter_1 = delimiter; _i < delimiter_1.length; _i++) {
      var char2 = delimiter_1[_i];
      if (value2.indexOf(char2) > -1)
        return true;
    }
    return false;
  }, "isSafe");
  var safePattern = /* @__PURE__ */ __name(function(prefix2) {
    var prev = result[result.length - 1];
    var prevText = prefix2 || (prev && typeof prev === "string" ? prev : "");
    if (prev && !prevText) {
      throw new TypeError('Must have text between two parameters, missing text after "'.concat(prev.name, '"'));
    }
    if (!prevText || isSafe(prevText))
      return "[^".concat(escapeString(delimiter), "]+?");
    return "(?:(?!".concat(escapeString(prevText), ")[^").concat(escapeString(delimiter), "])+?");
  }, "safePattern");
  while (i < tokens.length) {
    var char = tryConsume("CHAR");
    var name = tryConsume("NAME");
    var pattern = tryConsume("PATTERN");
    if (name || pattern) {
      var prefix = char || "";
      if (prefixes.indexOf(prefix) === -1) {
        path += prefix;
        prefix = "";
      }
      if (path) {
        result.push(path);
        path = "";
      }
      result.push({
        name: name || key++,
        prefix,
        suffix: "",
        pattern: pattern || safePattern(prefix),
        modifier: tryConsume("MODIFIER") || ""
      });
      continue;
    }
    var value = char || tryConsume("ESCAPED_CHAR");
    if (value) {
      path += value;
      continue;
    }
    if (path) {
      result.push(path);
      path = "";
    }
    var open = tryConsume("OPEN");
    if (open) {
      var prefix = consumeText();
      var name_1 = tryConsume("NAME") || "";
      var pattern_1 = tryConsume("PATTERN") || "";
      var suffix = consumeText();
      mustConsume("CLOSE");
      result.push({
        name: name_1 || (pattern_1 ? key++ : ""),
        pattern: name_1 && !pattern_1 ? safePattern(prefix) : pattern_1,
        prefix,
        suffix,
        modifier: tryConsume("MODIFIER") || ""
      });
      continue;
    }
    mustConsume("END");
  }
  return result;
}
__name(parse, "parse");
function match(str, options) {
  var keys = [];
  var re = pathToRegexp(str, keys, options);
  return regexpToFunction(re, keys, options);
}
__name(match, "match");
function regexpToFunction(re, keys, options) {
  if (options === void 0) {
    options = {};
  }
  var _a = options.decode, decode = _a === void 0 ? function(x) {
    return x;
  } : _a;
  return function(pathname) {
    var m = re.exec(pathname);
    if (!m)
      return false;
    var path = m[0], index = m.index;
    var params = /* @__PURE__ */ Object.create(null);
    var _loop_1 = /* @__PURE__ */ __name(function(i2) {
      if (m[i2] === void 0)
        return "continue";
      var key = keys[i2 - 1];
      if (key.modifier === "*" || key.modifier === "+") {
        params[key.name] = m[i2].split(key.prefix + key.suffix).map(function(value) {
          return decode(value, key);
        });
      } else {
        params[key.name] = decode(m[i2], key);
      }
    }, "_loop_1");
    for (var i = 1; i < m.length; i++) {
      _loop_1(i);
    }
    return { path, index, params };
  };
}
__name(regexpToFunction, "regexpToFunction");
function escapeString(str) {
  return str.replace(/([.+*?=^!:${}()[\]|/\\])/g, "\\$1");
}
__name(escapeString, "escapeString");
function flags(options) {
  return options && options.sensitive ? "" : "i";
}
__name(flags, "flags");
function regexpToRegexp(path, keys) {
  if (!keys)
    return path;
  var groupsRegex = /\((?:\?<(.*?)>)?(?!\?)/g;
  var index = 0;
  var execResult = groupsRegex.exec(path.source);
  while (execResult) {
    keys.push({
      // Use parenthesized substring match if available, index otherwise
      name: execResult[1] || index++,
      prefix: "",
      suffix: "",
      modifier: "",
      pattern: ""
    });
    execResult = groupsRegex.exec(path.source);
  }
  return path;
}
__name(regexpToRegexp, "regexpToRegexp");
function arrayToRegexp(paths, keys, options) {
  var parts = paths.map(function(path) {
    return pathToRegexp(path, keys, options).source;
  });
  return new RegExp("(?:".concat(parts.join("|"), ")"), flags(options));
}
__name(arrayToRegexp, "arrayToRegexp");
function stringToRegexp(path, keys, options) {
  return tokensToRegexp(parse(path, options), keys, options);
}
__name(stringToRegexp, "stringToRegexp");
function tokensToRegexp(tokens, keys, options) {
  if (options === void 0) {
    options = {};
  }
  var _a = options.strict, strict = _a === void 0 ? false : _a, _b = options.start, start = _b === void 0 ? true : _b, _c = options.end, end = _c === void 0 ? true : _c, _d = options.encode, encode = _d === void 0 ? function(x) {
    return x;
  } : _d, _e = options.delimiter, delimiter = _e === void 0 ? "/#?" : _e, _f = options.endsWith, endsWith = _f === void 0 ? "" : _f;
  var endsWithRe = "[".concat(escapeString(endsWith), "]|$");
  var delimiterRe = "[".concat(escapeString(delimiter), "]");
  var route = start ? "^" : "";
  for (var _i = 0, tokens_1 = tokens; _i < tokens_1.length; _i++) {
    var token = tokens_1[_i];
    if (typeof token === "string") {
      route += escapeString(encode(token));
    } else {
      var prefix = escapeString(encode(token.prefix));
      var suffix = escapeString(encode(token.suffix));
      if (token.pattern) {
        if (keys)
          keys.push(token);
        if (prefix || suffix) {
          if (token.modifier === "+" || token.modifier === "*") {
            var mod = token.modifier === "*" ? "?" : "";
            route += "(?:".concat(prefix, "((?:").concat(token.pattern, ")(?:").concat(suffix).concat(prefix, "(?:").concat(token.pattern, "))*)").concat(suffix, ")").concat(mod);
          } else {
            route += "(?:".concat(prefix, "(").concat(token.pattern, ")").concat(suffix, ")").concat(token.modifier);
          }
        } else {
          if (token.modifier === "+" || token.modifier === "*") {
            throw new TypeError('Can not repeat "'.concat(token.name, '" without a prefix and suffix'));
          }
          route += "(".concat(token.pattern, ")").concat(token.modifier);
        }
      } else {
        route += "(?:".concat(prefix).concat(suffix, ")").concat(token.modifier);
      }
    }
  }
  if (end) {
    if (!strict)
      route += "".concat(delimiterRe, "?");
    route += !options.endsWith ? "$" : "(?=".concat(endsWithRe, ")");
  } else {
    var endToken = tokens[tokens.length - 1];
    var isEndDelimited = typeof endToken === "string" ? delimiterRe.indexOf(endToken[endToken.length - 1]) > -1 : endToken === void 0;
    if (!strict) {
      route += "(?:".concat(delimiterRe, "(?=").concat(endsWithRe, "))?");
    }
    if (!isEndDelimited) {
      route += "(?=".concat(delimiterRe, "|").concat(endsWithRe, ")");
    }
  }
  return new RegExp(route, flags(options));
}
__name(tokensToRegexp, "tokensToRegexp");
function pathToRegexp(path, keys, options) {
  if (path instanceof RegExp)
    return regexpToRegexp(path, keys);
  if (Array.isArray(path))
    return arrayToRegexp(path, keys, options);
  return stringToRegexp(path, keys, options);
}
__name(pathToRegexp, "pathToRegexp");

// ../../../home/vscode/.npm/_npx/83e5302537703562/node_modules/wrangler/templates/pages-template-worker.ts
var escapeRegex = /[.+?^${}()|[\]\\]/g;
function* executeRequest(request) {
  const requestPath = new URL(request.url).pathname;
  for (const route of [...routes].reverse()) {
    if (route.method && route.method !== request.method) {
      continue;
    }
    const routeMatcher = match(route.routePath.replace(escapeRegex, "\\$&"), {
      end: false
    });
    const mountMatcher = match(route.mountPath.replace(escapeRegex, "\\$&"), {
      end: false
    });
    const matchResult = routeMatcher(requestPath);
    const mountMatchResult = mountMatcher(requestPath);
    if (matchResult && mountMatchResult) {
      for (const handler of route.middlewares.flat()) {
        yield {
          handler,
          params: matchResult.params,
          path: mountMatchResult.path
        };
      }
    }
  }
  for (const route of routes) {
    if (route.method && route.method !== request.method) {
      continue;
    }
    const routeMatcher = match(route.routePath.replace(escapeRegex, "\\$&"), {
      end: true
    });
    const mountMatcher = match(route.mountPath.replace(escapeRegex, "\\$&"), {
      end: false
    });
    const matchResult = routeMatcher(requestPath);
    const mountMatchResult = mountMatcher(requestPath);
    if (matchResult && mountMatchResult && route.modules.length) {
      for (const handler of route.modules.flat()) {
        yield {
          handler,
          params: matchResult.params,
          path: matchResult.path
        };
      }
      break;
    }
  }
}
__name(executeRequest, "executeRequest");
var pages_template_worker_default = {
  async fetch(originalRequest, env, workerContext) {
    let request = originalRequest;
    const handlerIterator = executeRequest(request);
    let data = {};
    let isFailOpen = false;
    const next = /* @__PURE__ */ __name(async (input, init) => {
      if (input !== void 0) {
        let url = input;
        if (typeof input === "string") {
          url = new URL(input, request.url).toString();
        }
        request = new Request(url, init);
      }
      const result = handlerIterator.next();
      if (result.done === false) {
        const { handler, params, path } = result.value;
        const context = {
          request: new Request(request.clone()),
          functionPath: path,
          next,
          params,
          get data() {
            return data;
          },
          set data(value) {
            if (typeof value !== "object" || value === null) {
              throw new Error("context.data must be an object");
            }
            data = value;
          },
          env,
          waitUntil: workerContext.waitUntil.bind(workerContext),
          passThroughOnException: /* @__PURE__ */ __name(() => {
            isFailOpen = true;
          }, "passThroughOnException")
        };
        const response = await handler(context);
        if (!(response instanceof Response)) {
          throw new Error("Your Pages function should return a Response");
        }
        return cloneResponse(response);
      } else if ("ASSETS") {
        const response = await env["ASSETS"].fetch(request);
        return cloneResponse(response);
      } else {
        const response = await fetch(request);
        return cloneResponse(response);
      }
    }, "next");
    try {
      return await next();
    } catch (error) {
      if (isFailOpen) {
        const response = await env["ASSETS"].fetch(request);
        return cloneResponse(response);
      }
      throw error;
    }
  }
};
var cloneResponse = /* @__PURE__ */ __name((response) => (
  // https://fetch.spec.whatwg.org/#null-body-status
  new Response(
    [101, 204, 205, 304].includes(response.status) ? null : response.body,
    response
  )
), "cloneResponse");
export {
  pages_template_worker_default as default
};
