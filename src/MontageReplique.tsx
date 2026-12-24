import {Audio} from '@remotion/media';
import {AbsoluteFill, interpolate, interpolateColors, random, Sequence, staticFile, useCurrentFrame} from 'remotion';
import {CinemaVideo} from './effects';

/** Réplique image par image : 24 i/s, comme la référence. Les plans sont étalonnés dans outils/selection_replique.py. */
export const FPS_REPLIQUE = 24;
export const DUREE_REPLIQUE = 682;
const FIN_ACTION = 489;
const FINAL = 585;

/** Version courte (outils/selection_courte.py) : 16 temps de musique et la fin silencieuse sont retirés. */
export const DUREE_COURTE = 408;
const COURTE = {raccord: 289, saut: 177, action: 312, reprise: 336};
/** Image de la référence correspondant à une image de la version courte. */
const versReference = (n: number) => (n < COURTE.raccord ? n : n < COURTE.reprise ? n + COURTE.saut : n - COURTE.reprise + FINAL);

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Images où la référence montre la fenêtre de projecteur super 8 (bornes incluses). */
const FENETRES = [[0, 3], [33, 70], [100, 119], [145, 162], [228, 239], [255, 264], [268, 269], [303, 314], [365, 386], [410, 431]];

type Flash = {cote: 'gauche' | 'droite' | 'bas' | 'moitie'; force: number; bord?: number; teinte?: string};
const FLASHS: Record<number, Flash> = {
  3: {cote: 'droite', force: 0.35, bord: 40, teinte: '#ffb27a'},
  4: {cote: 'bas', force: 1, bord: 38, teinte: '#ff5a6e'},
  298: {cote: 'droite', force: 1, bord: 45, teinte: '#ffc3c8'},
  299: {cote: 'gauche', force: 1, bord: 25},
  315: {cote: 'gauche', force: 0.97, bord: 10},
  366: {cote: 'gauche', force: 0.95, bord: 20},
  387: {cote: 'droite', force: 1, bord: 25, teinte: '#ffd2cf'},
  414: {cote: 'moitie', force: 0.6},
  416: {cote: 'gauche', force: 0.95, bord: 20},
  421: {cote: 'gauche', force: 0.95, bord: 20},
  432: {cote: 'droite', force: 1, bord: 30, teinte: '#ffb9c4'},
  466: {cote: 'droite', force: 0.95, bord: 32},
  488: {cote: 'droite', force: 0.78, bord: 50},
};
const BRULURES: Record<number, 'horizontale' | 'verticale'> = {209: 'horizontale', 265: 'horizontale', 288: 'verticale', 399: 'verticale', 442: 'horizontale'};
/** Reflets d'objectif : force selon l'image. */
const REFLETS: Record<number, [number, number, number]> = {113: [0.65, 13, 0], 114: [0.8, 14, 0], 115: [1, 15, 0], 184: [0.5, 46, 8], 185: [0.65, 52, 6], 186: [0.4, 58, 4]};

const LumiereFlash = ({flash}: {flash: Flash}) => {
  const {cote, force, bord = 30, teinte = '#ffffff'} = flash;
  if (cote === 'moitie') return <AbsoluteFill style={{top: '62%', height: '38%', backgroundColor: '#fff', opacity: force, mixBlendMode: 'screen'}} />;
  const angle = {gauche: 270, droite: 90, bas: 180}[cote];
  const dur = cote === 'droite' && force < 0.9 && bord === 50 ? 4 : 28;
  return (
    <AbsoluteFill
      style={{opacity: force, mixBlendMode: 'screen', background: `linear-gradient(${angle}deg, ${dur === 4 ? 'transparent' : teinte + '30'} 0%, ${dur === 4 ? 'transparent' : teinte + '90'} ${bord}%, #fff ${bord + dur}%, #fff 100%)`}}
    />
  );
};

/** Bande de pellicule qui fond : émulsion rose et jaune, craquelures, puis bord carbonisé orangé. */
const Brulure = ({sens, graine}: {sens: 'horizontale' | 'verticale'; graine: number}) => {
  const vertical = sens === 'verticale';
  const l = vertical ? 1080 : 1920;
  const h = vertical ? 1920 : 1080;
  const bord = vertical ? 0.45 * h : 0.53 * h;
  const pts = Array.from({length: 97}, (_, i) => `${((i * l) / 96).toFixed(0)},${(bord + (random(`b${graine}${i}`) - 0.5) * 9).toFixed(1)}`);
  return (
    <>
    <AbsoluteFill style={{mixBlendMode: 'screen'}}>
      <svg
        viewBox={`0 0 ${l} ${h}`}
        style={{position: 'absolute', width: l, height: h, left: vertical ? 0 : 0, top: 0, transformOrigin: '0 0', transform: vertical ? 'translateY(1080px) rotate(-90deg)' : undefined}}
      >
        <defs>
          <linearGradient id="emulsion" x1="0" x2="1" y1="0.2" y2="0.6">
            <stop offset="0" stopColor="#d2609a" />
            <stop offset="0.45" stopColor="#ea9a8c" />
            <stop offset="0.8" stopColor="#f3d27a" />
            <stop offset="1" stopColor="#f0c860" />
          </linearGradient>
          <linearGradient id="braise" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor="#ffb63c" />
            <stop offset="0.16" stopColor="#c8421c" />
            <stop offset="0.45" stopColor="#6a2226" />
            <stop offset="1" stopColor="#5a2428" />
          </linearGradient>
          <filter id="craquelures" x="0" y="0" width="1" height="1">
            <feTurbulence type="turbulence" baseFrequency="0.03 0.022" numOctaves={3} seed={graine} />
            <feColorMatrix values="0 0 0 0 1  0 0 0 0 0.92  0 0 0 0 0.75  -9 0 0 0 1.15" />
          </filter>
        </defs>
        <rect width={l} height={bord} fill="url(#emulsion)" />
        <rect width={l} height={bord} filter="url(#craquelures)" opacity={0.5} />
        <rect y={bord} width={l} height={h - bord} fill="url(#braise)" />
      </svg>
    </AbsoluteFill>
    {/* bord carbonisé : en mode normal, au-dessus de la lumière */}
    <svg viewBox={`0 0 ${l} ${h}`} style={{position: 'absolute', width: l, height: h, left: 0, top: 0, transformOrigin: '0 0', transform: vertical ? 'translateY(1080px) rotate(-90deg)' : undefined}}>
      <polyline points={pts.join(' ')} fill="none" stroke="#ffb443" strokeWidth={20} opacity={0.75} />
      <polyline points={pts.join(' ')} fill="none" stroke="#5a1c0c" strokeWidth={8} strokeLinejoin="round" />
    </svg>
    </>
  );
};

const Reflet = ({force, x, y}: {force: number; x: number; y: number}) => (
  <AbsoluteFill style={{mixBlendMode: 'screen', opacity: force}}>
    <AbsoluteFill style={{background: `radial-gradient(circle at ${x}% ${y}%, #ffffff 0%, rgba(190,200,255,0.75) 5%, rgba(80,70,190,0.45) 18%, rgba(30,30,120,0.25) 45%, transparent 75%)`}} />
    {[28, 62, 96, 140, 168].map((a, i) => (
      <div
        key={a}
        style={{position: 'absolute', left: `${x}%`, top: `${y}%`, width: [700, 1500, 620, 500, 420][i], height: 16, marginTop: -8, transformOrigin: '0 50%', transform: `rotate(${a}deg)`, filter: 'blur(5px)', background: 'linear-gradient(90deg, #fff, rgba(170,180,255,0.5) 35%, transparent)'}}
      />
    ))}
  </AbsoluteFill>
);

/** Fenêtre super 8 : bords noirs irréguliers, coins ronds, perforation à gauche, tremblement d'entraînement. */
const Fenetre = ({frame}: {frame: number}) => {
  const dx = (random(`fx${frame}`) - 0.5) * 7;
  const dy = (random(`fy${frame}`) - 0.5) * 7;
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: 74 + dx, right: 46 - dx, top: 20 + dy, bottom: 20 - dy, borderRadius: 34, boxShadow: '0 0 0 200px #0d0b10, inset 0 0 22px 7px rgba(13,11,16,0.8)'}} />
      <div style={{position: 'absolute', left: -40 + dx, top: 405 + dy, width: 112, height: 290, borderRadius: 26, background: '#0d0b10', border: '2px solid rgba(255,205,185,0.4)', boxShadow: '0 0 10px rgba(255,140,110,0.25)'}} />
    </AbsoluteFill>
  );
};

/** Le carton à logo de la référence devient un médaillon tiré des rushs : même taille, mêmes images-clés, aucun texte. */
const Medaillon = ({courte}: {courte: boolean}) => {
  const n = useCurrentFrame();
  const f = courte ? versReference(n + COURTE.action) : n + FIN_ACTION;
  const fin = courte ? versReference(DUREE_COURTE) : DUREE_REPLIQUE;
  // la fin de la référence défile à 30 i/s : ses images-clés sont converties en secondes
  const s = ((f - FINAL) / FPS_REPLIQUE) * 30;
  const final = f >= FINAL;
  const taille = final ? interpolate(s, [0, 4, 7, 9, 12], [268, 288, 300, 252, 272], clamp) : 236;
  const couleur = final ? interpolate(s, [10, 24, 76, 87], [0, 1, 1, 0], clamp) : 0;
  return (
    <AbsoluteFill style={{backgroundColor: interpolateColors(final ? 1 : 0, [0, 1], ['#141217', '#040405']), alignItems: 'center', justifyContent: 'center', opacity: interpolate(f, [fin - 14, fin - 1], [1, 0], clamp)}}>
      <div style={{width: taille, height: taille, borderRadius: '50%', overflow: 'hidden', boxShadow: `0 0 0 5px #0a090b, 0 0 0 ${final ? 11 : 9}px #f4f2f5`}}>
        <div style={{width: '100%', height: '100%', filter: `grayscale(${1 - couleur}) contrast(${1.15 + 0.1 * couleur}) brightness(1.25) saturate(${1 + 0.35 * couleur})`}}>
          <CinemaVideo source="replique4k/medaillon.mp4" effects={[]} />
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const MontageReplique = ({son, courte = false}: {son: boolean; courte?: boolean}) => {
  const n = useCurrentFrame();
  const frame = courte ? versReference(n) : n;
  const action = courte ? COURTE.action : FIN_ACTION;
  const flash = FLASHS[frame];
  const reflet = REFLETS[frame];
  return (
    <AbsoluteFill style={{backgroundColor: '#141217'}}>
      <Sequence name="plans" durationInFrames={action}>
        <CinemaVideo source={courte ? 'courte/plaque.mp4' : 'replique4k/plaque.mp4'} effects={[]} />
      </Sequence>
      {BRULURES[frame] ? <Brulure sens={BRULURES[frame]} graine={frame} /> : null}
      {flash ? <LumiereFlash flash={flash} /> : null}
      {reflet ? <Reflet force={reflet[0]} x={reflet[1]} y={reflet[2]} /> : null}
      {FENETRES.some(([a, b]) => frame >= a && frame <= b) ? <Fenetre frame={frame} /> : null}
      <Sequence name="médaillon" from={action} premountFor={24}>
        <Medaillon courte={courte} />
      </Sequence>
      {son ? <Audio src={staticFile(courte ? 'mix_courte.wav' : 'mix_replique.wav')} /> : null}
    </AbsoluteFill>
  );
};
