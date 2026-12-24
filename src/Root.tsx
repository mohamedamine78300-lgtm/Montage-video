import {Composition} from 'remotion';
import {DUREE_MONTAGE, Montage} from './Montage';
import {DUREE_COULEUR, MontageCouleur} from './MontageCouleur';
import {Titre, type TitreProps} from './Titre';

const defaultProps: TitreProps = {
  titre: 'Mon titre dynamique',
  sousTitre: 'Animé avec Remotion',
  couleur: '#ffd400',
  fond: '#111111',
};

export const Root = () => (
  <>
    <Composition id="MontagePaysage" component={MontageCouleur} width={1920} height={1080} fps={30} durationInFrames={DUREE_COULEUR} defaultProps={{musique: true}} />
    <Composition id="MontageNoirEtBlanc" component={Montage} width={1920} height={1080} fps={30} durationInFrames={DUREE_MONTAGE} defaultProps={{mot: 'Sydney', musique: true}} />
    <Composition id="TitreVertical" component={Titre} width={1080} height={1920} fps={30} durationInFrames={90} defaultProps={defaultProps} />
    <Composition id="TitreHorizontal" component={Titre} width={1920} height={1080} fps={30} durationInFrames={90} defaultProps={defaultProps} />
  </>
);
