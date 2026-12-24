import {loadFont} from '@remotion/google-fonts/ArchivoBlack';
import {measureText} from '@remotion/layout-utils';
import {CameraMotionBlur} from '@remotion/motion-blur';
import {useEffect, useMemo, useState, type CSSProperties} from 'react';
import {AbsoluteFill, cancelRender, continueRender, delayRender, Easing, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

const {fontFamily, waitUntilDone} = loadFont('normal', {weights: ['400'], subsets: ['latin', 'latin-ext']});

/** Visage à l'écran (fractions 0-1 du cadre final), fourni par outils/cadrage.py. */
export type VisageEcran = {image: number; x: number; y: number; l: number; h: number};
export type Syllabe = {texte: string; /** Image exacte de l'impact. */ image: number};
export type TypographieProps = {
  syllabes: Syllabe[];
  /** Image de disparition (par défaut : reste jusqu'à la fin de la séquence). */
  fin?: number;
  /** `punch` : zoom 115 → 100 % ; `masque` : le bloc monte derrière un cache. */
  entree?: 'punch' | 'masque';
  taille?: number;
  /** Centre souhaité (0-1). Déplacé seulement s'il masque un visage. */
  position?: [number, number];
  visages?: VisageEcran[];
  couleur?: string;
  flou?: boolean;
};

type Boite = {x: number; y: number; l: number; h: number};
const recouvrement = (a: Boite, b: Boite) => Math.max(0, Math.min(a.x + a.l, b.x + b.l) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));

/**
 * Choisit UNE place pour toute la durée du titre (il ne se promène pas) : la plus proche de `position` qui ne
 * recouvre aucun visage. Si aucune ne convient, le titre rétrécit, jusqu'à 45 %.
 */
export const placerTitre = ({l, h, position, visages}: {l: number; h: number; position: [number, number]; visages: VisageEcran[]}) => {
  const marge = 0.04;
  let secours = {x: position[0], y: position[1], echelle: 1, libre: false, cout: Infinity};
  for (let echelle = 1; echelle >= 0.45; echelle -= 0.05) {
    const [bl, bh] = [l * echelle, h * echelle];
    let choix: {x: number; y: number; d: number} | null = null;
    for (let i = 0; i <= 20; i++) {
      for (let j = 0; j <= 20; j++) {
        const x = i === 20 && j === 20 ? position[0] : interpolate(i, [0, 20], [marge + bl / 2, 1 - marge - bl / 2]);
        const y = i === 20 && j === 20 ? position[1] : interpolate(j, [0, 20], [marge + bh / 2, 1 - marge - bh / 2]);
        if (x - bl / 2 < 0 || x + bl / 2 > 1 || y - bh / 2 < 0 || y + bh / 2 > 1) continue;
        const boite = {x: x - bl / 2, y: y - bh / 2, l: bl, h: bh};
        // cheveux et menton compris : le visage détecté est agrandi de 25 %
        const cout = visages.reduce((s, v) => s + recouvrement(boite, {x: v.x - v.l * 0.12, y: v.y - v.h * 0.25, l: v.l * 1.24, h: v.h * 1.4}), 0);
        const d = Math.hypot(x - position[0], (y - position[1]) * 0.8);
        if (cout === 0 && (!choix || d < choix.d)) choix = {x, y, d};
        if (cout < secours.cout) secours = {x, y, echelle, libre: false, cout};
      }
    }
    if (choix) return {x: choix.x, y: choix.y, echelle, libre: true};
  }
  return secours;
};

const OMBRES = ['0 2px 2px rgba(0,0,0,0.55)', '0 8px 18px rgba(0,0,0,0.4)', '0 26px 70px rgba(0,0,0,0.45)', '0 0 34px rgba(255,225,170,0.28)'].join(', ');

const Bloc = ({texte, image, entree}: {texte: string; image: number; entree: 'punch' | 'masque'}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  if (frame < image - 0.5) return <span style={{visibility: 'hidden'}}>{texte}</span>; // garde sa place : le mot ne bouge pas quand il se complète
  const f = Math.max(0, frame - image);
  if (entree === 'punch') {
    const e = interpolate(spring({frame: f, fps, config: {damping: 18, stiffness: 320, mass: 0.6}}), [0, 1], [1.15, 1]);
    return <span style={{display: 'inline-block', transform: `scale(${e})`}}>{texte}</span>;
  }
  // déjà à moitié sorti sur l'image de l'impact : le coup se voit au bon moment
  const y = interpolate(f, [0, 7], [48, 0], {extrapolateRight: 'clamp', easing: Easing.out(Easing.exp)});
  return (
    <span style={{display: 'inline-block', clipPath: f < 8 ? 'inset(-10% -20% 0% -20%)' : undefined}}>
      <span style={{display: 'inline-block', transform: `translateY(${y}%)`}}>{texte}</span>
    </span>
  );
};

export const CinematicTypography = ({syllabes, fin, entree = 'punch', taille = 330, position = [0.5, 0.5], visages = [], couleur = '#fbeed6', flou = true}: TypographieProps) => {
  const frame = useCurrentFrame();
  const {width, height, durationInFrames} = useVideoConfig();
  const [prete, setPrete] = useState(false);
  useEffect(() => {
    const attente = delayRender('police du titre');
    waitUntilDone().then(() => {
      setPrete(true);
      continueRender(attente);
    }).catch(cancelRender);
    return () => continueRender(attente);
  }, []);
  const mot = syllabes.map((s) => s.texte).join('');
  const debut = Math.min(...syllabes.map((s) => s.image));
  const sortie = fin ?? durationInFrames;
  const place = useMemo(() => {
    if (!prete) return null;
    const m = measureText({text: mot, fontFamily, fontSize: taille, fontWeight: '400', letterSpacing: '-0.02em'});
    const ajuste = Math.min(1, (width * 0.92) / m.width);
    // hauteur réelle des capitales : ~72 % du corps, accents compris 90 %
    const p = placerTitre({l: (m.width * ajuste) / width, h: (taille * ajuste * 0.9) / height, position, visages: visages.filter((v) => v.image >= debut && v.image <= sortie)});
    return {...p, corps: taille * ajuste * p.echelle};
  }, [prete, mot, taille, width, height, position, visages, debut, sortie]);
  if (!place || frame >= sortie) return null;
  const style: CSSProperties = {
    position: 'absolute', left: `${place.x * 100}%`, top: `${place.y * 100}%`, transform: 'translate(-50%, -50%)',
    fontFamily, fontSize: place.corps, lineHeight: 1, letterSpacing: '-0.02em', whiteSpace: 'nowrap',
  };
  const blocs = syllabes.map((s, i) => <Bloc key={i} {...s} entree={entree} />);
  // les ombres sont sur un calque inférieur : celle d'une syllabe n'assombrit pas la voisine
  const contenu = (
    <AbsoluteFill>
      <div style={{...style, color: 'transparent', textShadow: OMBRES}}>{blocs}</div>
      <div style={{...style, color: couleur}}>{blocs}</div>
    </AbsoluteFill>
  );
  const enMouvement = flou && syllabes.some((s) => frame > s.image && frame <= s.image + 5);
  return enMouvement ? <CameraMotionBlur samples={8} shutterAngle={200}>{contenu}</CameraMotionBlur> : contenu;
};
