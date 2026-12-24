import {loadFont} from '@remotion/google-fonts/ArchivoBlack';
import {Audio} from '@remotion/media';
import type {ReactNode} from 'react';
import {AbsoluteFill, Easing, Img, interpolate, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {cadrer, Rush, type Point} from './Montage';
import plans from './montage-voyage.json';

const {fontFamily} = loadFont('normal', {weights: ['400'], subsets: ['latin']});

export type MontageVoyageProps = {
  /** Grand mot de l'ouverture, une lettre à la fois. */
  mot: string;
  /** Petit titre de chaque plan (vide = aucun), dans l'ordre du montage. */
  titres: string[];
  /** Musique et effets sonores mixés. */
  son: boolean;
};

/** 15,2 s : durée utile de l'inspiration, avant le jingle TikTok. */
export const DUREE_VOYAGE = 456;

type Plan = (typeof plans)[number];
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Images où tombent les temps forts : un titre par temps. */
const TEMPS = [150, 186, 221, 256, 292, 327, 362, 398, 433];
/** Micro-mouvement [départ, arrivée], toujours sous 115 %. */
const ZOOMS: Record<string, Point> = {
  ouverture: [1, 1.05],
  wheelie: [1.06, 1.01],
  masque: [1, 1.04],
  foret: [1, 1.05],
  groupe: [1.06, 1.01],
  profil: [1.08, 1.12],
  station: [1, 1.05],
  boutique: [1.06, 1.11],
  tunnel: [1.04, 1.02],
  coucher: [1.05, 1],
};
/** Tiers où placer le visage : l'espace libre est du côté du regard. */
const CIBLES: Record<string, Point> = {masque: [0.64, 0.52], profil: [0.66, 0.36], boutique: [0.66, 0.38], tunnel: [0.36, 0.5]};
const MIROIR = new Set(['boutique']);
/** Position des titres, à l'écart des visages. */
const POSITIONS: Record<string, Point> = {masque: [0.24, 0.5], profil: [0.3, 0.5], boutique: [0.28, 0.5], tunnel: [0.77, 0.4], groupe: [0.4, 0.5], wheelie: [0.26, 0.5], coucher: [0.74, 0.5]};

const Etalonnage = ({plan, cle, children}: {plan: Plan; cle: string; children: ReactNode}) => (
  <AbsoluteFill>
    <svg width={0} height={0} style={{position: 'absolute'}}>
      <filter id={`voy-${cle}`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
        <feColorMatrix type="matrix" values={plan.matrice} />
        <feComponentTransfer>
          <feFuncR type="table" tableValues={plan.courbes[0]} />
          <feFuncG type="table" tableValues={plan.courbes[1]} />
          <feFuncB type="table" tableValues={plan.courbes[2]} />
        </feComponentTransfer>
      </filter>
    </svg>
    <AbsoluteFill style={{filter: `url(#voy-${cle})`, overflow: 'hidden'}}>{children}</AbsoluteFill>
  </AbsoluteFill>
);

/** Blanc pendant 3 images puis rouge, comme dans l'inspiration. */
const Titre = ({texte, position: [x, y]}: {texte: string; position: Point}) => {
  const frame = useCurrentFrame();
  const rouge = frame >= 3;
  const echelle = interpolate(frame, [0, 4], [1.12, 1], {...clamp, easing: Easing.out(Easing.cubic)});
  return (
    <div
      style={{
        position: 'absolute',
        left: `${x * 100}%`,
        top: `${y * 100}%`,
        transform: `translate(-50%, -50%) scale(${echelle})`,
        fontFamily,
        fontSize: 118,
        lineHeight: 1,
        whiteSpace: 'nowrap',
        color: rouge ? '#f20505' : '#f6ecf4',
        textShadow: rouge ? '0 0 14px rgba(255,20,10,0.55)' : '0 0 22px rgba(255,255,255,0.7)',
      }}
    >
      {texte}
    </div>
  );
};

const HORIZON = 0.5;

/** Lettres derrière la silhouette, puis chute sous l'horizon pendant que la ville inversée descend. */
const Ouverture = ({plan, mot}: {plan: Plan; mot: string}) => {
  const frame = useCurrentFrame();
  const chute = interpolate(frame, [102, 119], [0, 520], {...clamp, easing: Easing.in(Easing.quad)});
  const ville = interpolate(frame, [107, 121], [-85, -28], {...clamp, easing: Easing.out(Easing.cubic)});
  const echelle = interpolate(frame, [0, 134], ZOOMS.ouverture, clamp);
  const lettres = [...mot];
  return (
    <AbsoluteFill style={{transform: `scale(${echelle})`}}>
      <Etalonnage plan={plan} cle="ouv-fond">
        <Rush source={plan.source} depart={plan.depart} />
        <Sequence from={105} premountFor={30}>
          <AbsoluteFill
            style={{
              transform: `translateY(${ville}%) scaleY(-1)`,
              mixBlendMode: 'screen',
              filter: 'brightness(0.8) contrast(1.15)',
              maskImage: 'linear-gradient(to top, black 72%, transparent 92%)',
            }}
          >
            <Rush source={plan.source} depart={440} />
          </AbsoluteFill>
        </Sequence>
      </Etalonnage>
      <div style={{position: 'absolute', left: 0, top: 0, width: '100%', height: `${HORIZON * 100}%`, overflow: 'hidden'}}>
        {lettres.map((l, i) => {
          const debut = Math.round(11 + i * 8.84);
          return frame < debut ? null : (
            <div
              key={i}
              style={{
                position: 'absolute',
                left: `${((i + 0.5) / lettres.length) * 92 + 4}%`,
                top: 72 + chute,
                transform: 'translateX(-50%)',
                fontFamily,
                fontSize: 400,
                lineHeight: 0.95,
                color: '#fbeed6',
                opacity: interpolate(frame, [debut, debut + 2], [0.75, 1], clamp),
                textShadow: '0 0 30px rgba(255,225,170,0.35)',
              }}
            >
              {l}
            </div>
          );
        })}
      </div>
      <Etalonnage plan={plan} cle="ouv-devant">
        <Img src={staticFile(`devant3/${String(Math.min(frame, 134)).padStart(3, '0')}.webp`)} style={{width: '100%', height: '100%'}} />
      </Etalonnage>
    </AbsoluteFill>
  );
};

const PlanVoyage = ({plan}: {plan: Plan}) => {
  const frame = useCurrentFrame();
  const n = plan.fin - plan.debut;
  const echelle = interpolate(frame, [0, n - 1], ZOOMS[plan.id], clamp);
  let centre: Point = [0.5, 0.5];
  if (plan.visage) {
    const [vx, vy] = plan.visage.map((p) => interpolate(frame, [0, (n - 1) / 2, n - 1], p, clamp));
    const [cx, cy] = CIBLES[plan.id];
    const x = MIROIR.has(plan.id) ? 1 - vx : vx;
    centre = [x + (0.5 - cx) / echelle, vy + (0.5 - cy) / echelle];
  }
  // seul flash du montage : le passage de la nuit au plein jour
  const flash = plan.id === 'wheelie' ? interpolate(frame, [0, 6], [0.75, 0], clamp) : 0;
  return (
    <>
      <Etalonnage plan={plan} cle={plan.id}>
        <AbsoluteFill style={cadrer(centre, echelle)}>
          <AbsoluteFill style={{transform: MIROIR.has(plan.id) ? 'scaleX(-1)' : undefined}}>
            <Rush source={plan.source} depart={plan.depart} />
          </AbsoluteFill>
        </AbsoluteFill>
      </Etalonnage>
      {flash ? <AbsoluteFill style={{background: 'radial-gradient(ellipse at 50% 35%, #fff6df, #ffdca0)', opacity: flash, mixBlendMode: 'screen'}} /> : null}
    </>
  );
};

export const MontageVoyage = ({mot, titres, son}: MontageVoyageProps) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <AbsoluteFill style={{opacity: interpolate(frame, [DUREE_VOYAGE - 11, DUREE_VOYAGE - 1], [1, 0], clamp)}}>
        {plans.map((plan, i) => (
          <Sequence key={plan.id} name={plan.id} from={plan.debut} durationInFrames={plan.fin - plan.debut} premountFor={30}>
            {i === 0 ? <Ouverture plan={plan} mot={mot} /> : <PlanVoyage plan={plan} />}
            {i > 0 && titres[i - 1] ? (
              <Sequence from={TEMPS[i - 1] - plan.debut} name={`titre ${titres[i - 1]}`}>
                <Titre texte={titres[i - 1]} position={POSITIONS[plan.id] ?? [0.5, 0.5]} />
              </Sequence>
            ) : null}
          </Sequence>
        ))}
      </AbsoluteFill>
      {son ? <Audio src={staticFile('mix3.wav')} /> : null}
    </AbsoluteFill>
  );
};
