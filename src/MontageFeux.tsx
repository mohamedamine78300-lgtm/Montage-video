import {Audio} from '@remotion/media';
import {AbsoluteFill, interpolate, Sequence, staticFile, useCurrentFrame, type EffectsProp} from 'remotion';
import {anamorphicLensFlare, CadrageVisage, CinematicTypography, CinemaVideo, doserPrisme, opticalHalation, prismeActif, prismSpeedBlur, vibrationFlare, type Syllabe} from './effects';
import {cadrer, type Point} from './Montage';
import couple from './montage-feux-couple.json';
import plans from './montage-feux.json';

export type MontageFeuxProps = {
  /** Mot d'ouverture découpé en blocs, un par accord (vide = aucun texte). */
  syllabes: string[];
  son: boolean;
};

/** 20,6 s : durée utile de l'inspiration, avant le jingle TikTok. */
export const DUREE_FEUX = 618;

type Plan = (typeof plans)[number];
const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
/** Images des accords de l'ouverture (0,743 s et 1,701 s). */
const ACCORDS_TITRE = [22, 51];

/** zoom [départ, arrivée] sous 115 %, centre visé, flare. */
const REGLAGES: Record<string, {zoom: Point; centre: Point; flare?: ['bleu' | 'ambre', number]}> = {
  ouverture: {zoom: [1, 1.05], centre: [0.62, 0.5]},
  autoroute: {zoom: [1.05, 1], centre: [0.6, 0.45]},
  spectateur: {zoom: [1.02, 1.07], centre: [0.54, 0.45]},
  arche: {zoom: [1.06, 1.11], centre: [0.6, 0.4], flare: ['ambre', 0.25]},
  opera: {zoom: [1, 1.04], centre: [0.5, 0.45]},
  bouquet: {zoom: [1.02, 1.02], centre: [0.5, 0.45]},
  couple: {zoom: [1.06, 1.1], centre: [0.5, 0.5]},
  bleu: {zoom: [1.08, 1.13], centre: [0.72, 0.42]},
  lasers: {zoom: [1.05, 1], centre: [0.5, 0.5], flare: ['bleu', 0.35]},
  foule: {zoom: [1, 1.03], centre: [0.5, 0.45]},
  final: {zoom: [1.07, 1], centre: [0.7, 0.5], flare: ['ambre', 0.25]},
};

/** Les plans de temp/feux4k sont déjà étalonnés et accentués (outils/etalonner.py) : pas de LUT ici. */
const PlanFeux = ({plan}: {plan: Plan}) => {
  const frame = useCurrentFrame();
  const {zoom, centre, flare} = REGLAGES[plan.id];
  const n = plan.fin - plan.debut;
  // la lumière « respire » sur l'accord de chaque coupe, comme les éclats de l'inspiration
  const eclat = Math.exp(-frame / 7);
  const dose = doserPrisme({frame, impacts: plan.id === 'ouverture' ? ACCORDS_TITRE : [], force: 0.4});
  const effects: EffectsProp = [
    ...(prismeActif(dose) ? [prismSpeedBlur(dose)] : []),
    ...(flare ? [anamorphicLensFlare({intensite: flare[1] * vibrationFlare(frame), teinte: flare[0]})] : []),
    // dose légère : un halo trop fort voile l'image et mange le piqué
    opticalHalation({halation: 0.25, glow: 0.08 + 0.15 * eclat, seuil: 0.9}),
  ];
  const video = <CinemaVideo source={`feux4k/${plan.id}.mp4`} effects={effects} />;
  if (plan.id === 'couple') return <CadrageVisage trajectoire={couple} pousse={0.04}>{video}</CadrageVisage>;
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <AbsoluteFill style={cadrer(centre, interpolate(frame, [0, n - 1], zoom, clamp))}>{video}</AbsoluteFill>
    </AbsoluteFill>
  );
};

export const MontageFeux = ({syllabes, son}: MontageFeuxProps) => {
  const frame = useCurrentFrame();
  const mot: Syllabe[] = syllabes.map((texte, i) => ({texte, image: ACCORDS_TITRE[Math.min(i, 1)]}));
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <AbsoluteFill style={{opacity: interpolate(frame, [DUREE_FEUX - 26, DUREE_FEUX - 2], [1, 0], clamp)}}>
        {plans.map((plan) => (
          <Sequence key={plan.id} name={plan.id} from={plan.debut} durationInFrames={plan.fin - plan.debut} premountFor={30}>
            <PlanFeux plan={plan} />
          </Sequence>
        ))}
        {mot.length ? (
          <Sequence name="titre" durationInFrames={plans[0].fin}>
            <CinematicTypography syllabes={mot} taille={330} position={[0.5, 0.76]} />
          </Sequence>
        ) : null}
      </AbsoluteFill>
      {son ? <Audio src={staticFile('mix_feux.wav')} /> : null}
    </AbsoluteFill>
  );
};
