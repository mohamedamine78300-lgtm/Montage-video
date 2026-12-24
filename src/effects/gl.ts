/** Petit moteur WebGL2 multi-passes partagé par les effets du studio. */
type Uniforme = number | readonly number[] | WebGLTexture;
export type Cible = {readonly texture: WebGLTexture; readonly fbo: WebGLFramebuffer; largeur: number; hauteur: number};

const SOMMETS = `#version 300 es
out vec2 vUv;
void main() {
  vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
  vUv = p;
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;

const ENTETE = `#version 300 es
precision highp float;
precision highp sampler3D;
in vec2 vUv;
out vec4 sortie;
vec3 lineaire(vec3 c) { return mix(c / 12.92, pow((max(c, 0.0) + 0.055) / 1.055, vec3(2.4)), step(0.04045, c)); }
vec3 affichage(vec3 c) { return mix(c * 12.92, 1.055 * pow(max(c, 1e-6), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
float luma(vec3 c) { return dot(c, vec3(0.2126, 0.7152, 0.0722)); }
float bruit(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
`;

/** Flou gaussien séparable, 13 prélèvements ; `uPas` = écart entre prélèvements, en UV. */
export const FLOU = `
uniform sampler2D uImage; uniform vec2 uPas;
void main() {
  vec4 s = texture(uImage, vUv) * 0.1370;
  float p[6] = float[6](0.1296, 0.1098, 0.0832, 0.0565, 0.0343, 0.0181);
  for (int i = 0; i < 6; i++) {
    vec2 d = uPas * float(i + 1);
    s += (texture(uImage, vUv + d) + texture(uImage, vUv - d)) * p[i];
  }
  sortie = s;
}`;

/** Réduction 4x4 propre (évite le scintillement des petits points lumineux). */
export const REDUIRE = `
uniform sampler2D uImage; uniform vec2 uTexel;
void main() {
  sortie = 0.25 * (texture(uImage, vUv + uTexel * vec2(-1, -1)) + texture(uImage, vUv + uTexel * vec2(1, -1))
    + texture(uImage, vUv + uTexel * vec2(-1, 1)) + texture(uImage, vUv + uTexel * vec2(1, 1)));
}`;

export class Moteur {
  readonly gl: WebGL2RenderingContext;
  readonly source: WebGLTexture;
  private readonly programmes = new Map<string, {p: WebGLProgram; u: Map<string, WebGLUniformLocation | null>}>();
  private readonly cibles = new Map<string, Cible>();
  private readonly vao: WebGLVertexArrayObject;
  private readonly flottant: boolean;

  constructor(canvas: HTMLCanvasElement, private readonly nom: string, shaders: Record<string, string>) {
    const gl = canvas.getContext('webgl2', {premultipliedAlpha: true, alpha: true, preserveDrawingBuffer: true});
    if (!gl) throw new Error(`${nom} : WebGL2 indisponible (rendre avec --gl=swangle ou --gl=angle)`);
    this.gl = gl;
    // sans tampon flottant, on retombe sur du 8 bits : même rendu, un peu moins de finesse dans les halos
    this.flottant = Boolean(gl.getExtension('EXT_color_buffer_float') ?? gl.getExtension('EXT_color_buffer_half_float'));
    this.vao = gl.createVertexArray()!;
    this.source = this.texture();
    for (const [cle, code] of Object.entries(shaders)) this.programmes.set(cle, {p: this.compiler(code, cle), u: new Map()});
  }

  private compiler(code: string, cle: string) {
    const {gl} = this;
    const p = gl.createProgram()!;
    for (const [type, texte] of [[gl.VERTEX_SHADER, SOMMETS], [gl.FRAGMENT_SHADER, ENTETE + code]] as const) {
      const s = gl.createShader(type)!;
      gl.shaderSource(s, texte);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`${this.nom}/${cle} : ${gl.getShaderInfoLog(s)}`);
      gl.attachShader(p, s);
      gl.deleteShader(s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`${this.nom}/${cle} : ${gl.getProgramInfoLog(p)}`);
    return p;
  }

  private texture() {
    const {gl} = this;
    const t = gl.createTexture()!;
    gl.bindTexture(gl.TEXTURE_2D, t);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    return t;
  }

  charger(image: CanvasImageSource, retourner: boolean) {
    const {gl} = this;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, this.source);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, retourner);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image as TexImageSource);
  }

  /** Tampon intermédiaire réutilisé d'une image à l'autre. */
  cible(cle: string, l: number, h: number): Cible {
    const {gl} = this;
    const largeur = Math.max(1, Math.round(l));
    const hauteur = Math.max(1, Math.round(h));
    let c = this.cibles.get(cle);
    if (c && c.largeur === largeur && c.hauteur === hauteur) return c;
    c ??= {texture: this.texture(), fbo: gl.createFramebuffer()!, largeur, hauteur};
    c.largeur = largeur;
    c.hauteur = hauteur;
    gl.bindTexture(gl.TEXTURE_2D, c.texture);
    if (this.flottant) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, largeur, hauteur, 0, gl.RGBA, gl.HALF_FLOAT, null);
    else gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, largeur, hauteur, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, c.fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, c.texture, 0);
    this.cibles.set(cle, c);
    return c;
  }

  /** Dessine le shader `cle` dans `vers` (tampon, ou taille du canvas de sortie). */
  passe(cle: string, uniformes: Record<string, Uniforme>, vers: Cible | {largeur: number; hauteur: number}) {
    const {gl} = this;
    const prog = this.programmes.get(cle)!;
    gl.bindFramebuffer(gl.FRAMEBUFFER, 'fbo' in vers ? vers.fbo : null);
    gl.viewport(0, 0, vers.largeur, vers.hauteur);
    gl.disable(gl.BLEND);
    gl.useProgram(prog.p);
    let unite = 0;
    for (const [nom, v] of Object.entries(uniformes)) {
      if (!prog.u.has(nom)) prog.u.set(nom, gl.getUniformLocation(prog.p, nom));
      const ou = prog.u.get(nom)!;
      if (typeof v === 'number') gl.uniform1f(ou, v);
      else if (Array.isArray(v)) (v.length === 2 ? gl.uniform2fv(ou, v) : gl.uniform3fv(ou, v));
      else {
        gl.activeTexture(gl.TEXTURE0 + unite);
        gl.bindTexture(gl.TEXTURE_2D, v as WebGLTexture);
        gl.uniform1i(ou, unite++);
      }
    }
    gl.bindVertexArray(this.vao);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindVertexArray(null);
    gl.activeTexture(gl.TEXTURE0);
  }

  /** Fixe un uniforme entier (unité de texture 3D). */
  entier(cle: string, nom: string, valeur: number) {
    const {p} = this.programmes.get(cle)!;
    this.gl.useProgram(p);
    this.gl.uniform1i(this.gl.getUniformLocation(p, nom), valeur);
  }

  /** Floute `c` sur place ; `rayon` en pixels du tampon. */
  flouter(c: Cible, rayon: number, cle: string) {
    const pas = rayon / 6;
    const tmp = this.cible(`${cle}-tmp`, c.largeur, c.hauteur);
    this.passe('flou', {uImage: c.texture, uPas: [pas / c.largeur, 0]}, tmp);
    this.passe('flou', {uImage: tmp.texture, uPas: [0, pas / c.hauteur]}, c);
  }

  liberer() {
    const {gl} = this;
    gl.deleteTexture(this.source);
    gl.deleteVertexArray(this.vao);
    this.programmes.forEach(({p}) => gl.deleteProgram(p));
    this.cibles.forEach((c) => {
      gl.deleteTexture(c.texture);
      gl.deleteFramebuffer(c.fbo);
    });
  }
}
