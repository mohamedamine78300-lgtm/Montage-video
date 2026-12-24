import {Composition} from 'remotion';
import {DemoStudio, type DemoStudioProps} from './DemoStudio';
import {DUREE_MONTAGE, Montage} from './Montage';
import {DUREE_COULEUR, MontageCouleur} from './MontageCouleur';
import {DUREE_FEUX, MontageFeux} from './MontageFeux';
import {DUREE_NOUVEL_AN, MontageNouvelAn} from './MontageNouvelAn';
import {DUREE_PARIS, MontageParis} from './MontageParis';
import {DUREE_COURTE, DUREE_REPLIQUE, FPS_REPLIQUE, MontageReplique} from './MontageReplique';
import {dureeVariante, MontageVariante} from './MontageVariante';
import {DUREE_VOYAGE, MontageVoyage} from './MontageVoyage';
import {Titre, type TitreProps} from './Titre';

const defaultProps: TitreProps = {
  titre: 'Mon titre dynamique',
  sousTitre: 'Animé avec Remotion',
  couleur: '#ffd400',
  fond: '#111111',
};

const demo: DemoStudioProps = {
  source: 'rushs/dji_export_20260101_053209_1767205929707_compose_0.mp4',
  depart: 165,
  lut: 'Kodak_2383_Cinema',
  forceLut: 0.8,
  halation: 0.6,
  glow: 0.25,
  flare: 0.35,
  teinteFlare: 'bleu',
  prisme: 1,
  impacts: [15, 30],
  rampes: [{debut: 48, fin: 58, angle: 0}],
  camera: 1,
  syllabes: [{texte: 'SYD', image: 15}, {texte: 'NEY', image: 30}],
  entree: 'punch',
  trajectoire: null,
};

export const Root = () => (
  <>
    <Composition id="DemoStudio" component={DemoStudio} width={1920} height={1080} fps={30} durationInFrames={90} defaultProps={demo} />
    {(['1', '2', '3', '4'] as const).map((version) => (
      <Composition key={version} id={`Version${version}`} component={MontageVariante} width={1920} height={1080} fps={30} durationInFrames={dureeVariante(version)} defaultProps={{version, son: true}} />
    ))}
    <Composition id="MontageReplique" component={MontageReplique} width={1920} height={1080} fps={FPS_REPLIQUE} durationInFrames={DUREE_REPLIQUE} defaultProps={{son: true}} />
    <Composition id="MontageCourte" component={MontageReplique} width={1920} height={1080} fps={FPS_REPLIQUE} durationInFrames={DUREE_COURTE} defaultProps={{son: true, courte: true}} />
    <Composition id="MontageParis" component={MontageParis} width={1920} height={1080} fps={30} durationInFrames={DUREE_PARIS} defaultProps={{syllabes: ['PA', 'RIS'], son: true}} />
    <Composition id="MontageFeux" component={MontageFeux} width={1920} height={1080} fps={30} durationInFrames={DUREE_FEUX} defaultProps={{syllabes: ['SYD', 'NEY'], son: true}} />
    <Composition id="MontageNouvelAn" component={MontageNouvelAn} width={1920} height={1080} fps={30} durationInFrames={DUREE_NOUVEL_AN} defaultProps={{syllabes: ['SYD', 'NEY'], son: true}} />
    <Composition
      id="MontageVoyage"
      component={MontageVoyage}
      width={1920}
      height={1080}
      fps={30}
      durationInFrames={DUREE_VOYAGE}
      defaultProps={{mot: 'SYDNEY', titres: ['RIDE', 'MASKED', 'ROADTRIP', 'SQUAD', 'CRUISE', 'MIDNIGHT', 'DRIP', 'TUNNEL', 'SUNSET'], son: true}}
    />
    <Composition id="MontagePaysage" component={MontageCouleur} width={1920} height={1080} fps={30} durationInFrames={DUREE_COULEUR} defaultProps={{musique: true}} />
    <Composition id="MontageNoirEtBlanc" component={Montage} width={1920} height={1080} fps={30} durationInFrames={DUREE_MONTAGE} defaultProps={{mot: 'Sydney', musique: true}} />
    <Composition id="TitreVertical" component={Titre} width={1080} height={1920} fps={30} durationInFrames={90} defaultProps={defaultProps} />
    <Composition id="TitreHorizontal" component={Titre} width={1920} height={1080} fps={30} durationInFrames={90} defaultProps={defaultProps} />
  </>
);
