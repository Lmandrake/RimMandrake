#!/usr/bin/env python3
"""The powder edge's offline self-test. No game.

Writes the numbers of the Python reference (SelfTest/powder_edge_reference.py: the look that was judged), then builds and
runs SelfTest/Program.cs, which compiles the shipped RM_PowderEdgeKernel.cs and checks it against those numbers and
against what the owner asked of the edge (uneven, the same for the same thing, moving with the depth over many seeds,
scaled to the thing, calm along a wall, snow rounder, ash flatter, the wind's bank). Also checks that every copy of the two shared files under the
run folders given (default: this file's mod folder) is the same bytes.

Exit 0 = pass. Needs dotnet (WSL: ~/.dotnet; the script sets DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1).
"""
import hashlib, math, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'SelfTest'))
import powder_edge_reference as K


def pattern(x, z):
    return (math.floor(x * 5.0) + math.floor(z * 7.0)) % 3 != 0


def vectors(path):
    out = []
    n = 0
    for style in (K.SAND, K.SNOW, K.ASH):
        for seed in (1, 77, -5, 123456789):
            for i in range(120):
                x = -7.3 + i * 0.371
                phase = 0.1 + (i % 7) * 0.13
                churn = 0.0 if i % 3 else i * 0.21
                width = 0.4 + (i % 5) * 0.9
                out.append('O %d %r %r %r %d %r %r' % (seed, x, phase, churn, style, width, K.offset(seed, x, phase, churn, style, width)))
        cases = [
            (3.0, 4.0, 2.2, 5, 0.3, 0.0, 0.0, False, False, False, 0.0, 0.0, 0.0),
            (-2.5, 1.3, 7.1, 9, 0.8, 0.0, 0.7, True, False, False, 0.0, 0.0, 0.0),
            (10.0, 18.0, 3.0, 11, 1.4, 2.5, -1.0, True, False, False, 0.0, 0.0, 0.0),
            (0.0, 1.0, 0.31, 13, 0.2, 0.0, 0.0, False, True, True, 0.0, 0.0, 0.0),
            (0.0, 1.0, 0.31, 13, 0.2, 0.0, 0.5, True, True, False, 0.0, 0.0, 0.0),
            (5.0, 8.8, 1.0, 17, 0.6, 3.0, 0.0, True, False, False, 6.9, 1.15, 0.37),
            (5.0, 5.2, 1.0, 19, 0.6, 0.0, 0.3, False, False, False, 0.0, 0.0, 0.0),
        ]
        # the same places at three sizes of thing, along a wall, and coarse
        sizes = [(0.0, 0.0, False, 0), (0.7, 0.4, False, 0), (1.2, 0.9, False, 0), (0.0, 0.0, True, 0), (0.9, 0.6, False, 3)]
        for (xl, xr, z0, seed, phase, churn, wind, mask, cl, cr, bcx, bh, br) in cases:
          for (sw, stands, calm, most) in sizes:
            xs, zs, th = K.build_edge(xl, xr, z0, seed, phase, churn, wind, style, pattern if mask else None, False, bcx, bh, br, cl, cr,
                                      solid_width=sw, z_top=z0 + stands, calm=calm, most=most)
            row = ['E', repr(xl), repr(xr), repr(z0), str(seed), repr(phase), repr(churn), repr(wind), str(style), '1' if mask else '0',
                   '1' if cl else '0', '1' if cr else '0', repr(bcx), repr(bh), repr(br), repr(sw), repr(z0 + stands), '1' if calm else '0', str(most), str(len(xs))]
            for i in range(len(xs)):
                row += [repr(zs[i]), repr(th[i])]
            out.append(' '.join(row))
    with open(path, 'w') as f:
        f.write('\n'.join(out) + '\n')
    return len(out)


def same_copies(roots):
    """Every copy of the shared files is the same bytes (two run folders each carry one)."""
    bad = []
    for name in ('RM_PowderEdgeKernel.cs', 'RM_PowderEdgeDraw.cs'):
        seen = {}
        for root in roots:
            p = os.path.join(root, '_Shared', 'PowderEdge', name)
            if os.path.exists(p):
                seen[p] = hashlib.md5(open(p, 'rb').read()).hexdigest()
        if len(set(seen.values())) > 1:
            bad.append('%s differs: %s' % (name, seen))
        if not seen:
            bad.append('%s: no copy found under %s' % (name, roots))
    return bad


def main():
    roots = sys.argv[1:] or [os.path.dirname(os.path.dirname(HERE))]
    bad = same_copies(roots)
    for b in bad:
        print('FAIL', b)
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1', DOTNET_CLI_TELEMETRY_OPTOUT='1', MSBUILDDISABLENODEREUSE='1',
               DOTNET_CLI_USE_MSBUILD_SERVER='0')
    env['PATH'] = os.path.expanduser('~/.dotnet') + os.pathsep + env.get('PATH', '')
    with tempfile.TemporaryDirectory() as tmp:
        vec = os.path.join(tmp, 'vectors.txt')
        n = vectors(vec)
        print('reference wrote %d lines' % n)
        proj = os.path.join(HERE, 'SelfTest', 'RimMandrakePowderEdge.SelfTest.csproj')
        out = os.path.join(tmp, 'out')
        b = subprocess.run(['dotnet', 'build', proj, '-c', 'Release', '--nologo', '-v', 'quiet', '-o', out,
                            '-p:BaseIntermediateOutputPath=' + os.path.join(tmp, 'obj') + os.sep], env=env, capture_output=True, text=True)
        if b.returncode != 0:
            print(b.stdout[-3000:], b.stderr[-1000:])
            print('FAIL the self-test did not build (could not test)')
            return 2
        r = subprocess.run(['dotnet', os.path.join(out, 'RimMandrakePowderEdge.SelfTest.dll'), vec], env=env, capture_output=True, text=True)
        print(r.stdout.strip())
        if r.returncode != 0 and not r.stdout.strip():
            print(r.stderr[-2000:])
        return 1 if (bad or r.returncode != 0) else 0


if __name__ == '__main__':
    sys.exit(main())
