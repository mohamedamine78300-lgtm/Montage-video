import {AbsoluteFill, useCurrentFrame, useVideoConfig, type EffectsProp} from 'remotion';
import {anamorphicLensFlare, CadrageVisage, CinematicTypography, CinemaVideo, doserPrisme, lutCinema, opticalHalation, OrganicHandheldRig, prismeActif, prismSpeedBlur, useLut, vibrationFlare, type NomLut, type Rampe, type Syllabe, type Trajectoire} from './effects';

export type DemoStudioProps = {
  source: string;
  depart: number;
  lut: NomLut | null;
  forceLut: number;
  halation: number;
  glow: number;
  flare: number;
  teinteFlare: 'bleu' | 'ambre';
  prisme: number;
  impacts: number[];
  rampes: Rampe[];
  camera: number;
  syllabes: Syllabe[];
  entree: 'punch' | 'masque';
  trajectoire: Trajectoire | null;
};

/** Banc d'essai : un rush à travers toute la chaîne. Sert aussi de modèle pour les montages. */
export const DemoStudio = (p: DemoStudioProps) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const table = useLut(p.lut);
  const dose = doserPrisme({frame, fps, impacts: p.impacts, rampes: p.rampes, force: p.prisme});
  // ordre d'une vraie prise de vue : optique, puis pellicule, puis étalonnage
  const effects: EffectsProp = [
    ...(prismeActif(dose) ? [prismSpeedBlur(dose)] : []),
    ...(p.flare ? [anamorphicLensFlare({intensite: p.flare * vibrationFlare(frame), teinte: p.teinteFlare})] : []),
    ...(p.halation || p.glow ? [opticalHalation({halation: p.halation, glow: p.glow})] : []),
    ...(table ? [lutCinema({table, force: p.forceLut})] : []),
  ];
  const video = <CinemaVideo source={p.source} depart={p.depart} effects={effects} />;
  const cadree = p.trajectoire ? <CadrageVisage trajectoire={p.trajectoire}>{video}</CadrageVisage> : video;
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      {p.camera ? <OrganicHandheldRig amplitude={0.5 * p.camera} rotation={0.25 * p.camera} secousse={0.7 * p.camera} impacts={p.impacts}>{cadree}</OrganicHandheldRig> : cadree}
      {p.syllabes.length ? <CinematicTypography syllabes={p.syllabes} entree={p.entree} visages={p.trajectoire?.visages} /> : null}
    </AbsoluteFill>
  );
};
