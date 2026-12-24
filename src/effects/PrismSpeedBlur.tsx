import {interpolate, useCurrentFrame, useVideoConfig} from 'remotion';
import {CinemaVideo, type SourceVideo} from './CinemaVideo';
import {creerEffet} from './effet';

export type PrismParams = {
  /** Longueur du flou directionnel, en pixels pour 1080 px de haut. */
  directionnel?: number;
  /** Direction du flou, en degrés (0 = horizontal). */
  angle?: number;
  /** Flou radial depuis `centre` (0-1 ; 0.1 = déjà très visible). */
  radial?: number;
  /** Séparation RVB aux bords, en pixels pour 1080 px de haut. */
  aberration?: number;
  /** Centre optique (0-1), par exemple le visage : il reste net. */
  centre?: readonly [number, number];
};

export const prismSpeedBlur = creerEffet<PrismParams>({
  nom: 'prismSpeedBlur',
  defauts: {directionnel: 0, angle: 0, radial: 0, aberration: 0, centre: [0.5, 0.5]},
  shaders: {
    copie: `uniform sampler2D uImage; void main() { sortie = texture(uImage, vUv); }`,
    prisme: `
uniform sampler2D uImage; uniform vec2 uTaille, uDirection, uCentre; uniform float uRadial, uAberration;
vec2 miroir(vec2 p) { return 1.0 - abs(1.0 - mod(p, 2.0)); }
void main() {
  vec2 rayon = vUv - uCentre;
  float bord = length(rayon * vec2(uTaille.x / uTaille.y, 1.0));
  // le prisme sépare les canaux le long du rayon ; le centre reste propre
  vec2 separation = normalize(rayon + 1e-5) / uTaille * uAberration * smoothstep(0.05, 0.9, bord);
  // un prélèvement tous les 3 px de flou : le centre net coûte presque rien, les bords gardent toute la finesse
  float etendue = length(uDirection) + length(rayon * uTaille) * uRadial + 2.0 * length(separation * uTaille);
  int N = int(clamp(etendue / 3.0, 5.0, 28.0));
  float grain = bruit(gl_FragCoord.xy) - 0.5;
  vec4 somme = vec4(0.0); vec4 poids = vec4(0.0);
  for (int i = 0; i < N; i++) {
    float t = (float(i) + 0.5 + grain) / float(N) - 0.5;
    float w = 1.0 - 1.6 * t * t;
    vec2 p = vUv + uDirection / uTaille * t - rayon * uRadial * (t + 0.5);
    // spectre continu : rouge, vert et bleu se décalent progressivement
    vec4 r = texture(uImage, miroir(p + separation * (1.0 + t)));
    vec4 v = texture(uImage, miroir(p + separation * t));
    vec4 b = texture(uImage, miroir(p - separation * (1.0 - t)));
    somme += vec4(r.r * r.r, v.g * v.g, b.b * b.b, v.a) * w;
    poids += w;
  }
  somme /= poids;
  sortie = vec4(sqrt(somme.rgb), somme.a); // gamma 2 : proche du sRGB, bien plus rapide
}`,
  },
  dessiner: (m, {directionnel, angle, radial, aberration, centre}, {width, height}) => {
    const vers = {largeur: width, hauteur: height};
    if (!prismeActif({directionnel, radial, aberration})) return m.passe('copie', {uImage: m.source}, vers);
    const k = height / 1080;
    const a = (angle * Math.PI) / 180;
    m.passe('prisme', {
      uImage: m.source, uTaille: [width, height], uCentre: [centre[0], 1 - centre[1]], uRadial: radial, uAberration: aberration * k,
      uDirection: [Math.cos(a) * directionnel * k, -Math.sin(a) * directionnel * k],
    }, vers);
  },
});

/** Faux quand le prisme n'a rien à faire : le retirer alors de la chaîne évite une passe plein cadre. */
export const prismeActif = (p: PrismParams) => (p.directionnel ?? 0) >= 0.3 || (p.radial ?? 0) >= 0.0008 || (p.aberration ?? 0) >= 0.15;

/** Accélération : `force` 1 au milieu, avec un angle si la caméra file dans une direction (whip pan). */
export type Rampe = {debut: number; fin: number; force?: number; angle?: number};

/** Dose le prisme à l'image `frame` : pic instantané puis retombée sur chaque impact, cloche sur chaque accélération. */
export const doserPrisme = ({frame, fps = 30, impacts = [], rampes = [], force = 1}: {frame: number; fps?: number; impacts?: readonly number[]; rampes?: readonly Rampe[]; force?: number}): Required<Omit<PrismParams, 'centre'>> => {
  const choc = Math.max(0, ...impacts.map((i) => (frame >= i ? Math.exp(-((frame - i) / fps) * 11) : 0)));
  let directionnel = 0;
  let radial = 0.055 * choc;
  let aberration = 13 * choc;
  let angle = 0;
  for (const r of rampes) {
    if (frame < r.debut || frame > r.fin) continue;
    const c = Math.sin(Math.PI * interpolate(frame, [r.debut - 0.5, r.fin + 0.5], [0, 1])) ** 2 * (r.force ?? 1);
    if (r.angle === undefined) radial = Math.max(radial, 0.13 * c);
    else if (170 * c > directionnel) [directionnel, angle] = [170 * c, r.angle];
    aberration = Math.max(aberration, 9 * c);
  }
  return {directionnel: directionnel * force, radial: radial * force, aberration: aberration * force, angle};
};

export const PrismSpeedBlur = ({source, depart, vitesse, style, impacts, rampes, force, centre}: SourceVideo & {impacts?: readonly number[]; rampes?: readonly Rampe[]; force?: number; centre?: readonly [number, number]}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const dose = doserPrisme({frame, fps, impacts, rampes, force});
  return <CinemaVideo source={source} depart={depart} vitesse={vitesse} style={style} effects={prismeActif(dose) ? [prismSpeedBlur({...dose, centre})] : []} />;
};
