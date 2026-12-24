import {loadFont} from '@remotion/google-fonts/Montserrat';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

const {fontFamily} = loadFont('normal', {weights: ['600', '900'], subsets: ['latin']});

export type TitreProps = {
  titre: string;
  sousTitre: string;
  couleur: string;
  /** Couleur CSS, ou "transparent" pour incruster le titre sur une vidéo. */
  fond: string;
};

export const Titre = ({titre, sousTitre, couleur, fond}: TitreProps) => {
  const frame = useCurrentFrame();
  const {fps, width, durationInFrames} = useVideoConfig();
  const mots = titre.split(' ');
  const finMots = mots.length * 4 + 8;
  const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;
  const sortie = interpolate(frame, [durationInFrames - 12, durationInFrames - 1], [1, 0], clamp);
  const barre = spring({frame: frame - finMots, fps, config: {damping: 200}});
  const sousTitreOpacite = interpolate(frame, [finMots + 6, finMots + 18], [0, 1], clamp);

  return (
    <AbsoluteFill style={{backgroundColor: fond}}>
      <AbsoluteFill
        style={{
          fontFamily,
          color: 'white',
          justifyContent: 'center',
          alignItems: 'center',
          textAlign: 'center',
          padding: width * 0.08,
          opacity: sortie,
        }}
      >
        <div style={{display: 'flex', flexWrap: 'wrap', justifyContent: 'center', columnGap: '0.28em', fontSize: 130, fontWeight: 900, lineHeight: 1.1}}>
          {mots.map((mot, i) => {
            const p = spring({frame: frame - i * 4, fps, config: {damping: 12, stiffness: 160}});
            return (
              <span
                key={i}
                style={{
                  opacity: Math.min(1, p),
                  transform: `translateY(${(1 - p) * 80}px) scale(${0.7 + p * 0.3})`,
                  color: i === mots.length - 1 ? couleur : undefined,
                }}
              >
                {mot}
              </span>
            );
          })}
        </div>
        <div style={{width: 320, height: 12, margin: '40px 0', borderRadius: 6, backgroundColor: couleur, transform: `scaleX(${barre})`}} />
        <div style={{fontSize: 52, fontWeight: 600, opacity: sousTitreOpacite}}>{sousTitre}</div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
