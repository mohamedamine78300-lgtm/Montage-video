import {CinemaVideo, type SourceVideo} from './CinemaVideo';
import {creerEffet} from './effet';
import {FLOU, REDUIRE} from './gl';

export type HalationParams = {
  /** Halo rouge-orangé autour des hautes lumières (0-1). */
  halation?: number;
  /** Lueur diffuse neutre (0-1). */
  glow?: number;
  /** Luminance d'affichage à partir de laquelle la lumière déborde. */
  seuil?: number;
  /** Rayon du halo, en pixels pour une image de 1080 px de haut. */
  rayon?: number;
};

/**
 * Halation de pellicule 35 mm : la lumière traverse l'émulsion, rebondit sur le dos du film et réimpressionne
 * la couche rouge. Calcul en lumière linéaire, sur trois couches de flou, plus rouges à mesure qu'elles s'élargissent.
 */
export const opticalHalation = creerEffet<HalationParams>({
  nom: 'opticalHalation',
  defauts: {halation: 0.5, glow: 0.25, seuil: 0.85, rayon: 26},
  shaders: {
    flou: FLOU,
    reduire: REDUIRE,
    extraire: `
uniform sampler2D uImage; uniform vec2 uTexel; uniform float uSeuil;
void main() {
  vec3 s = vec3(0.0);
  for (int i = 0; i < 4; i++) {
    vec3 c = texture(uImage, vUv + uTexel * vec2(i % 2 == 0 ? -1.0 : 1.0, i < 2 ? -1.0 : 1.0)).rgb;
    // max(luma, 0.85 x canal le plus fort) : les néons et feux d'artifice très colorés comptent aussi
    float l = max(luma(c), 0.85 * max(c.r, max(c.g, c.b)));
    s += lineaire(c) * smoothstep(uSeuil - 0.04, min(uSeuil + 0.12, 1.0), l);
  }
  sortie = vec4(s * 0.25, 1.0);
}`,
    composer: `
uniform sampler2D uImage, uFin, uMoyen, uLarge; uniform float uHalation, uGlow;
void main() {
  vec4 s = texture(uImage, vUv);
  vec3 c = lineaire(s.rgb);
  vec3 a = texture(uFin, vUv).rgb, b = texture(uMoyen, vUv).rgb, d = texture(uLarge, vUv).rgb;
  // seule l'énergie lumineuse compte : la couche rouge du film réagit à toute lumière
  float ea = max(luma(a), 0.5 * a.r), eb = max(luma(b), 0.5 * b.r), ed = max(luma(d), 0.5 * d.r);
  vec3 halo = ea * vec3(1.0, 0.34, 0.10) * 0.45 + eb * vec3(1.0, 0.17, 0.035) * 0.75 + ed * vec3(1.0, 0.10, 0.02) * 0.45;
  vec3 lueur = b * 0.35 + d * 0.65;
  // fusion « écran » en linéaire : le halo se voit sur le sombre et ne brûle jamais les blancs
  vec3 r = 1.0 - (1.0 - min(c, 1.0)) * (1.0 - min(halo * uHalation * 1.5, 1.0)) * (1.0 - min(lueur * uGlow * 0.7, 1.0));
  sortie = vec4(affichage(r) * s.a, s.a);
}`,
  },
  dessiner: (m, {halation, glow, seuil, rayon}, {width, height}) => {
    const r = (rayon * height) / 1080;
    const fin = m.cible('fin', width / 4, height / 4);
    const moyen = m.cible('moyen', width / 8, height / 8);
    const large = m.cible('large', width / 16, height / 16);
    m.passe('extraire', {uImage: m.source, uTexel: [1 / width, 1 / height], uSeuil: seuil}, fin);
    m.flouter(fin, (r * 0.45) / 4, 'fin');
    m.passe('reduire', {uImage: fin.texture, uTexel: [0.5 / fin.largeur, 0.5 / fin.hauteur]}, moyen);
    m.flouter(moyen, (r * 1.6) / 8, 'moyen');
    m.passe('reduire', {uImage: moyen.texture, uTexel: [0.5 / moyen.largeur, 0.5 / moyen.hauteur]}, large);
    m.flouter(large, (r * 5) / 16, 'large');
    m.passe('composer', {uImage: m.source, uFin: fin.texture, uMoyen: moyen.texture, uLarge: large.texture, uHalation: halation, uGlow: glow}, {largeur: width, hauteur: height});
  },
});

export const OpticalHalation = ({source, depart, vitesse, style, ...p}: SourceVideo & HalationParams) => (
  <CinemaVideo source={source} depart={depart} vitesse={vitesse} style={style} effects={[opticalHalation(p)]} />
);
