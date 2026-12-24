import {noise2D} from '@remotion/noise';
import {useCurrentFrame} from 'remotion';
import {CinemaVideo, type SourceVideo} from './CinemaVideo';
import {creerEffet} from './effet';
import {FLOU, REDUIRE} from './gl';

export type FlareParams = {
  intensite?: number;
  teinte?: 'bleu' | 'ambre';
  seuil?: number;
  /** Longueur du trait, en fraction de la largeur. */
  longueur?: number;
};

const TEINTES = {bleu: [0.22, 0.5, 1], ambre: [1, 0.55, 0.2]} as const;

/**
 * Traits horizontaux d'objectif anamorphique. Ils partent des vraies lumières de l'image : sans point lumineux, rien
 * n'apparaît, et une grande zone claire (ciel, mur blanc) est ignorée.
 */
export const anamorphicLensFlare = creerEffet<FlareParams>({
  nom: 'anamorphicLensFlare',
  defauts: {intensite: 0.35, teinte: 'bleu', seuil: 0.88, longueur: 0.3},
  shaders: {
    flou: FLOU,
    reduire: REDUIRE,
    extraire: `
uniform sampler2D uImage; uniform vec2 uTexel; uniform float uSeuil;
void main() {
  float s = 0.0;
  for (int y = 0; y < 4; y++) for (int x = 0; x < 2; x++) {
    vec3 c = texture(uImage, vUv + uTexel * vec2(float(x) * 2.0 - 1.0, float(y) * 2.0 - 3.0)).rgb;
    float l = max(luma(c), 0.9 * max(c.r, max(c.g, c.b)));
    s += smoothstep(uSeuil - 0.03, min(uSeuil + 0.1, 1.0), l);
  }
  sortie = vec4(vec3(s / 8.0), 1.0);
}`,
    isoler: `
uniform sampler2D uImage, uVoisinage;
void main() {
  float v = texture(uVoisinage, vUv).r;
  sortie = vec4(vec3(texture(uImage, vUv).r * (1.0 - smoothstep(0.12, 0.5, v))), 1.0);
}`,
    composer: `
uniform sampler2D uImage, uTrait, uLong; uniform vec3 uTeinte; uniform float uIntensite;
void main() {
  vec4 s = texture(uImage, vUv);
  float coeur = texture(uTrait, vUv).r, fil = texture(uLong, vUv).r;
  // reflet fantôme : image inversée par rapport au centre, très discrète
  vec2 g = (0.5 - vUv) * 0.62 + 0.5;
  float fantome = texture(uTrait, g).r * (1.0 - smoothstep(0.2, 0.6, length(vUv - 0.5)));
  vec3 lum = uTeinte * (coeur * 1.1 + fil * 3.2) + mix(uTeinte, vec3(1.0), 0.6) * coeur * 0.35 + uTeinte.bgr * fantome * 0.12;
  vec3 r = 1.0 - (1.0 - min(lineaire(s.rgb), 1.0)) * exp(-lum * uIntensite);
  sortie = vec4(affichage(r) * s.a, s.a);
}`,
  },
  dessiner: (m, {intensite, teinte, seuil, longueur}, {width, height}) => {
    const lumieres = m.cible('lumieres', width / 4, height / 8);
    const voisinage = m.cible('voisinage', width / 32, height / 32);
    const trait = m.cible('trait', width / 4, height / 8);
    const tmp = m.cible('tmp', width / 4, height / 8);
    const long = m.cible('long', width / 4, height / 8);
    m.passe('extraire', {uImage: m.source, uTexel: [1 / width, 1 / height], uSeuil: seuil}, lumieres);
    m.passe('reduire', {uImage: lumieres.texture, uTexel: [2 / lumieres.largeur, 1 / lumieres.hauteur]}, voisinage);
    m.flouter(voisinage, 5, 'voisinage');
    m.passe('isoler', {uImage: lumieres.texture, uVoisinage: voisinage.texture}, tmp);
    // trois flous horizontaux de plus en plus longs, sans trou entre les prélèvements
    const pas = longueur / 6;
    m.passe('flou', {uImage: tmp.texture, uPas: [pas / 36, 0]}, long);
    m.passe('flou', {uImage: long.texture, uPas: [pas / 7, 0]}, trait);
    m.passe('flou', {uImage: trait.texture, uPas: [pas, 0]}, long);
    m.passe('composer', {uImage: m.source, uTrait: trait.texture, uLong: long.texture, uTeinte: TEINTES[teinte], uIntensite: intensite}, {largeur: width, hauteur: height});
  },
});

/** Vibration lente de l'intensité (±12 %), comme une optique réelle en mouvement. */
export const vibrationFlare = (frame: number, graine = 'flare') => 1 + 0.12 * noise2D(graine, frame / 14, 0);

export const AnamorphicLensFlare = ({source, depart, vitesse, style, intensite = 0.35, ...p}: SourceVideo & FlareParams) => {
  const frame = useCurrentFrame();
  return <CinemaVideo source={source} depart={depart} vitesse={vitesse} style={style} effects={[anamorphicLensFlare({...p, intensite: intensite * vibrationFlare(frame, source)})]} />;
};
