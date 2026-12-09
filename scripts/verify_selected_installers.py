"""Validate exactly the requested shared-action outputs; no publishing on partial success."""
import os
from pathlib import Path
import re
from installer_options import selected
from validate_installer import verify


def verify_outputs(engine, out, outputs, revision, version, verifier=verify):
    out = Path(out).resolve()
    chosen = selected(engine)
    expected = set()
    for name in ('custom-nsis', 'official'):
        path, digest = outputs[name]
        if name not in chosen:
            if path or digest:
                raise ValueError('Unexpected output for '+name)
            continue
        if not path or not digest:
            raise ValueError('Missing requested output for '+name)
        file = Path(path).resolve()
        filename = f'YTSagePortable_{version}_{name}-{revision}.paf.exe'
        if file.parent != out or file.name != filename:
            raise ValueError('Unexpected installer output path: '+str(file))
        if file in expected:
            raise ValueError('Installer outputs are not distinct')
        verifier(file, digest, engine=name)
        expected.add(file)
    actual = {p.resolve() for p in out.glob('*.paf.exe')}
    if actual != expected:
        raise ValueError('Installer output directory has unexpected or missing packages')


if __name__ == '__main__':
    verify_outputs(os.environ['INSTALLER_ENGINE'], 'work/installer', {
        'custom-nsis': (os.getenv('CUSTOM_FILE',''), os.getenv('CUSTOM_SHA','')),
        'official': (os.getenv('OFFICIAL_FILE',''), os.getenv('OFFICIAL_SHA','')),
    }, os.environ['PACKAGE_REVISION'], os.environ['PACKAGE_VERSION'])
