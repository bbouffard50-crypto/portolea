// Les CSV de relecture (data/review/*.csv) comme le module csv de Python les lit (DictReader) et les écrit (DictWriter :
// guillemets au besoin, fin de ligne \r\n), pour que l'admin en ligne réécrive un fichier octet pour octet comme le codespace.

/** Texte → [[champ, …], …] (lignes vides sautées, comme csv.reader dans DictReader). Écrits par Python : champs bien formés. */
const JETON = /(?:"((?:[^"]|"")*)"|([^,\r\n"]*))(,|\r\n|\n|\r|$)/y;
export function lignesCSV(texte) {
  const o = [];
  let ligne = [];
  JETON.lastIndex = 0;
  for (;;) { // jusqu'à la fin du texte ($) : un dernier champ vide après « , » compte
    const m = JETON.exec(texte);
    if (!m) throw new SyntaxError("CSV illisible.");
    const v = m[1] !== undefined ? m[1].replace(/""/g, '"') : m[2];
    ligne.push(v);
    if (m[3] !== ",") {
      if (!(ligne.length === 1 && v === "" && m[1] === undefined)) o.push(ligne);
      ligne = [];
      if (m[3] === "") break;
    }
  }
  return o;
}

/** {colonnes, lignes: [{colonne: valeur}]} ; un champ manquant vaut null (DictReader). */
export function lireCSV(texte) {
  const [colonnes = [], ...reste] = lignesCSV(texte);
  return { colonnes, lignes: reste.map((r) => Object.fromEntries(colonnes.map((c, i) => [c, i < r.length ? r[i] : null]))) };
}

const champCSV = (v) => {
  const s = v === null || v === undefined ? "" : String(v);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

/** DictWriter(colonnes, extrasaction="ignore") : en-tête puis lignes, \r\n. */
export function ecrireCSV(colonnes, lignes) {
  const l = (vals) => (vals.length === 1 && vals[0] === "" ? '""' : vals.map(champCSV).join(","));
  return [colonnes, ...lignes.map((r) => colonnes.map((c) => r[c] ?? ""))].map(l).join("\r\n") + "\r\n";
}

/** attributs_mouillage.corrections() / attributs_port.corrections() d'une ligne : colonnes du fondateur remplies, nettoyées. */
export const colonnesFondateur = (r) => Object.fromEntries(Object.entries(r)
  .filter(([k, v]) => v && v.trim() && !k.endsWith("_auto") && !["lieu", "nom", "zone"].includes(k)).map(([k, v]) => [k, v.trim()]));

const impair = (r) => { let n = 0; for (let i = r.indexOf('"'); i >= 0; i = r.indexOf('"', i + 1)) n++; return n % 2 === 1; };
const premierChamp = (r) => (r[0] === '"' ? lignesCSV(r)[0][0] : r.slice(0, (r.indexOf(",") + 1 || r.length + 1) - 1));

/** Un CSV de relecture, ligne brute par ligne brute : on ne relit (et ne réécrit) que les lignes touchées, les autres restent
 * telles quelles (sous les 10 ms de calcul d'un Worker gratuit ; un fichier écrit par Python se relit à l'identique). */
export class FichierCSV {
  constructor(texte) {
    const brut = (texte || "").split("\r\n");
    if (brut[brut.length - 1] === "") brut.pop();
    this.lignes = [];
    for (let i = 0; i < brut.length; i++) { // un champ entre guillemets peut contenir \r\n : recoller jusqu'à un nombre pair
      let r = brut[i];
      while (impair(r) && i + 1 < brut.length) r += "\r\n" + brut[++i];
      this.lignes.push(r);
    }
    this.colonnes = this.lignes.length ? lignesCSV(this.lignes[0])[0] : [];
  }

  get cles() { // première colonne de chaque ligne (null pour l'en-tête), calculée au premier besoin
    if (!this._cles) this._cles = this.lignes.map((r, i) => (i ? premierChamp(r) : null));
    return this._cles;
  }

  indice(cle) { // la ligne de `cle` : écrite par Python, elle commence par le champ tel qu'ecrireCSV l'écrit, puis « , »
    if (this._cles) return this._cles.indexOf(cle, 1);
    const debut = champCSV(cle) + ",";
    for (let i = 1; i < this.lignes.length; i++) if (this.lignes[i].startsWith(debut)) return i;
    return -1;
  }

  /** La ligne de `cle` en {colonne: valeur}, ou null. */
  ligne(cle) {
    const i = this.indice(cle);
    if (i < 1) return null;
    const r = lignesCSV(this.lignes[i])[0];
    return Object.fromEntries(this.colonnes.map((c, j) => [c, j < r.length ? r[j] : null]));
  }

  /** Remplace la ligne de `cle` par `obj` (null : la retire) ; nouvelle ligne : avant la première dont `rang(clé)` est plus grand. */
  poser(cle, obj, rang = () => Infinity) {
    const i = this.indice(cle);
    if (obj === null) {
      if (i > 0) { this.lignes.splice(i, 1); if (this._cles) this._cles.splice(i, 1); }
      return;
    }
    const r = ecrireCSV(this.colonnes, [obj]).split("\r\n").slice(1, -1).join("\r\n");
    if (i > 0) { this.lignes[i] = r; return; }
    const moi = rang(cle);
    let j = this.cles.findIndex((k, n) => n > 0 && rang(k) > moi);
    if (j < 0) j = this.lignes.length;
    this.lignes.splice(j, 0, r);
    this.cles.splice(j, 0, cle);
  }

  texte() { return this.lignes.length ? this.lignes.join("\r\n") + "\r\n" : ""; }
}
