import {Audio} from '@remotion/media';
import {AbsoluteFill, interpolate, Sequence, staticFile, useCurrentFrame, type EffectsProp} from 'remotion';
import {CinematicTypography, CinemaVideo, doserPrisme, opticalHalation, prismeActif, prismSpeedBlur} from './effects';
import {cadrer, type Point} from './Montage';
import plans from './montage-paris.json';

export type MontageParisProps = {
  /** Mot d'ouverture découpé en blocs, un par temps fort (vide = aucun texte). */
  syllabes: string[];
  son: boolean;
};

/** 13,6 s : durée utile de l'inspiration, avant son jingle de fin. */
export const DUREE_PARIS = 408;

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
/** Images des temps forts du titre (0,77 s et 1,70 s). */
const TEMPS_TITRE = [23, 51];
/** Plans dont l'entrée reçoit un coup de prisme : le drop et la reprise. */
const IMPACTS = ['lustre', 'danse', 'final'];

/** Les plans de temp/paris sont déjà étalonnés et accentués (outils/etalonner.py) : pas de LUT ici. */
const PlanParis = ({plan}: {plan: (typeof plans)[number]}) => {
  const frame = useCurrentFrame();
  const n = plan.fin - plan.debut;
  const dose = doserPrisme({frame, impacts: IMPACTS.includes(plan.id) ? [0] : [], force: 0.5});
  const effects: EffectsProp = [
    ...(prismeActif(dose) ? [prismSpeedBlur(dose)] : []),
    opticalHalation({halation: 0.25, glow: 0.08 + 0.1 * Math.exp(-frame / 4), seuil: 0.9}),
  ];
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <AbsoluteFill style={cadrer(plan.centre as Point, interpolate(frame, [0, n - 1], plan.zoom, clamp))}>
        <CinemaVideo source={`paris/${plan.id}.mp4`} effects={effects} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const MontageParis = ({syllabes, son}: MontageParisProps) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <AbsoluteFill style={{opacity: interpolate(frame, [DUREE_PARIS - 20, DUREE_PARIS - 2], [1, 0], clamp)}}>
        {plans.map((plan) => (
          <Sequence key={plan.id} name={plan.id} from={plan.debut} durationInFrames={plan.fin - plan.debut} premountFor={15}>
            <PlanParis plan={plan} />
          </Sequence>
        ))}
        {syllabes.length ? (
          <Sequence name="titre" durationInFrames={plans[0].fin}>
            <CinematicTypography syllabes={syllabes.map((texte, i) => ({texte, image: TEMPS_TITRE[Math.min(i, 1)]}))} taille={330} position={[0.5, 0.27]} />
          </Sequence>
        ) : null}
      </AbsoluteFill>
      {son ? <Audio src={staticFile('mix_paris.wav')} /> : null}
    </AbsoluteFill>
  );
};
