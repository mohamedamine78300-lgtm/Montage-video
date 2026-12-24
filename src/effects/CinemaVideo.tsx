import {Video} from '@remotion/media';
import type {CSSProperties} from 'react';
import {staticFile, type EffectsProp} from 'remotion';

export type SourceVideo = {
  /** Chemin dans temp/ (dossier public). */
  source: string;
  /** Première image utilisée du rush. */
  depart?: number;
  vitesse?: number;
  style?: CSSProperties;
};

/** Rush plein cadre, muet, traversé par une chaîne d'effets WebGL. */
export const CinemaVideo = ({source, depart = 0, vitesse = 1, style, effects}: SourceVideo & {effects: EffectsProp}) => (
  <Video muted src={staticFile(source)} trimBefore={depart} playbackRate={vitesse} objectFit="cover" effects={effects} style={{width: '100%', height: '100%', ...style}} />
);
