import {Audio} from '@remotion/media';
import type {ReactNode} from 'react';
import {AbsoluteFill, Easing, interpolate, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {cadrer, Finition, MASQUE_4K, Rush, suivre, type Point} from './Montage';
import plans from './montage-couleur.json';

export type MontageCouleurProps = {
  /** Musique de la vidéo d'inspiration. */
  musique: boolean;
};

/** 13,93 s : durée utile de l'inspiration, hors écran de fin TikTok. */
export const DUREE_COULEUR = 418;

type Plan = (typeof plans)[number];

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Mouvement de caméra [échelle de départ, d'arrivée], d'après l'inspiration. */
const ZOOMS: Record<string, Point> = {
  nuit: [1.12, 1.02],
  'visage-orange': [1.08, 1.1],
  station: [1.18, 1.04],
  masque: [1.12, 1.03],
  telephones: [1.16, 1.02],
  'roue-arriere': [1.03, 1.08],
  'tableau-de-bord': [1.02, 1.22],
  'reflet-final': [1.04, 1.12],
};
const VISION_NOCTURNE = new Set(['masque-yeux', 'station', 'masque', 'masque-bouche']);
const MIROIR = new Set(['boutique']);

/** Transfert de couleurs calculé par outils/selection_couleur.py ; halo en plus pour la vision nocturne. */
const Etalonnage = ({plan, halo, style, children}: {plan: Plan; halo: boolean; style?: string; children: ReactNode}) => {
  const [r, v, b] = plan.courbes;
  return (
    <AbsoluteFill>
      <svg width={0} height={0} style={{position: 'absolute'}}>
        <filter id={`coul-${plan.id}`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
          <feColorMatrix type="matrix" values={plan.matrice} />
          <feComponentTransfer result="image">
            <feFuncR type="table" tableValues={r} />
            <feFuncG type="table" tableValues={v} />
            <feFuncB type="table" tableValues={b} />
          </feComponentTransfer>
          {halo ? (
            <>
              <feComponentTransfer in="image" result="hautes">
                <feFuncR type="linear" slope={0.9} intercept={-0.3} />
                <feFuncG type="linear" slope={0.9} intercept={-0.3} />
                <feFuncB type="linear" slope={0.9} intercept={-0.3} />
              </feComponentTransfer>
              <feGaussianBlur in="hautes" stdDeviation={16} result="lueur" />
              <feBlend in="lueur" in2="image" mode="screen" />
            </>
          ) : null}
        </filter>
      </svg>
      <AbsoluteFill style={{filter: `url(#coul-${plan.id}) ${style ?? ''}`, overflow: 'hidden'}}>{children}</AbsoluteFill>
      {halo ? <AbsoluteFill style={{background: 'radial-gradient(ellipse at 45% 50%, transparent 35%, rgba(0,8,6,0.75) 105%)'}} /> : null}
    </AbsoluteFill>
  );
};

const PlanCouleur = ({plan}: {plan: Plan}) => {
  const frame = useCurrentFrame();
  const n = plan.fin - plan.debut;
  const [z0, z1] = ZOOMS[plan.id] ?? [1.02, 1.05];
  const echelle = interpolate(frame, [0, n - 1], [z0, z1], {...clamp, easing: Easing.out(Easing.quad)});

  let effet = '';
  if (plan.id === 'nuit') effet = `brightness(${interpolate(frame, [0, 26], [0, 1], clamp)})`;
  if (plan.id === 'reflet-final') effet = `brightness(${interpolate(frame, [0, 38, n - 1], [1.5, 1.5, 0], clamp)})`;

  // le recadrage sur la cagoule sombre fait baisser l'exposition : on la ramène à celle de l'inspiration
  if (plan.id === 'masque-yeux') effet = 'brightness(1.6)';
  if (plan.id === 'masque-bouche') effet = 'brightness(1.95)';

  // gros plans sur le masque : source 4K, cadrage qui suit les yeux ou la bouche
  let contenu: ReactNode;
  if (plan.id === 'masque-yeux' || plan.id === 'masque-bouche') {
    const [x, y] = suivre(plan.depart + frame);
    const yeux = plan.id === 'masque-yeux';
    const zoom = yeux ? interpolate(frame, [0, n - 1], [1.6, 1.95], clamp) : interpolate(frame, [0, n - 1], [3.6, 3.9], clamp);
    contenu = (
      <AbsoluteFill style={cadrer([x, yeux ? y - 0.2 : y], zoom)}>
        <Rush source={MASQUE_4K} depart={plan.depart} />
      </AbsoluteFill>
    );
  } else {
    contenu = (
      <AbsoluteFill style={{transform: `scale(${echelle}) scaleX(${MIROIR.has(plan.id) ? -1 : 1})`}}>
        <Rush source={plan.source} depart={plan.depart} />
      </AbsoluteFill>
    );
  }
  return (
    <Etalonnage plan={plan} halo={VISION_NOCTURNE.has(plan.id)} style={effet}>
      {contenu}
    </Etalonnage>
  );
};

export const MontageCouleur = ({musique}: MontageCouleurProps) => (
  <AbsoluteFill style={{backgroundColor: 'black'}}>
    {plans.map((plan) => (
      <Sequence key={plan.id} name={plan.id} from={plan.debut} durationInFrames={plan.fin - plan.debut} premountFor={30}>
        <PlanCouleur plan={plan} />
      </Sequence>
    ))}
    <Sequence durationInFrames={393} name="grain et vignettage">
      <Finition />
    </Sequence>
    {musique ? <Audio src={staticFile('musique2.m4a')} volume={(f) => interpolate(f, [DUREE_COULEUR - 14, DUREE_COULEUR - 1], [1, 0], clamp)} /> : null}
  </AbsoluteFill>
);
