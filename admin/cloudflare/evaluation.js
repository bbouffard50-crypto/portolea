// Portolea score pour l'admin sur Cloudflare (D096, lot 1) : la part « avis » de site/evaluation.py (evaluer, etat_avis, ecarts)
// et comparer_avis d'admin/serveur.py. Ce qui ne dépend que de la fiche (critere(), avis officiel, fermeture, faits) est
// calculé par le Python au déploiement (instantane.py, « fiches ») ; les barèmes viennent du même instantané (« score »).
// Mêmes opérations dans le même ordre que le Python, pour les mêmes arrondis : tests croisés dans worker.test.mjs.

const N0 = 5;
const VIEUX_MOIS = 24;
const POIDS_CONFIANCE = 1.5;
const SECURITE_AVIS = ["roulis", "approche", "surete", "tenue"];
const BAISSE_SECURITE = 2.0, HAUSSES_SECURITE = 2;
const TENUE_AVIS = { derapages: "incertaine", bonne: "bonne" };
const PLANCHERS = new Set(["tenue|bonne"]);
const SEUIL_CONFORT = 3, CRANS_CONFORT = 2;
const ECART_ETOILES = 3.0;
const SEUIL_ADAPTE = 7.0, SEUIL_DECONSEILLE = 4.0;
const RAISON_AVIS = "avis officiels défavorables";
const ORDRE_ECARTS = { securite: 0, fait: 1, confort: 2, etoiles: 3 };

/** round() de Python : au plus près, et à égalité exacte (valeur binaire), vers le chiffre pair. */
export function arrondi(x, chiffres = 0) {
  if (x === null || x === undefined) return x;
  const exact = Math.abs(x).toFixed(60), virgule = exact.indexOf(".");
  const reste = exact.slice(virgule + 1 + chiffres);
  if (/^50*$/.test(reste)) {
    const tronque = Number(exact.slice(0, virgule + 1 + chiffres).replace(/\.$/, ""));
    const dernier = Number(exact[chiffres ? virgule + chiffres : virgule - 1]);
    const r = dernier % 2 === 0 ? tronque : tronque + 10 ** -chiffres;
    return Math.sign(x) * Number(r.toFixed(chiffres));
  }
  return Number(x.toFixed(chiffres));
}
const f1 = (x) => arrondi(x, 1).toFixed(1); // f"{x:.1f}"
const formatG = (x) => String(Number(x.toPrecision(6))); // f"{x:g}" pour des profondeurs en mètres

const liste = (v) => String(v ?? "").split(";").filter((x) => x && x !== "-");
const plusCite = (valeurs) => { // Counter(...).most_common(1)[0] : à égalité, la première rencontrée
  const n = new Map();
  for (const v of valeurs) n.set(v, (n.get(v) || 0) + 1);
  let meilleur, max = 0;
  for (const [v, c] of n) if (c > max) { meilleur = v; max = c; }
  return [meilleur, max];
};
const nombres = (texte) => (String(texte ?? "").match(/\d+(?:[.,]\d+)?/g) || []).map((x) => Number(x.replace(",", ".")));
const somme = (t) => t.reduce((s, x) => s + x, 0);

function ageMois(avis, aujourdhui) {
  const v = avis.visite || "";
  const an = Number.parseInt(v.slice(0, 4), 10), mois = Number.parseInt(v.slice(5, 7), 10);
  if (!/^\s*[+-]?\d+\s*$/.test(v.slice(0, 4)) || !/^\s*[+-]?\d+\s*$/.test(v.slice(5, 7))) return null;
  return (aujourdhui.getFullYear() - an) * 12 + aujourdhui.getMonth() + 1 - mois;
}

function poidsAvis(avis, aujourdhui) {
  const w = avis.confiance ? POIDS_CONFIANCE : 1.0;
  const age = ageMois(avis, aujourdhui);
  return age !== null && age > VIEUX_MOIS ? w * 0.5 : w;
}

export function criteresAvis(avis) {
  const c = { ...(avis.criteres || {}) };
  const t = TENUE_AVIS[(avis.faits || {}).tenue_experience];
  if (t && !("tenue" in c)) c.tenue = t;
  return c;
}

function poidsConditions(cle, note, avis) {
  const c = avis.conditions || {};
  if (cle !== "roulis" || (c.houle !== "forte" && c.force !== "tres_fort")) return 1.0;
  return note <= 5 ? 0.5 : note >= 8 ? 1.5 : 1.0;
}

function noteAvecAvis(S, cle, initiale, avis, aujourdhui, n0) {
  let notes = [];
  for (const a of avis) {
    const v = criteresAvis(a)[cle];
    const n = S.note_valeur[`${cle}|${v}`];
    if (n !== null && n !== undefined && !(PLANCHERS.has(`${cle}|${v}`) && initiale !== null && n < initiale)) {
      notes.push([n, poidsAvis(a, aujourdhui) * poidsConditions(cle, n, a), v]);
    }
  }
  if (initiale !== null && SECURITE_AVIS.includes(cle)) {
    if (notes.filter(([n]) => n > initiale).length < HAUSSES_SECURITE) notes = notes.filter(([n]) => n <= initiale);
    notes = notes.map(([n, w, v]) => [n, n < initiale ? w * BAISSE_SECURITE : w, v]);
  }
  if (!notes.length) return [null, null, 0];
  const s = somme(notes.map(([n, w]) => n * w)), p = somme(notes.map(([, w]) => w));
  const note = initiale === null || !n0 ? s / p : (n0 * initiale + s) / (n0 + p);
  return [note, plusCite(notes.map(([, , v]) => v))[0], notes.length];
}

function pondere(notes, poids) {
  const connus = Object.entries(poids).filter(([c]) => notes[c] !== null && notes[c] !== undefined);
  if (!connus.length) return [null, 0.0];
  return [somme(connus.map(([c, p]) => notes[c] * p)) / somme(connus.map(([, p]) => p)),
    somme(connus.map(([, p]) => p)) / somme(Object.values(poids))];
}

function nuit(F, notes) {
  if (F.nuit) return F.nuit;
  const r = notes.roulis ?? null, t = notes.tenue ?? null, ab = notes.abri_vent ?? null, ca = notes.calme ?? null;
  if ((r !== null && r <= 3) || (t !== null && t <= 3)) return "jour";
  if (r === null || t === null) return null;
  if (r >= 8 && t >= 8 && ab !== null && ab >= 8 && (ca === null || ca >= 6)) return "agreable";
  return "calme";
}

const libelle = (note) => (note === null ? "Pas encore de note" : note >= 9 ? "Excellent" : note >= 8 ? "Très bon" : note >= 7 ? "Bon"
  : note >= 5 ? "Correct" : "Mitigé");

/** evaluation.evaluer(a, avis, genre), `F` = la fiche de l'instantané : seulement ce que l'admin lit (note, critères). */
export function evaluer(S, F, avis, aujourdhui = new Date()) {
  const g = S.grilles[F.genre], mouillage = F.genre === "mouillage";
  const officiel = F.officiel;
  const plafondSurete = officiel ? S.plafond_surete[String(officiel.niveau)] ?? null : null;
  let abaisse = false;
  const crit = [], notes = {};
  for (const [cle, nom, groupe] of g.criteres) {
    let [v, n, origine, n0] = F.crit[cle] || [null, null, null, 0];
    const sansObjet = v !== null && n === null;
    let nb = 0;
    if (avis.length && !sansObjet) {
      const [n2, v2, k] = noteAvecAvis(S, cle, n, avis, aujourdhui, n0);
      nb = k;
      if (nb) { n = n2; v = v !== null ? v : v2; origine = origine || "avis"; }
    }
    if (cle === "surete" && plafondSurete !== null && !sansObjet && (n === null || n > plafondSurete)) {
      n = plafondSurete; v = "avis_officiel"; origine = "avis_officiel"; abaisse = true;
    }
    notes[cle] = n;
    crit.push({ cle, libelle: nom, groupe, valeur: v, origine, sans_objet: sansObjet, avis: nb,
      valeur_libelle: v === "avis_officiel" ? `Avis officiels : ${officiel.libelle.toLowerCase()}` : S.libelle_valeur[`${cle}|${v}`] ?? "Non renseigné",
      note: n === null ? null : arrondi(n, 1), etoiles: n === null ? null : arrondi(n) / 2 });
  }
  const applicables = new Set(crit.filter((c) => !c.sans_objet).map((c) => c.cle));
  const groupes = [], poidsGlobal = {};
  for (const [cleG, nom, poidsG, poids] of g.groupes) {
    const poidsA = Object.fromEntries(Object.entries(poids).filter(([c]) => applicables.has(c)));
    const noteG = Object.keys(poidsA).length ? pondere(notes, poidsA)[0] : null;
    groupes.push({ cle: cleG, libelle: nom, note: noteG === null ? null : arrondi(noteG, 1), poids: poidsG });
    const total = somme(Object.entries(poids).filter(([c]) => applicables.has(c)).map(([, p]) => p)) || 1;
    for (const [c, p] of Object.entries(poids)) if (applicables.has(c)) poidsGlobal[c] = poidsG * p / total;
  }
  const part = somme(Object.entries(poidsGlobal).filter(([c]) => notes[c] !== null).map(([, p]) => p)) / (somme(Object.values(poidsGlobal)) || 1);
  let note = pondere(Object.fromEntries(groupes.map((x) => [x.cle, x.note])), Object.fromEntries(groupes.map((x) => [x.cle, x.poids])))[0];
  const interdit = F.ferme !== null;
  const securiteConnus = Object.keys(g.groupes[0][3]).filter((c) => notes[c] !== null && notes[c] !== undefined).length;
  let plafond = null;
  if (interdit || securiteConnus < 2 || part < 0.25) {
    note = null;
  } else {
    for (const [c, seuil, maximum, raison] of g.plafonds) {
      if (notes[c] !== null && notes[c] !== undefined && notes[c] <= seuil && note > maximum) {
        note = maximum;
        plafond = c === "surete" && abaisse ? RAISON_AVIS : raison;
      }
    }
    note = arrondi(note, 1);
  }
  const usages = [], adapte = [], deconseille = [];
  for (const [cle, nom, exclusions, poidsU] of g.usages) {
    let raison = interdit ? g.raison_ferme : mouillage ? (cle === "nuit" && nuit(F, notes) === "jour" ? "mouillage de jour" : null)
      : (cle === "cyclonique" && F.abri_cyclonique === "non" ? "à quitter en cas d’alerte" : null);
    if (!raison) {
      const e = exclusions.find(([c, seuil]) => notes[c] !== null && notes[c] !== undefined && notes[c] <= seuil);
      raison = e ? (e[0] === "surete" && abaisse ? RAISON_AVIS : e[2]) : null;
    }
    const poids = Object.fromEntries(Object.entries(poidsU).filter(([c]) => applicables.has(c)));
    let [n, connue] = Object.keys(poids).length ? pondere(notes, poids) : [null, 0.0];
    n = raison || n === null || connue < 0.5 ? null : arrondi(n, 1);
    usages.push({ cle, libelle: nom, note: n, exclu: raison });
    if (raison) deconseille.push([nom, raison]);
    else if (n !== null && n < SEUIL_DECONSEILLE) deconseille.push([nom, "note basse"]);
    else if (n !== null && n >= SEUIL_ADAPTE) adapte.push(nom);
  }
  return { genre: F.genre, interdit, note, libelle: interdit ? F.ferme : libelle(note), part_connue: arrondi(part, 2), plafond, groupes,
    criteres: crit, nuit: mouillage ? nuit(F, notes) : null, usages, adapte, deconseille, nb_avis: avis.length };
}

function rangs(S, genre, cle) {
  return (S.grilles[genre].criteres.find((c) => c[0] === cle) || [])[3] || [];
}

/** evaluation.etat_avis : complete, confirme, ecart, conflit. */
export function etatAvis(S, cle, fiche, valeur, genre) {
  if (fiche === null || fiche === undefined) return "complete";
  const nv = (v) => S.note_valeur[`${cle}|${v}`] ?? 0;
  if (valeur === fiche || (PLANCHERS.has(`${cle}|${valeur}`) && nv(valeur) <= nv(fiche))) return "confirme";
  const r = rangs(S, genre, cle);
  if (!r.includes(fiche) || !r.includes(valeur)) return "ecart";
  if (SECURITE_AVIS.includes(cle) && r.indexOf(valeur) > r.indexOf(fiche)) return "conflit";
  return Math.abs(r.indexOf(valeur) - r.indexOf(fiche)) >= CRANS_CONFORT ? "conflit" : "ecart";
}

function faitsAvis(avis) { // evaluation.faits_avis, sans le prix (jamais un écart)
  const o = {};
  for (const champ of ["fond", "amarrage", "trajet_annexe", "profondeur"]) {
    const vals = [];
    for (const a of avis) {
      const f = a.faits || {};
      let v;
      if (champ === "profondeur") v = typeof f.profondeur_m === "number" && f.profondeur_m > 0 ? f.profondeur_m : null;
      else v = Array.isArray(f[champ]) ? [...f[champ]].sort().join(";") : f[champ];
      if (v !== null && v !== undefined && v !== "") vals.push(v);
    }
    if (!vals.length) continue;
    if (champ === "profondeur") {
      const bas = Math.min(...vals), haut = Math.max(...vals);
      o[champ] = bas === haut ? formatG(bas) : `${formatG(bas)}–${formatG(haut)}`;
    } else {
      o[champ] = plusCite(vals)[0];
    }
  }
  return o;
}

function plage(texte) {
  const n = nombres(texte);
  return n.length ? [Math.min(...n), Math.max(...n)] : null;
}

/** evaluation.ecarts(a, avis, genre) : ce que les avis publiés contredisent sur la fiche. */
export function ecarts(S, F, avis, aujourdhui = new Date()) {
  const recents = avis.filter((x) => (ageMois(x, aujourdhui) || 0) <= VIEUX_MOIS);
  const o = [];
  for (const [cle, nom, , valeurs] of S.grilles[F.genre].criteres) {
    const [v, n] = F.crit[cle] || [null, null];
    if (n === null || !valeurs.includes(v)) continue;
    const cites = recents.map((x) => criteresAvis(x)[cle])
      .filter((c) => valeurs.includes(c) && S.note_valeur[`${cle}|${c}`] !== null && S.note_valeur[`${cle}|${c}`] !== undefined);
    const groupes = [];
    if (SECURITE_AVIS.includes(cle)) {
      groupes.push(["securite", cites.filter((c) => S.note_valeur[`${cle}|${c}`] < n && !PLANCHERS.has(`${cle}|${c}`))]);
    } else {
      for (const sens of [1, -1]) {
        const loin = cites.filter((c) => (valeurs.indexOf(c) - valeurs.indexOf(v)) * sens >= CRANS_CONFORT);
        groupes.push(["confort", loin.length >= SEUIL_CONFORT ? loin : []]);
      }
    }
    for (const [type, l] of groupes) {
      if (!l.length) continue;
      const w = plusCite(l)[0];
      o.push({ cle, libelle: nom, type, valeur_fiche: v, fiche: S.libelle_valeur[`${cle}|${v}`] ?? v, valeur: w,
        avis: S.libelle_valeur[`${cle}|${w}`] ?? w, n: l.length });
    }
  }
  for (const [champ, v] of Object.entries(faitsAvis(recents))) {
    const actuel = F.faits[champ];
    if (F.remplis.includes(champ) || !actuel) continue;
    let contredit;
    if (champ === "fond" || champ === "amarrage") {
      const a = new Set(liste(actuel).map((x) => x.replace(/\?+$/, "")));
      contredit = !liste(v).some((x) => a.has(x.replace(/\?+$/, "")));
    } else if (champ === "profondeur") {
      const p = plage(actuel), r = plage(v);
      contredit = Boolean(p && r) && (r[0] > p[1] + 1 || r[1] < p[0] - 1);
    } else {
      contredit = v !== actuel;
    }
    if (contredit) {
      const texte = (x) => liste(x).map((y) => S.libelle_fait[`${champ}|${y}`] ?? y).join(", ") || String(x);
      const cleFait = champ === "profondeur" ? "profondeur_m" : champ;
      o.push({ cle: champ, libelle: S.nom_fait[champ] ?? champ, type: "fait", valeur_fiche: actuel, fiche: texte(actuel), valeur: v, avis: texte(v),
        n: recents.filter((x) => { const y = (x.faits || {})[cleFait]; return !(y === null || y === undefined || y === "" || (Array.isArray(y) && !y.length)); }).length });
    }
  }
  if (avis.length >= 3) {
    const note = evaluer(S, F, avis, aujourdhui).note;
    const moyenne = somme(avis.map((x) => x.note)) / avis.length;
    if (note !== null && Math.abs(moyenne * 2 - note) > ECART_ETOILES) {
      o.push({ cle: "etoiles", libelle: "Étoiles des marins et Portolea score", type: "etoiles", valeur_fiche: note, fiche: `score ${f1(note)}/10`,
        valeur: arrondi(moyenne, 1), avis: `${f1(moyenne)}/5 (${f1(moyenne * 2)}/10)`, n: avis.length });
    }
  }
  return o;
}

/** comparer_avis d'admin/serveur.py : chaque avis face à la fiche, note par critère et score avant → après. */
export function comparer(S, liste_, publies, aujourdhui = new Date()) {
  for (const x of liste_) {
    const F = S.fiches[x.ext_key];
    if (!F) continue;
    const moi = { id: x.id, note: x.note, visite: (x.visite || "").slice(0, 7), confiance: !["", "membre", null, undefined].includes(x.role),
      criteres: x.criteres || {}, conditions: x.conditions || {}, faits: x.faits || {} };
    const autres = (publies[x.ext_key] || []).filter((y) => y.id !== x.id);
    const avant = evaluer(S, F, autres, aujourdhui), apres = evaluer(S, F, [...autres, moi], aujourdhui);
    const na = Object.fromEntries(avant.criteres.map((c) => [c.cle, c.note])), np = Object.fromEntries(apres.criteres.map((c) => [c.cle, c.note]));
    const crits = {};
    for (const [cle, v] of Object.entries(criteresAvis(moi))) {
      if (!(cle in na)) continue;
      const vf = (F.crit[cle] || [null])[0];
      crits[cle] = { fiche: S.libelle_valeur[`${cle}|${vf}`] ?? vf, etat: etatAvis(S, cle, vf, v, F.genre), avant: na[cle], apres: np[cle] };
    }
    x.comparaison = { criteres: crits, score: [avant.note, apres.note] };
  }
}

/** ecarts_avis d'admin/serveur.py : tous les lieux qui ont des avis publiés, moins ce qui attend un nouvel avis. */
export function ecartsAvis(S, publies, aujourdhui = new Date()) {
  const o = [];
  for (const k of Object.keys(publies).sort()) {
    const F = S.fiches[k];
    if (!F) continue;
    for (const e of ecarts(S, F, publies[k], aujourdhui)) if (((S.arbitrages[k] || {})[e.cle] || 0) < e.n) o.push({ ...e, k });
  }
  return { ecarts: o.sort((a, b) => ORDRE_ECARTS[a.type] - ORDRE_ECARTS[b.type]) };
}
