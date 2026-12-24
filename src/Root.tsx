import {Composition} from 'remotion';
import {Titre, type TitreProps} from './Titre';

const defaultProps: TitreProps = {
  titre: 'Mon titre dynamique',
  sousTitre: 'Animé avec Remotion',
  couleur: '#ffd400',
  fond: '#111111',
};

export const Root = () => (
  <>
    <Composition id="TitreVertical" component={Titre} width={1080} height={1920} fps={30} durationInFrames={90} defaultProps={defaultProps} />
    <Composition id="TitreHorizontal" component={Titre} width={1920} height={1080} fps={30} durationInFrames={90} defaultProps={defaultProps} />
  </>
);
