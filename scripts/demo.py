"""Download the small saved-result demo, verify it, and launch the existing application."""
import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 32 * 1024 * 1024


def checksum(blob):
    return hashlib.sha256(blob).hexdigest()


def safe_name(name):
    path = PurePosixPath(name)
    if not name or path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name:
        raise ValueError('Unsafe sample archive path')
    return path


def verify(directory, expected):
    for name, digest in expected.items():
        path = directory.joinpath(*safe_name(name).parts)
        if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()):
            raise ValueError('Sample path escapes its directory')
        if not path.is_file() or checksum(path.read_bytes()) != digest:
            raise ValueError('Existing sample file differs: ' + name + '; choose a new --data-root')


def install(blob, destination, spec):
    """Checksum before extraction; never overwrite an existing data directory."""
    if len(blob) != spec['bytes'] or checksum(blob) != spec['sha256']:
        raise ValueError('Sample download checksum/size mismatch')
    destination = Path(destination).expanduser().absolute()
    if destination.is_symlink():
        raise ValueError('Sample destination cannot be a symlink')
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        members = archive.infolist()
        names = [m.filename for m in members]
        if len(set(names)) != len(names) or sum(m.file_size for m in members) > MAX_BYTES:
            raise ValueError('Duplicate paths or excessive expanded size')
        for member in members:
            safe_name(member.filename)
            if member.is_dir() or stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError('Only regular sample files are allowed')
        expected = json.loads(archive.read('DEMO_FILES.json'))
        if set(names) != set(expected) | {'DEMO_FILES.json'}:
            raise ValueError('Sample inventory differs from archive')
        if destination.exists():
            if not (destination / 'DEMO_FILES.json').is_file() or json.loads((destination / 'DEMO_FILES.json').read_text()) != expected:
                raise ValueError('Destination already exists and is not this demo; choose a new --data-root')
            verify(destination, expected)
            return destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix='.demo-install-', dir=destination.parent))
        try:
            for member in members:
                path = temporary.joinpath(*safe_name(member.filename).parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.read(member))
            verify(temporary, expected)
            if destination.exists():
                raise ValueError('Destination appeared during installation; nothing overwritten')
            temporary.rename(destination)
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
    return destination


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-root', type=Path, help='Separate destination; default .demo-data/v<VERSION>')
    parser.add_argument('--bundle', type=Path, help='Use an already downloaded bundle (offline)')
    parser.add_argument('--ref', help='Download from this GitHub branch/commit; retain the local checksum')
    parser.add_argument('--port', type=int, default=7860)
    parser.add_argument('--no-launch', action='store_true', help='Download and verify only')
    args = parser.parse_args(argv)
    spec = json.loads((ROOT / 'demo/bundle.json').read_text())
    destination = args.data_root or ROOT / '.demo-data' / f"v{spec['version']}"
    if args.bundle:
        if args.bundle.stat().st_size > MAX_BYTES:
            raise ValueError('Sample archive too large')
        blob = args.bundle.read_bytes()
    else:
        url = spec['url']
        if args.ref:
            url = url.replace('/main/', '/' + urllib.parse.quote(args.ref, safe='') + '/', 1)
        request = urllib.request.Request(url, headers={'User-Agent': 'VLM-Time-Machine-demo/1'})
        with urllib.request.urlopen(request, timeout=60) as response:
            blob = response.read(MAX_BYTES + 1)
    root = install(blob, destination, spec)
    print(f'Selected saved demonstrations verified at {root}. No model weights or token required.', flush=True)
    if not args.no_launch:
        subprocess.run([sys.executable, str(ROOT / 'scripts/app.py'), '--data-root', str(root), '--port', str(args.port),
                        '--demo-protocol'], check=True)


if __name__ == '__main__':
    main()
