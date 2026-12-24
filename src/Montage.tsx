import {loadFont} from '@remotion/google-fonts/Anton';
import {Audio, Video} from '@remotion/media';
import type {CSSProperties, ReactNode} from 'react';
import {AbsoluteFill, Easing, Img, interpolate, random, Sequence, staticFile, useCurrentFrame} from 'remotion';
import plans from './montage.json';

const {fontFamily} = loadFont('normal', {weights: ['400'], subsets: ['latin']});

export type MontageProps = {
  /** Mot incrusté dans la rafale d'yeux (vide = aucun texte). */
  mot: string;
  /** Musique de la vidéo d'inspiration. */
  musique: boolean;
};

/** 15,93 s : durée utile de l'inspiration, hors écran de fin TikTok. */
export const DUREE_MONTAGE = 478;

type Plan = (typeof plans)[number];
export type Point = [number, number];

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
export const MASQUE_4K = 'masque_4k.mp4';

/** Poussées de caméra [départ, arrivée], relevées sur l'inspiration puis adaptées aux rushs. */
const ZOOMS: Record<string, Point> = {
  silhouette: [1.02, 1.07],
  'visage-nuit': [1.04, 1.1],
  'profil-casque': [1.12, 1.03],
  foule: [1.1, 1.14],
  station: [1.02, 1.07],
  'roue-arriere': [1.02, 1.1],
  tunnel: [1.03, 1.16],
};
const MIROIR = new Set(['boutique']);

/** Noir et blanc (mélange de canaux) puis courbe de tons. */
const Etalonnage = ({id, canaux, courbe, children, style}: {id: string; canaux: number[]; courbe: number[]; children: ReactNode; style?: string}) => {
  const ligne = `${canaux.join(' ')} 0 0`;
  const table = courbe.join(' ');
  return (
    <AbsoluteFill>
      <svg width={0} height={0} style={{position: 'absolute'}}>
        <filter id={`etal-${id}`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
          <feColorMatrix type="matrix" values={`${ligne} ${ligne} ${ligne} 0 0 0 1 0`} />
          <feComponentTransfer>
            <feFuncR type="table" tableValues={table} />
            <feFuncG type="table" tableValues={table} />
            <feFuncB type="table" tableValues={table} />
          </feComponentTransfer>
        </filter>
      </svg>
      <AbsoluteFill style={{filter: `url(#etal-${id}) ${style ?? ''}`, overflow: 'hidden'}}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Cadre l'image sur un point (0-1) sans jamais découvrir les bords. */
export const cadrer = ([x, y]: Point, echelle: number): CSSProperties => {
  const borne = (p: number) => Math.min(0, Math.max(1 - echelle, 0.5 - p * echelle)) * 100;
  return {transformOrigin: '0 0', transform: `translate(${borne(x)}%, ${borne(y)}%) scale(${echelle})`};
};

export const Rush = ({source, depart}: {source: string; depart: number}) => (
  <Video muted src={staticFile(source)} trimBefore={depart} objectFit="cover" style={{width: '100%', height: '100%'}} />
);

const PlanSimple = ({plan}: {plan: Plan}) => {
  const frame = useCurrentFrame();
  const n = plan.fin - plan.debut;
  const [z0, z1] = ZOOMS[plan.id] ?? [1.02, 1.04];
  const echelle = interpolate(frame, [0, n - 1], [z0, z1], clamp);
  let effet = '';
  if (plan.id === 'visage-nuit') {
    // comme dans l'inspiration : le visage émerge du noir
    effet = `brightness(${interpolate(frame, [0, 13], [0.45, 1.7], clamp)}) blur(${interpolate(frame, [0, 6], [8, 0], clamp)}px)`;
  }
  if (plan.id === 'reflet') {
    effet = `brightness(${interpolate(frame, [0, 5, 9, n - 1], [0.35, 0.95, 0.95, 0.4], clamp)}) blur(${interpolate(frame, [0, 4, 9, n - 1], [22, 0, 0, 18], clamp)}px)`;
  }
  return (
    <Etalonnage id={plan.id} canaux={plan.canaux} courbe={plan.courbe} style={effet}>
      <AbsoluteFill style={{transform: `scale(${echelle}) scaleX(${MIROIR.has(plan.id) ? -1 : 1})`}}>
        <Rush source={plan.source} depart={plan.depart} />
      </AbsoluteFill>
    </Etalonnage>
  );
};

const SEUIL = [0, 0, 0, 0.05, 0.3, 0.7, 0.95, 1, 1];
const NEGATIF = [1, 0.95, 0.8, 0.5, 0.25, 0.1, 0, 0, 0];
const SOMBRE = [0, 0, 0.02, 0.1, 0.25, 0.5, 0.8, 1, 1];
const BRULE = [0, 0.05, 0.35, 0.8, 1, 1, 1, 1, 1];

/** Très gros plans sur le masque, 1 à 3 images chacun : mêmes coupes que la rafale d'yeux d'origine. */
const RAFALE: {de: number; n: number; img: number; point: Point; zoom: number; courbe: number[]; mot?: 'losange' | 'bandeau'}[] = [
  {de: 0, n: 2, img: 129, point: [0.487, 0.142], zoom: 7, courbe: NEGATIF, mot: 'losange'},
  {de: 2, n: 1, img: 90, point: [0.32, 0.272], zoom: 7, courbe: SEUIL, mot: 'bandeau'},
  {de: 3, n: 1, img: 111, point: [0.492, 0.339], zoom: 5, courbe: BRULE},
  {de: 4, n: 3, img: 137, point: [0.575, 0.145], zoom: 8, courbe: BRULE},
  {de: 7, n: 2, img: 62, point: [0.406, 0.172], zoom: 6, courbe: SOMBRE},
  {de: 9, n: 1, img: 83, point: [0.414, 0.55], zoom: 5, courbe: NEGATIF},
  {de: 10, n: 2, img: 97, point: [0.331, 0.294], zoom: 7, courbe: NEGATIF},
];

const Rafale = ({mot, canaux}: {mot: string; canaux: number[]}) => (
  <>
    {RAFALE.map((r) => (
      <Sequence key={r.de} from={r.de} durationInFrames={r.n} premountFor={30}>
        <Etalonnage id={`rafale-${r.de}`} canaux={canaux} courbe={r.courbe}>
          <AbsoluteFill style={cadrer(r.point, r.zoom)}>
            <Rush source={MASQUE_4K} depart={r.img} />
          </AbsoluteFill>
        </Etalonnage>
        {mot && r.mot ? (
          <AbsoluteFill style={{justifyContent: 'center', alignItems: 'center', mixBlendMode: 'difference', fontFamily, color: 'white', textTransform: 'uppercase'}}>
            {r.mot === 'losange' ? <div style={{position: 'absolute', width: 860, height: 860, border: '44px solid #ddd', transform: 'scaleX(1.35) rotate(45deg)'}} /> : null}
            <div style={r.mot === 'losange' ? {fontSize: 300, lineHeight: 1.1, padding: '0 50px', backgroundColor: '#ddd', color: 'black'} : {fontSize: 420, opacity: 0.55, whiteSpace: 'nowrap', letterSpacing: 30}}>{mot}</div>
          </AbsoluteFill>
        ) : null}
      </Sequence>
    ))}
  </>
);

/** Position de la bouche (0-1) toutes les 7 images, à partir de l'image 55 du rush. */
const BOUCHE: Point[] = ([[150, 137], [215, 165], [250, 200], [260, 204], [265, 198], [265, 208], [275, 216], [265, 217], [257, 222], [225, 182], [228, 138], [273, 130], [310, 130]] as Point[]).map(([x, y]) => [x / 640, y / 360]);
export const suivre = (img: number): Point => {
  const temps = BOUCHE.map((_, i) => 55 + i * 7);
  return [0, 1].map((axe) => interpolate(img, temps, BOUCHE.map((p) => p[axe]), clamp)) as Point;
};

const ZoomFinal = ({plan}: {plan: Plan}) => {
  const frame = useCurrentFrame();
  const n = plan.fin - plan.debut;
  const progression = interpolate(frame, [24, n - 6], [0, 1], {...clamp, easing: Easing.in(Easing.quad)});
  const echelle = interpolate(frame, [0, 30], [1.04, 1.12], clamp) * Math.exp(progression * Math.log(4.2));
  const [bx, by] = suivre(plan.depart + frame);
  const poids = interpolate(frame, [20, 48], [0, 1], clamp);
  const lumiere = interpolate(frame, [0, 6, 40, 58, n - 1], [0.7, 1, 1, 1.25, 0.05], clamp);
  return (
    <Etalonnage id={plan.id} canaux={plan.canaux} courbe={plan.courbe} style={`brightness(${lumiere})`}>
      <AbsoluteFill style={cadrer([0.5 + (bx - 0.5) * poids, 0.5 + (by - 0.5) * poids], echelle)}>
        <Rush source={MASQUE_4K} depart={plan.depart} />
      </AbsoluteFill>
    </Etalonnage>
  );
};

export const Finition = () => {
  const frame = useCurrentFrame();
  const dx = Math.floor(random(`x${frame}`) * 400);
  const dy = Math.floor(random(`y${frame}`) * 240);
  return (
    <>
      <AbsoluteFill style={{background: 'radial-gradient(ellipse at center, transparent 45%, rgba(0,0,0,0.6) 115%)'}} />
      <AbsoluteFill style={{overflow: 'hidden', mixBlendMode: 'overlay', opacity: 0.3}}>
        <Img src={staticFile('grain.png')} style={{position: 'absolute', left: -dx, top: -dy, width: 2400, height: 1350, maxWidth: 'none'}} />
      </AbsoluteFill>
    </>
  );
};

export const Montage = ({mot, musique}: MontageProps) => (
  <AbsoluteFill style={{backgroundColor: 'black'}}>
    {plans.map((plan) => (
      <Sequence key={plan.id} name={plan.id} from={plan.debut} durationInFrames={plan.fin - plan.debut} premountFor={30}>
        {plan.id === 'rafale' ? <Rafale mot={mot} canaux={plan.canaux} /> : plan.id === 'masque-final' ? <ZoomFinal plan={plan} /> : <PlanSimple plan={plan} />}
      </Sequence>
    ))}
    <Sequence durationInFrames={472} name="grain et vignettage">
      <Finition />
    </Sequence>
    {musique ? <Audio src={staticFile('musique.m4a')} volume={(f) => interpolate(f, [DUREE_MONTAGE - 14, DUREE_MONTAGE - 1], [1, 0], clamp)} /> : null}
  </AbsoluteFill>
);
