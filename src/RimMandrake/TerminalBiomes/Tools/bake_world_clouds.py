"""bake_world_clouds.py <out.jpg> [steps]: the cloud map of the planet, for RM_WorldFxClouds.frag.glsl. Windows python, moderngl, about 20 s.

Across: the turn about the sun line, 0 to 360 degrees; it closes on itself, and the Scald stands at a quarter of the width.
Up: the arc from the point under the sun, 0 to 130 degrees. So the edge of night is a straight line, and both poles of the map lie where
the sky is empty. A small air simulation (velocity, pressure, two kinds of cloud) runs on it:
  red   = white streams that rise off the Scald and fan out toward the edge of night, with thin high cloud elsewhere on the day side
  green = the Stormwall: two winds that pass each other at the edge of night and roll up into eddies"""
import sys, time
sys.path.insert(0, r'D:\ClaudeWork\python\moderngl')
import moderngl, numpy as np
from PIL import Image

W, H, w, h = 4096, 1536, 2048, 768          # the clouds, and the wind that carries them
out, steps = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 900
ctx = moderngl.create_standalone_context(require=450)
HEAD = '''#version 450
in vec2 uv; out vec4 o; uniform float t, dt;
const float PI = 3.14159265;
float hash(vec2 p) { p = fract(p * vec2(0.1031, 0.1030)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x * 7.13 + p.y); }
float vn(vec2 p, float wrap) { vec2 i = floor(p), f = fract(p); f = f*f*f*(f*(f*6.-15.)+10.); float a = mod(i.x, wrap), b = mod(i.x + 1., wrap);
  return mix(mix(hash(vec2(a, i.y)), hash(vec2(b, i.y)), f.x), mix(hash(vec2(a, i.y + 1.)), hash(vec2(b, i.y + 1.)), f.x), f.y); }
float fbm(vec2 p, float wrap) { float s = 0., a = .5; for (int k = 0; k < 6; k++) { s += a * vn(p, wrap); p = p * 2. + vec2(0., 17.3); wrap *= 2.; a *= .5; } return s; }
float arc() { return uv.y * 130.; }
float turn() { float x = (uv.x - 0.25) * 360.; return x > 180. ? x - 360. : x; }      // degrees from the Scald
float band(float a, float m, float r) { a = (a - m) / r; return exp(-a * a); }
// the winds that never change, in degrees a second: out of the Scald and up toward the edge of night, spreading; two winds pass each other there
vec2 steady() { float a = arc(), s = turn();
  float fan = (1. - smoothstep(40., 95., a)) * smoothstep(20., 34., a) * exp(-s * s / 4900.);
  vec2 v = vec2(s * 0.21 * fan, 5.6 * smoothstep(12., 36., a) * (1. - smoothstep(70., 92., a)));
  v.x += 7.0 * tanh((a - 89.5) / 1.6) * band(a, 89.5, 9.0);
  return v; }
'''
VERT = '#version 450\nout vec2 uv; void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); uv = p; gl_Position = vec4(p * 2. - 1., 0., 1.); }'


def pass_(body):
    p = ctx.program(vertex_shader=VERT, fragment_shader=HEAD + body)
    return p, ctx.vertex_array(p, [])


def pair(x, y, n):
    r = []
    for _ in range(2):
        t = ctx.texture((x, y), n, dtype='f4')
        t.repeat_x, t.repeat_y, t.filter = True, False, (moderngl.LINEAR, moderngl.LINEAR)
        r.append((t, ctx.framebuffer([t])))
        r[-1][1].clear()
    return r


def run(p, target, **tex):
    prog, vao = p
    for k, (name, v) in enumerate(tex.items()):
        if isinstance(v, moderngl.Texture):
            v.use(k)
            if name in prog: prog[name].value = k
        elif name in prog: prog[name].value = v
    target.use()
    vao.render(moderngl.TRIANGLES, vertices=3)


BACK = 'vec2 d = (texture(vel, uv).xy + steady()) * dt / vec2(360., 130.);'
wind = pass_('uniform sampler2D vel; uniform float seed; void main() {' + BACK + '''
  vec2 v = texture(vel, uv - d).xy * mix(.985, .9965, smoothstep(24., 50., uv.y * 130.)); float a = arc(), s = turn();
  float e = 1.5; vec2 q = vec2(uv.x * 40., uv.y * 15.);                                       // a stir that moves on, without a source of air
  float n = fbm(q + vec2(0., seed), 40.), nx = fbm(q + vec2(.05, seed), 40.), ny = fbm(q + vec2(0., seed + .05), 40.);
  float here = 0.75 * band(a, 90., 9.) + 0.34 * smoothstep(22., 45., a) * (1. - smoothstep(80., 100., a));
  v += vec2(ny - n, n - nx) / .05 * here * dt * 5.0;
  q = vec2(uv.x * 14., uv.y * 5.); n = vn(q + vec2(0., seed * .4 + 9.), 14.); nx = vn(q + vec2(.05, seed * .4 + 9.), 14.); ny = vn(q + vec2(0., seed * .4 + 9.05), 14.);
  v += vec2(ny - n, n - nx) / .05 * dt * 1.5 * smoothstep(32., 55., a) * (1. - smoothstep(86., 104., a));              // the long bends of the high wind
  o = vec4(v, 0., 1.); }''')
curl = pass_('uniform sampler2D vel; uniform vec2 px; void main() { float l = texture(vel, uv - vec2(px.x, 0)).y, r = texture(vel, uv + vec2(px.x, 0)).y, b = texture(vel, uv - vec2(0, px.y)).x, t_ = texture(vel, uv + vec2(0, px.y)).x; o = vec4(r - l - t_ + b, 0, 0, 1); }')
confine = pass_('''uniform sampler2D vel, cur; uniform vec2 px; void main() {
  float l = abs(texture(cur, uv - vec2(px.x, 0)).x), r = abs(texture(cur, uv + vec2(px.x, 0)).x), b = abs(texture(cur, uv - vec2(0, px.y)).x), u = abs(texture(cur, uv + vec2(0, px.y)).x), c = texture(cur, uv).x;
  vec2 g = vec2(r - l, u - b); g /= length(g) + 1e-4; o = vec4(texture(vel, uv).xy + clamp(vec2(g.y, -g.x) * c * 0.9 * dt * 6., -1., 1.), 0, 1); }''')
diverge = pass_('uniform sampler2D vel; uniform vec2 px; void main() { o = vec4(.5 * (texture(vel, uv + vec2(px.x, 0)).x - texture(vel, uv - vec2(px.x, 0)).x + texture(vel, uv + vec2(0, px.y)).y - texture(vel, uv - vec2(0, px.y)).y), 0, 0, 1); }')
jacobi = pass_('uniform sampler2D prs, dvg; uniform vec2 px; void main() { o = vec4((texture(prs, uv - vec2(px.x, 0)).x + texture(prs, uv + vec2(px.x, 0)).x + texture(prs, uv - vec2(0, px.y)).x + texture(prs, uv + vec2(0, px.y)).x - texture(dvg, uv).x) * .25, 0, 0, 1); }')
project = pass_('uniform sampler2D vel, prs; uniform vec2 px; void main() { vec2 g = .5 * vec2(texture(prs, uv + vec2(px.x, 0)).x - texture(prs, uv - vec2(px.x, 0)).x, texture(prs, uv + vec2(0, px.y)).x - texture(prs, uv - vec2(0, px.y)).x); o = vec4((texture(vel, uv).xy - g) * vec2(1., smoothstep(0., .03, uv.y) * (1. - smoothstep(.97, 1., uv.y))), 0, 1); }')
carry = pass_('uniform sampler2D vel, dye; void main() {' + BACK + '''
  vec4 c = texture(dye, uv - d); float a = arc(), s = turn();
  // MacCormack: what a step there and back would lose is given back
  vec2 back = uv - d; vec2 d2 = (texture(vel, back).xy + steady()) * dt / vec2(360., 130.); vec4 again = texture(dye, back + d2), here = texture(dye, uv);
  vec2 q = 1. / vec2(textureSize(dye, 0)); vec4 lo = min(min(texture(dye, back + q), texture(dye, back - q)), min(texture(dye, back + vec2(q.x, -q.y)), texture(dye, back - vec2(q.x, -q.y)))), hi = max(max(texture(dye, back + q), texture(dye, back - q)), max(texture(dye, back + vec2(q.x, -q.y)), texture(dye, back - vec2(q.x, -q.y))));
  c = clamp(c + .5 * (here - again), min(lo, c), max(hi, c));
  c *= vec4(exp(-dt * (mix(.045, .20, smoothstep(74., 92., a)) + .5 * (1. - smoothstep(18., 30., a)))), exp(-dt * mix(.05, .5, smoothstep(8., 15., abs(a - 90.)))), 0., 1.);
  float steam = band(a, 37., 9.) * exp(-s * s / 190.), n = fbm(vec2(uv.x * 210., t * .10), 210.), n2 = fbm(vec2(uv.x * 48. , uv.y * 20. - t * .07 + 40.), 48.);
  c.r += dt * steam * smoothstep(.48, .64, n) * smoothstep(.36, .62, fbm(vec2(uv.x * 44., t * .22 + 7.), 44.)) * .95;
  c.r += dt * band(a, 52., 12.) * smoothstep(.56, .74, n2) * smoothstep(.46, .62, n) * 0.50;
  c.g += dt * band(a, 90., 4.2) * smoothstep(.36, .62, fbm(vec2(uv.x * 90., uv.y * 34. + t * .13), 90.)) * .46;
  o = vec4(min(c.rgb, vec3(1.6)), 1.); }''')

V, P, D, dv, cu = pair(w, h, 2), pair(w, h, 1), pair(W, H, 4), pair(w, h, 1), pair(w, h, 1)
px = (1 / w, 1 / h)
t0, dt, rng = time.time(), 0.05, np.random.default_rng(7)
for k in range(steps):
    t = k * dt
    run(wind, V[1][1], vel=V[0][0], dt=dt, seed=float(t * 0.22)); V.reverse()
    run(curl, cu[0][1], vel=V[0][0], px=px)
    run(confine, V[1][1], vel=V[0][0], cur=cu[0][0], px=px, dt=dt); V.reverse()
    run(diverge, dv[0][1], vel=V[0][0], px=px)
    for _ in range(30):
        run(jacobi, P[1][1], prs=P[0][0], dvg=dv[0][0], px=px); P.reverse()
    run(project, V[1][1], vel=V[0][0], prs=P[0][0], px=px); V.reverse()
    run(carry, D[1][1], vel=V[0][0], dye=D[0][0], dt=dt, t=t); D.reverse()
a = np.frombuffer(D[0][0].read(), 'f4').reshape(H, W, 4)[::-1, :, :3]
print('largest', a.reshape(-1, 3).max(0), 'mean', a.reshape(-1, 3).mean(0), 'wind', float(np.abs(np.frombuffer(V[0][0].read(), 'f4')).max()), round(time.time() - t0, 1), 's')
a = 1 - np.exp(-a * np.array([1.15, 1.6, 0]))                                   # thick cloud closes, thin cloud stays thin
Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype('u1')).save(out, quality=92, subsampling=0)
