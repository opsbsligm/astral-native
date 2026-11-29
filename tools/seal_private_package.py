"""Seal a package_build.py output into a deploy_package-compatible private package."""
import argparse, hashlib, json, os, shutil
import shlex
import struct
from pathlib import Path

MANIFEST = 'bundle.json'
# Runtime caches (Mesa's driver cache, our translated-shader cache, the Vulkan pipeline
# cache and the save profile) live beside the exe unless told otherwise, so a release
# folder would grow while it runs and a rebuild could not hardlink it cleanly. Point them
# at <root>/data, one level up: the release itself stays a read-only, byte-pinned tree.
RUN_SH = '''#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
# $here is <root>/releases/<id> once the release symlink is resolved, so the shared data
# folder sits two levels up: every release of this game reads one profile and one cache.
data=$(CDPATH= cd -- "$here/../.." && pwd -P)/data
mkdir -p "$data/profile" "$data/shader-cache" "$data/mesa-cache"
export AC_PROFILE_DIR="$data/profile"
export AC_SHADER_CACHE="$data/shader-cache"
export MESA_SHADER_CACHE_DIR="$data/mesa-cache"
export AC_PIPELINE_CACHE="$data/pipeline-cache.bin"
if [ "${1:-}" = "--verify" ]; then
  test -x "$here/astralchain"
  test -f "$here/romfs/romfs.bin"
  test -f "$here/romfs-index.bin"
  test -f "$here/seed-programs.bin"
  test -f "$here/lib/libSDL3.so.0.4.16"
  test -f "$here/lib/libvpx.so.9.0.0"
  for font in @SHARED_FONTS@; do
    path="$here/shared-fonts/$font"
    if [ ! -f "$path" ] || [ ! -r "$path" ] || [ ! -s "$path" ]; then
      printf '共享字体缺失、为空或不可读 shared-fonts/%s\\n' "$font" >&2
      exit 1
    fi
  done
  export LD_LIBRARY_PATH="$here/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  "$here/astralchain" --selftest
  echo "ASTRAL_VERIFY_OK"
  exit 0
fi
export SteamDeck=1
export LD_LIBRARY_PATH="$here/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$here/astralchain" "$@"
'''
# package_build.py collects DLLs only on Windows, so the shared libraries the Linux binary
# links have to reach <portable>/lib/ before sealing: the versioned file plus the SONAME the
# loader asks for. Sealing stages any of these that the build folder lacks from --lib-dir and
# then fails if one is still missing, rather than handing back a release that dies at launch.
REQUIRED = ('libSDL3.so.0', 'libSDL3.so.0.4.16', 'libvpx.so.9', 'libvpx.so.9.0.0')
# Keep these names aligned with runtime/ov_system.c and the firmware font extractor.
SHARED_FONTS = (
    '0-standard.bfttf',
    '1-chinese-simplified.bfttf',
    '2-chinese-simplified-extension.bfttf',
    '3-chinese-traditional.bfttf',
    '4-korean.bfttf',
    '5-nintendo-extension.bfttf',
)
# Written at run time beside the exe unless the launcher redirects it; never ships inside a
# release, because the folder would grow while the game runs.
EXCLUDE = {'run.sh'}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_shared_fonts(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('missing regular shared-fonts directory in the portable package')
    for name in SHARED_FONTS:
        path = directory / name
        if not path.is_file():
            raise ValueError(f'missing shared font: {name}')
        with path.open('rb') as stream:
            size = os.fstat(stream.fileno()).st_size
            header = stream.read(12)
        if 12 <= size <= 64 * 1024 * 1024 and len(header) == 12:
            magic, encoded_size, encoded_format = struct.unpack('>III', header)
            key = magic ^ 0x7f9a0218
            decoded_size = encoded_size ^ key
            font_format = encoded_format ^ key
            if decoded_size == size - 8 and font_format in (0x00010000, 0x4f54544f):
                continue
        raise ValueError(f'invalid BFTTF shared font: {name}')


def place_regular(source, destination):
    """Hardlink a package file, dereferencing symlinks so the tree holds real bytes.

    deploy_package.py refuses a package with symlinks (a symlink inside a release would
    escape the release directory when releases are swapped), so the versioned library and
    its SONAME link both ship as plain files.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink():
        shutil.copyfile(source, destination)
        os.chmod(destination, 0o644)
    else:
        os.link(source, destination)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--portable', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--commit', required=True)
    ap.add_argument('--image', required=True, help='docker image id of the toolchain that built the exe')
    ap.add_argument('--lib-dir', type=Path, action='append', default=[],
                    help='folder to copy a missing runtime library from; repeatable')
    a = ap.parse_args()
    src, out = a.portable.resolve(), a.out.resolve()
    assert src.is_dir() and not out.exists(), (src, out)
    try:
        check_shared_fonts(src / 'shared-fonts')
    except (OSError, ValueError) as error:
        raise SystemExit(f'{error}. Build the portable package with shared fonts from your firmware.') from error
    lib = src / 'lib'
    lib.mkdir(exist_ok=True)
    absent = []
    for name in REQUIRED:
        if (lib / name).is_file():
            continue
        for folder in a.lib_dir:
            twin = folder / name
            if twin.is_file():
                shutil.copyfile(twin, lib / name)
                os.chmod(lib / name, 0o644)
                break
        else:
            absent.append(name)
    if absent:
        raise SystemExit('missing runtime libraries: ' + ', '.join(absent)
                         + f' (no --lib-dir holds them); the release would fail to start'
                         ' (see docs/building.md "Linux release")')
    files, extras = {}, []
    out.mkdir(parents=True)
    for path in sorted(p for p in src.rglob('*') if p.is_file()):
        rel = path.relative_to(src).as_posix()
        if rel in EXCLUDE:
            continue
        placed = out / rel
        place_regular(path, placed)
        files[rel] = {'size': placed.stat().st_size, 'sha256': digest(placed)}
    # The launcher is generated here, so the sealed tree is self-contained and byte-pinned.
    launcher = RUN_SH.replace('@SHARED_FONTS@', shlex.join(SHARED_FONTS))
    (out / 'run.sh').write_text(launcher, encoding='utf-8')
    os.chmod(out / 'run.sh', 0o755)
    files['run.sh'] = {'size': (out / 'run.sh').stat().st_size, 'sha256': digest(out / 'run.sh')}
    provenance = {
        'source_commit': a.commit,
        'image_id': a.image,
        'package_source': str(src),
        'scope': 'private Deck release rebuilt from main HEAD; shader seeds and translator reused only when byte-identical',
        'hardware_validated': False,
    }
    (out / 'provenance.json').write_text(json.dumps(provenance, indent=2, sort_keys=True) + '\n')
    files['provenance.json'] = {'size': (out / 'provenance.json').stat().st_size,
                                'sha256': digest(out / 'provenance.json')}
    manifest = {'schema': 1, 'source_commit': a.commit, 'files': files, 'provenance': provenance}
    (out / MANIFEST).write_text(json.dumps(manifest, indent=2, sort_keys=True) + '\n')
    print('SEALED', out, 'files', len(files))
    for extras_name in extras:
        print('extra', extras_name)


if __name__ == '__main__':
    main()
