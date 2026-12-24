import {Audio} from '@remotion/media';
import type {CSSProperties} from 'react';
import {AbsoluteFill, interpolate, random, Sequence, staticFile, useCurrentFrame, type EffectsProp} from 'remotion';
import {CinematicTypography, CinemaVideo, doserPrisme, prismeActif, prismSpeedBlur, type Rampe} from './effects';
import {cadrer, type Point} from './Montage';
import donnees from './montage-variantes.json';

export type VarianteProps = {version: '1' | '2' | '3' | '4'; son: boolean};
type Transition = 'cut' | 'flash' | 'brulure' | 'whipG' | 'whipD' | 'zoom' | 'fondu' | 'film';
type Plan = {id: string; depart: number; debut: number; fin: number; coupe: number; transition: Transition; sortie: Transition | ''; zoom: number[]; centre: number[]};

export const dureeVariante = (v: VarianteProps['version']) => donnees[v].duree;

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
/** Flou de vitesse à cheval sur la coupe : il culmine sur la coupe elle-même. */
const DEMI = 4;
const rampe = (t: Transition | '', image: number): Rampe[] => {
  const base = {debut: image - DEMI, fin: image + DEMI};
  if (t === 'whipG' || t === 'whipD') return [{...base, angle: 0, force: 1.6}];
  if (t === 'zoom') return [{...base, force: 0.9}];
  if (t === 'film') return [{debut: image - 3, fin: image + 3, angle: 90, force: 1.3}];
  return [];
};

/** Glissement du cadre pendant un whip pan ; les bords restent couverts par le miroir. */
const glisse = (t: Transition | '', f: number): [number, number] => {
  const k = Math.sign(f + 0.01) * -1 * Math.max(0, 1 - Math.abs(f) / DEMI) ** 2;
  if (t === 'whipG') return [k * -6, 0];
  if (t === 'whipD') return [k * 6, 0];
  return [0, 0];
};

/** Les plans de temp/variantes sont déjà étalonnés, accentués et halotés (outils/selection_variantes.py). */
const PlanVariante = ({plan}: {plan: Plan}) => {
  const frame = useCurrentFrame();
  const n = plan.fin - plan.debut;
  const coupe = plan.coupe - plan.debut;
  const dose = doserPrisme({frame, rampes: [...(plan.debut ? rampe(plan.transition, 0) : []), ...rampe(plan.sortie, coupe)]});
  const effects: EffectsProp = prismeActif(dose) ? [prismSpeedBlur(dose)] : [];
  const punch = plan.transition === 'zoom' || plan.transition === 'flash' ? 0.06 * Math.exp(-frame / 2.5) : 0;
  const proche = frame < coupe / 2 ? glisse(plan.transition, frame) : glisse(plan.sortie, frame - coupe);
  const vitesse = Math.abs(proche[0]) / 100;
  // zoom total toujours sous 115 %
  const echelle = Math.min(1.15, interpolate(frame, [0, n - 1], plan.zoom, clamp) + punch + vitesse * 1.2);
  const [x, y] = plan.centre as Point;
  return (
    <AbsoluteFill style={{overflow: 'hidden', opacity: plan.transition === 'fondu' ? interpolate(frame, [0, 10], [0, 1], clamp) : 1}}>
      <AbsoluteFill style={cadrer([x + proche[0] / 100, y], echelle)}>
        <CinemaVideo source={`variantes/${plan.id}.mp4`} depart={plan.depart} effects={effects} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

/** Lumière qui voile la coupe : flash blanc bref, ou brûlure orangée de fin de bobine. */
const Lumiere = ({graine, type}: {graine: number; type: 'flash' | 'brulure'}) => {
  const frame = useCurrentFrame();
  if (type === 'flash') return <AbsoluteFill style={{backgroundColor: '#fff6e6', opacity: 0.8 * Math.exp(-frame / 1.7), mixBlendMode: 'screen'}} />;
  const cote = random(`cote${graine}`) > 0.5 ? 1 : 0;
  const x = interpolate(frame, [0, 11], cote ? [70, 112] : [30, -12]);
  const y = 20 + 60 * random(`y${graine}`);
  const fond: CSSProperties['background'] = [
    `radial-gradient(ellipse 38% 75% at ${x}% ${y}%, #fff3cf 0%, #ffb03a 30%, rgba(255,74,18,0.75) 58%, transparent 100%)`,
    `radial-gradient(ellipse 60% 40% at ${100 - x}% ${100 - y}%, rgba(255,40,60,0.7) 0%, transparent 100%)`,
  ].join(', ');
  return <AbsoluteFill style={{background: fond, opacity: interpolate(frame, [0, 2, 11], [1, 0.85, 0], clamp), mixBlendMode: 'screen'}} />;
};

/** Fenêtre de projecteur super 8 : coins ronds, perforation à gauche, léger tremblement d'entraînement. */
const Pellicule = ({children, sauts}: {children: React.ReactNode; sauts: number[]}) => {
  const frame = useCurrentFrame();
  const pas = Math.floor(frame / 2);
  const depuis = Math.min(...sauts.map((s) => (frame >= s ? frame - s : 99)));
  const saut = depuis < 5 ? [46, 26, -9, 4, 0][depuis] : 0;
  const dx = (random(`x${pas}`) - 0.5) * 3;
  const dy = (random(`y${pas}`) - 0.5) * 4 + saut;
  return (
    <AbsoluteFill style={{backgroundColor: '#050404'}}>
      <AbsoluteFill style={{transform: `translate(${dx}px, ${dy}px)`}}>
        <div style={{position: 'absolute', left: 78, right: 34, top: 26, bottom: 26, borderRadius: 46, overflow: 'hidden', boxShadow: '0 0 0 2px #5a2410, 0 0 22px 3px rgba(255,120,40,0.45)'}}>
          <div style={{position: 'absolute', left: -78, top: -26, width: 1920, height: 1080}}>{children}</div>
        </div>
        <div style={{position: 'absolute', left: -22, top: 430, width: 66, height: 220, borderRadius: 24, background: '#fff1d6', boxShadow: '0 0 26px 6px rgba(255,170,80,0.55)'}} />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

export const MontageVariante = ({version, son}: VarianteProps) => {
  const frame = useCurrentFrame();
  const d = donnees[version];
  const plans = d.plans as Plan[];
  const contenu = (
    <AbsoluteFill>
      {plans.map((p) => (
        <Sequence key={p.debut} name={p.id} from={p.debut} durationInFrames={p.fin - p.debut} premountFor={15}>
          <PlanVariante plan={p} />
        </Sequence>
      ))}
      {plans.map((p, i) =>
        p.transition === 'flash' || p.transition === 'brulure' ? (
          <Sequence key={p.debut} name={p.transition} from={p.debut} durationInFrames={12}>
            <Lumiere graine={i} type={p.transition} />
          </Sequence>
        ) : null,
      )}
      {d.titre.length ? (
        <Sequence name="titre" durationInFrames={plans[version === '2' ? 2 : 1].coupe}>
          <CinematicTypography syllabes={d.titre} taille={330} position={d.place as [number, number]} />
        </Sequence>
      ) : null}
    </AbsoluteFill>
  );
  return (
    <AbsoluteFill style={{backgroundColor: 'black'}}>
      <AbsoluteFill style={{opacity: interpolate(frame, [d.duree - 24, d.duree - 2], [1, 0], clamp)}}>
        {d.pellicule ? <Pellicule sauts={plans.filter((p) => p.transition === 'film').map((p) => p.debut)}>{contenu}</Pellicule> : contenu}
      </AbsoluteFill>
      {d.large ? (
        <>
          <div style={{position: 'absolute', top: 0, width: '100%', height: 131, backgroundColor: 'black'}} />
          <div style={{position: 'absolute', bottom: 0, width: '100%', height: 131, backgroundColor: 'black'}} />
        </>
      ) : null}
      {son ? <Audio src={staticFile(`mix_version_${version}.wav`)} /> : null}
    </AbsoluteFill>
  );
};
