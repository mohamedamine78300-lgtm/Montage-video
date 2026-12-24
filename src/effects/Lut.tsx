import {useEffect, useState} from 'react';
import {cancelRender, continueRender, delayRender, staticFile} from 'remotion';
import {creerEffet} from './effet';

export type NomLut = 'Kodak_2383_Cinema' | 'Teal_Orange_Blockbuster' | 'Clean_Vlog_Natural' | 'Moody_Dark_Travel' | 'Golden_Hour_Warm' | 'Vif_Cinema_HD';
export type TableLut = {nom: string; taille: number; valeurs: Float32Array};

const cache = new Map<string, Promise<TableLut>>();

const lireCube = (nom: string, texte: string): TableLut => {
  const taille = Number(/LUT_3D_SIZE\s+(\d+)/.exec(texte)?.[1]);
  const lignes = texte.split(/\r?\n/).filter((l) => /^\s*[-\d.]/.test(l));
  if (!taille || lignes.length !== taille ** 3) throw new Error(`LUT ${nom} invalide (${lignes.length} lignes)`);
  const valeurs = new Float32Array(taille ** 3 * 4);
  lignes.forEach((l, i) => valeurs.set([...l.trim().split(/\s+/).map(Number), 1], i * 4));
  return {nom, taille, valeurs};
};

/** Charge temp/luts/<nom>.cube (publié par outils/luts.py) ; le rendu attend la fin du chargement. */
export const useLut = (nom: NomLut | (string & {}) | null): TableLut | null => {
  const [table, setTable] = useState<TableLut | null>(null);
  useEffect(() => {
    if (!nom) return setTable(null);
    const attente = delayRender(`LUT ${nom}`);
    if (!cache.has(nom)) {
      cache.set(nom, fetch(staticFile(`luts/${nom}.cube`)).then(async (r) => {
        if (!r.ok) throw new Error(`LUT ${nom} absente : lancer .venv/bin/python outils/luts.py`);
        return lireCube(nom, await r.text());
      }));
    }
    let actif = true;
    cache.get(nom)!.then((t) => {
      if (actif) setTable(t);
      continueRender(attente);
    }).catch((e) => {
      cache.delete(nom);
      cancelRender(e);
    });
    return () => {
      actif = false;
      continueRender(attente);
    };
  }, [nom]);
  return nom && table?.nom === nom ? table : null;
};

const envoyees = new WeakMap<object, {texture: WebGLTexture; nom: string}>();

/** Étalonnage par LUT 3D ; `force` (0-1) dose le look. */
export const lutCinema = creerEffet<{table: TableLut; force?: number}>({
  nom: 'lutCinema',
  defauts: {table: {nom: '', taille: 0, valeurs: new Float32Array()}, force: 1},
  cle: (p) => `${p.table.nom}-${p.force}`,
  shaders: {
    lut: `
uniform sampler2D uImage; uniform sampler3D uLut; uniform float uTaille, uForce;
void main() {
  vec4 s = texture(uImage, vUv);
  vec3 c = s.a > 0.0 ? s.rgb / s.a : vec3(0.0);
  vec3 g = texture(uLut, (clamp(c, 0.0, 1.0) * (uTaille - 1.0) + 0.5) / uTaille).rgb;
  // tramage d'un demi-niveau : pas de bandes dans les ciels et les ombres
  sortie = vec4(clamp(mix(c, g, uForce) + (bruit(gl_FragCoord.xy) - 0.5) / 255.0, 0.0, 1.0) * s.a, s.a);
}`,
  },
  dessiner: (m, {table, force}, {width, height}) => {
    const {gl} = m;
    let e = envoyees.get(m);
    gl.activeTexture(gl.TEXTURE5);
    if (e?.nom !== table.nom) {
      e = {texture: e?.texture ?? gl.createTexture()!, nom: table.nom};
      gl.bindTexture(gl.TEXTURE_3D, e.texture);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_R, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_3D, k, v);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
      gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGBA16F, table.taille, table.taille, table.taille, 0, gl.RGBA, gl.FLOAT, table.valeurs);
      envoyees.set(m, e);
    }
    gl.bindTexture(gl.TEXTURE_3D, e!.texture);
    m.entier('lut', 'uLut', 5);
    m.passe('lut', {uImage: m.source, uTaille: table.taille, uForce: force}, {largeur: width, hauteur: height});
    gl.activeTexture(gl.TEXTURE5);
    gl.bindTexture(gl.TEXTURE_3D, null);
    gl.activeTexture(gl.TEXTURE0);
  },
});
