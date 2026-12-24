import type {ReactNode} from 'react';
import {AbsoluteFill, interpolate, useCurrentFrame} from 'remotion';
import {cadrer} from '../Montage';
import type {VisageEcran} from './CinematicTypography';

/** Sortie de outils/cadrage.py : une position de cadre par image. */
export type Trajectoire = {echelle: number; centres: number[][]; visages: VisageEcran[]};

/** Recadrage qui suit le visage. `pousse` ajoute un zoom progressif ; le total reste plafonné à 115 %. */
export const CadrageVisage = ({trajectoire, pousse = 0, children}: {trajectoire: Trajectoire; pousse?: number; children: ReactNode}) => {
  const frame = useCurrentFrame();
  const n = trajectoire.centres.length;
  const [x, y] = trajectoire.centres[Math.max(0, Math.min(n - 1, Math.round(frame)))];
  const echelle = Math.min(1.15, trajectoire.echelle + interpolate(frame, [0, Math.max(1, n - 1)], [0, pousse], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'}));
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <AbsoluteFill style={cadrer([x, y], echelle)}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};
