import {noise2D} from '@remotion/noise';
import type {ReactNode} from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';

export type RigParams = {
  /** Dérive maximale à l'épaule, en % de la largeur. */
  amplitude?: number;
  /** Rotation maximale, en degrés. */
  rotation?: number;
  /** Images des impacts à encaisser. */
  impacts?: readonly number[];
  /** Force des secousses, en % de la largeur. */
  secousse?: number;
  graine?: string;
};

/** Bruit fractal borné à ±1 : dérive lente, respiration, micro-tremblement. */
const main = (graine: string, t: number) => 0.62 * noise2D(graine, t * 0.35, 0) + 0.28 * noise2D(graine, t * 0.95, 7) + 0.1 * noise2D(graine, t * 2.6, 13);

/** Position de la caméra et zoom minimal garantissant l'absence de bord noir. */
export const calculerRig = ({frame, fps, largeur, hauteur, amplitude = 0.5, rotation = 0.25, impacts = [], secousse = 0.7, graine = 'rig'}: RigParams & {frame: number; fps: number; largeur: number; hauteur: number}) => {
  const t = frame / fps;
  // ressort amorti : la caméra encaisse le coup puis se stabilise en ~0,4 s
  let choc = 0;
  for (const i of impacts) {
    const dt = (frame - i) / fps;
    if (dt >= 0 && dt < 1.2) choc += Math.exp(-dt * 9) * Math.cos(dt * 2 * Math.PI * 6.5);
  }
  choc = Math.max(-1, Math.min(1, choc));
  const px = largeur / 100;
  const x = (main(`${graine}x`, t) * amplitude + choc * secousse * 0.45) * px;
  const respiration = Math.sin(2 * Math.PI * 0.27 * t);
  const y = ((0.75 * main(`${graine}y`, t) + 0.25 * respiration) * amplitude * 0.8 + choc * secousse) * px;
  const angle = main(`${graine}r`, t) * rotation + choc * secousse * 0.25;
  // zoom constant, calculé au pire cas : un zoom ajusté à chaque image ferait « pomper » le cadre
  const s = impacts.length ? secousse : 0;
  const mx = (amplitude + s * 0.45) * px;
  const my = (amplitude * 0.8 + s) * px;
  const ma = ((rotation + s * 0.25) * Math.PI) / 180;
  const [l, h] = [largeur / 2, hauteur / 2];
  const echelle = Math.max(((l + mx) * Math.cos(ma) + (h + my) * Math.sin(ma)) / l, ((h + my) * Math.cos(ma) + (l + mx) * Math.sin(ma)) / h);
  return {x, y, angle, echelle};
};

/** Caméra portée à l'épaule. Le zoom (≈ 104 %) compte dans la limite de 115 % du projet. */
export const OrganicHandheldRig = ({children, ...p}: RigParams & {children: ReactNode}) => {
  const frame = useCurrentFrame();
  const {fps, width, height} = useVideoConfig();
  const {x, y, angle, echelle} = calculerRig({...p, frame, fps, largeur: width, hauteur: height});
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <AbsoluteFill style={{transform: `translate(${x}px, ${y}px) rotate(${angle}deg) scale(${echelle})`, willChange: 'transform'}}>{children}</AbsoluteFill>
    </AbsoluteFill>
  );
};
