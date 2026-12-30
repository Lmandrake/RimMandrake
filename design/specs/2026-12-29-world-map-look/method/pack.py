"""pack.py <Look>...: the finished PNG masters of a look ($WLOOK/ship/<Look>) -> DDS files at the contract paths of the mod.
Ground and paper = BC1 (no alpha), ranges and landform sheets = BC3 (alpha), full mip chain, rows bottom-up as the game's DDS reader wants them.
These are the two formats that the game itself makes from a PNG, so nothing is lost against a PNG, and the file loads without decoding.
TEXCONV names Microsoft's texconv.exe (DirectXTex)."""
import sys, os, subprocess, shutil, glob, argparse
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../..')); OUT = REPO+'/src/RimMandrake/BiomesShell/Textures/World/Looks/'
win = lambda p: subprocess.run(['wslpath', '-w', p], capture_output=True, text=True, check=True).stdout.strip()
def run(files, fmt, dst):
    tmp = f'{W}/dds'; shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp); os.makedirs(dst, exist_ok=True)
    r = subprocess.run([TC, '-nologo', '-f', fmt, '-m', '0', '-vflip', '-dx9', '-wrap', '-sepalpha', '-bc', 'd' if fmt == 'BC1_UNORM' else 'u', '-y', '-o', win(tmp)]+[win(f) for f in files], capture_output=True, text=True)
    if r.returncode: sys.exit(r.stdout+r.stderr)
    for f in files: b = os.path.basename(f)[:-4]+'.dds'; shutil.copyfile(f'{tmp}/{b}', f'{dst}/{b}')
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('look', nargs='+', choices=('Orbit', 'LowSun', 'Relief', 'Chart')); looks = ap.parse_args().look
    TC = os.environ['TEXCONV']; W = os.environ['WLOOK']
    for look in looks:
        s = f'{W}/ship/{look}'; g = sorted(glob.glob(s+'/Ground/*.png')); r = [f'{s}/{n}.png' for n in ('Hills', 'Mountains') if os.path.exists(f'{s}/{n}.png')]; l = sorted(glob.glob(s+'/Landforms/*.png')); p = [f for f in [s+'/Paper.png'] if os.path.exists(f)]
        for files, fmt, d in ((g, 'BC1_UNORM', 'Ground'), (r, 'BC3_UNORM', ''), (p, 'BC1_UNORM', ''), (l, 'BC3_UNORM', 'Landforms')):
            if files: run(files, fmt, OUT+look+'/'+d)
        n = [p for p in glob.glob(OUT+look+'/**/*.dds', recursive=True)]; print(look, len(g), 'ground', len(r)+len(p), 'ranges and paper', len(l), 'landform sheets', round(sum(map(os.path.getsize, n))/1e6, 1), 'MB on disk and in video memory')
