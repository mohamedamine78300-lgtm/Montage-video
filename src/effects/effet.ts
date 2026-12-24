import {createEffect, type EffectApplyParams} from 'remotion';
import {Moteur} from './gl';

/** Déclare un effet Remotion (prop `effects` de <Video>, <Img>, <Solid>) à partir de shaders. */
export const creerEffet = <P extends object>({nom, defauts, shaders, cle, dessiner}: {
  nom: string;
  defauts: Required<P>;
  shaders: Record<string, string>;
  /** Identifiant des paramètres, si leur JSON serait trop lourd. */
  cle?: (p: Required<P>) => string;
  dessiner: (m: Moteur, p: Required<P>, a: EffectApplyParams<P, Moteur>) => void;
}) => {
  const complet = (p: P): Required<P> => ({...defauts, ...Object.fromEntries(Object.entries(p ?? {}).filter(([, v]) => v !== undefined))});
  return createEffect<P, Moteur>({
    type: `studio.${nom}`,
    label: `${nom}()`,
    documentationLink: null,
    backend: 'webgl2',
    calculateKey: (p) => `${nom}-${cle ? cle(complet(p)) : JSON.stringify(complet(p))}`,
    setup: (canvas) => new Moteur(canvas, nom, shaders),
    apply: (a) => {
      a.state.charger(a.source, a.flipSourceY);
      dessiner(a.state, complet(a.params), a);
    },
    cleanup: (m) => m.liberer(),
    schema: {},
    validateParams: (p) => {
      for (const [k, v] of Object.entries(p ?? {})) if (typeof v === 'number' && !Number.isFinite(v)) throw new TypeError(`${nom} : ${k} doit être un nombre fini`);
    },
  });
};
