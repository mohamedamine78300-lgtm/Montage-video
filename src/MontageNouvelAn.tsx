import {loadFont} from '@remotion/google-fonts/ArchivoBlack';
import {Audio} from '@remotion/media';
import type {CSSProperties, ReactNode} from 'react';
import {AbsoluteFill, Easing, Img, interpolate, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {cadrer, Rush, type Point} from './Montage';
import plans from './montage-nouvelan.json';

const {fontFamily} = loadFont('normal', {weights: ['400'], subsets: ['latin']});

export type MontageNouvelAnProps = {
  /** Mot d'ouverture (seul texte de la vidéo), découpé en deux blocs : un par impact. */
  syllabes: [string, string];
  /** Musique prolongée et effets sonores mixés. */
  son: boolean;
};

export const DUREE_NOUVEL_AN = 900;

type Plan = (typeof plans)[number];
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
const CREME = '#fbeed6';
const ROUGE = '#f20505';

/** Images des impacts détectés avec Librosa (voir outils/mixage_nouvelan.py). */
const INTRO = [11, 45, 79];

/** Micro-mouvement [départ, arrivée], toujours sous 115 %. */
const ZOOMS: Record<string, Point> = {
  harbour: [1, 1.05],
  opera: [1, 1.03],
  dos: [1, 1.04],
  feux: [1.05, 1],
  electric: [1, 1.05],
  ensemble: [1.1, 1.06],
  trois: [1, 1.06],
  un: [1, 1.03],
  happy: [1.12, 1.03],
  new: [1.08, 1.02],
  year: [1.08, 1],
  foule: [1.02, 1.06],
  magic: [1, 1.05],
  onenight: [1.05, 1],
  final: [1, 1.04],
};
/** Où placer le visage : l'espace libre est du côté du regard. */
const CIBLES: Record<string, Point> = {ensemble: [0.42, 0.44]};

/** Zoom-punch de 115 % à 100 % calé sur l'impact. */
const usePunch = () => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return interpolate(spring({frame, fps, config: {damping: 18, stiffness: 320, mass: 0.6}}), [0, 1], [1.15, 1]);
};

const Etalonnage = ({plan, cle, children}: {plan: Plan; cle: string; children: ReactNode}) => (
  <AbsoluteFill>
    <svg width={0} height={0} style={{position: 'absolute'}}>
      <filter id={`nye-${cle}`} colorInterpolationFilters="sRGB" x="0" y="0" width="100%" height="100%">
        <feColorMatrix type="matrix" values={plan.matrice} />
        <feComponentTransfer>
          <feFuncR type="table" tableValues={plan.courbes[0]} />
          <feFuncG type="table" tableValues={plan.courbes[1]} />
          <feFuncB type="table" tableValues={plan.courbes[2]} />
        </feComponentTransfer>
      </filter>
    </svg>
    <AbsoluteFill style={{filter: `url(#nye-${cle})`, overflow: 'hidden'}}>{children}</AbsoluteFill>
  </AbsoluteFill>
);

/** Un bloc du grand mot, visible dès son impact. */
const Bloc = ({texte, style, couleur = CREME}: {texte: string; style: CSSProperties; couleur?: string}) => {
  const echelle = usePunch();
  return (
    <div style={{position: 'absolute', fontFamily, lineHeight: 0.95, whiteSpace: 'nowrap', color: couleur, textShadow: '0 0 30px rgba(255,225,170,0.35)', ...style, transform: `${style.transform ?? ''} scale(${echelle})`}}>
      {texte}
    </div>
  );
};

/** « SYD » à gauche, « NEY » à droite : le mot complet occupe toute la largeur. */
const GrandMot = ({syllabes, images, couleur}: {syllabes: [string, string]; images: number[]; couleur?: string}) => (
  <>
    {syllabes.map((s, i) => (
      <Sequence key={s} from={images[i]} name={`bloc ${s}`}>
        <Bloc texte={s} couleur={couleur} style={{fontSize: 350, top: 96, ...(i ? {left: '50.4%', transformOrigin: '0 50%'} : {right: '49.6%', transformOrigin: '100% 50%'})}} />
      </Sequence>
    ))}
  </>
);

/** Le mot passe derrière la silhouette puis tombe sous l'horizon pendant que la ville inversée descend. */
const Ouverture = ({plan, syllabes}: {plan: Plan; syllabes: [string, string]}) => {
  const frame = useCurrentFrame();
  const chute = interpolate(frame, [102, 119], [0, 520], {...clamp, easing: Easing.in(Easing.quad)});
  const ville = interpolate(frame, [107, 121], [-85, -28], {...clamp, easing: Easing.out(Easing.cubic)});
  const eclat = frame >= INTRO[2] && frame < INTRO[2] + 5;
  return (
    <AbsoluteFill style={{transform: `scale(${interpolate(frame, [0, 134], [1, 1.05], clamp)})`}}>
      <Etalonnage plan={plan} cle="ouv-fond">
        <Rush source={plan.source} depart={plan.depart} />
        <Sequence from={105} premountFor={30}>
          <AbsoluteFill style={{transform: `translateY(${ville}%) scaleY(-1)`, mixBlendMode: 'screen', maskImage: 'linear-gradient(to top, black 72%, transparent 92%)'}}>
            <Rush source="plans30s/skyline.mp4" depart={0} />
          </AbsoluteFill>
        </Sequence>
      </Etalonnage>
      <div style={{position: 'absolute', left: 0, top: 0, width: '100%', height: '50%', overflow: 'hidden'}}>
        <AbsoluteFill style={{transform: `translateY(${chute}px)`}}>
          <GrandMot syllabes={syllabes} images={INTRO} couleur={eclat ? ROUGE : CREME} />
        </AbsoluteFill>
      </div>
      <Etalonnage plan={plan} cle="ouv-devant">
        <Img src={staticFile(`devant3/${String(Math.min(frame, 134)).padStart(3, '0')}.webp`)} style={{width: '100%', height: '100%'}} />
      </Etalonnage>
    </AbsoluteFill>
  );
};

const PlanSimple = ({plan}: {plan: Plan}) => {
  const frame = useCurrentFrame();
  const n = plan.fin - plan.debut;
  const echelle = interpolate(frame, [0, n - 1], ZOOMS[plan.id] ?? [1.01, 1.03], clamp);
  let centre: Point = [0.5, 0.5];
  if (plan.visage) {
    const [vx, vy] = plan.visage.map((p) => interpolate(frame, [0, (n - 1) / 2, n - 1], p, clamp));
    const [cx, cy] = CIBLES[plan.id];
    centre = [vx + (0.5 - cx) / echelle, vy + (0.5 - cy) / echelle];
  }
  // flashs lumineux réservés aux deux moments forts : la première coupe et le drop
  const force = plan.id === 'happy' ? 0.9 : plan.id === 'harbour' ? 0.6 : 0;
  const flash = force ? interpolate(frame - (plan.id === 'harbour' ? 15 : 0), [-1, 0, 8], [0, force, 0], clamp) : 0;
  return (
    <>
      <Etalonnage plan={plan} cle={plan.id}>
        <AbsoluteFill style={cadrer(centre, echelle)}>
          <Rush source={plan.source} depart={plan.depart} />
        </AbsoluteFill>
      </Etalonnage>
      {flash ? <AbsoluteFill style={{background: 'radial-gradient(ellipse at 60% 40%, #fff6df, #ffb0a0)', opacity: flash, mixBlendMode: 'screen'}} /> : null}
    </>
  );
};

export const MontageNouvelAn = ({syllabes, son}: MontageNouvelAnProps) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <AbsoluteFill style={{opacity: interpolate(frame, [DUREE_NOUVEL_AN - 16, DUREE_NOUVEL_AN - 1], [1, 0], clamp)}}>
        {plans.map((plan) => (
          <Sequence key={plan.id} name={plan.id} from={plan.debut} durationInFrames={plan.fin - plan.debut} premountFor={30}>
            {plan.id === 'ouverture' ? <Ouverture plan={plan} syllabes={syllabes} /> : <PlanSimple plan={plan} />}
          </Sequence>
        ))}
      </AbsoluteFill>
      {son ? <Audio src={staticFile('mix30s.wav')} /> : null}
    </AbsoluteFill>
  );
};
