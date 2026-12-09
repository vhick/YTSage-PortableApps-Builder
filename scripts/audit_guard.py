"""Check the tagged source's portability contract, independently of its compiler.
Only two reviewed Windows build layouts are accepted. No upstream code executes.
This is a narrow source regression guard, not a complete runtime audit.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

RUNTIME_CHECKS = {
    'ytsage/utils/ytsage_constants.py': (
        'os.environ.get("LOCALAPPDATA"', 'APP_DIR / "bin"',
        'APP_DIR / "data"', 'APP_DIR / "logs"',
        'APP_DATA_DIR / "ytsage_config.json"',
        'APP_DATA_DIR / "ytsage_history.json"',
        'APP_DATA_DIR / "ytsage_download_queue.json"',
        'APP_BIN_DIR / "deno.exe"',
    ),
    'ytsage/core/ytsage_ffmpeg.py': (
        'def check_ffmpeg_installed()', '["ffmpeg", "-version"]',
        '["setx", "PATH", new_path]',
    ),
    'ytsage/utils/ytsage_config_manager.py': (
        'YTSAGE_DOWNLOAD_PATH', 'YTSAGE_DOWNLOAD_DIR',
    ),
}
OLD_SETUP = 'setup-scripts/setup_cxfreeze.py'
WINDOWS_WORKFLOW = '.github/workflows/build-windows.yml'


def audit(root: Path) -> dict:
    hashes = {}

    def read(filename):
        p = root / filename
        if not p.is_file():
            raise ValueError('missing: ' + filename)
        raw = p.read_bytes()
        hashes[filename] = hashlib.sha256(raw).hexdigest()
        return raw.decode('utf-8-sig')

    def require(filename, source, markers):
        for marker in markers:
            if marker not in source:
                raise ValueError(f'{filename}: missing audited marker {marker!r}')

    for filename, markers in RUNTIME_CHECKS.items():
        require(filename, read(filename), markers)
    # Identify the *active Windows workflow*, not an obsolete file left in a tree.
    workflow = read(WINDOWS_WORKFLOW)
    nuitka = bool(re.search(r'\bpython\s+-m\s+nuitka\b', workflow))
    cxfreeze = bool(re.search(r'\bpython\b[^\r\n]*setup_cxfreeze\.py\s+build_exe\b', workflow))
    if nuitka == cxfreeze:
        raise ValueError('Unknown or ambiguous Windows compiler workflow; review upstream before packaging')
    if nuitka:
        require(WINDOWS_WORKFLOW, workflow, (
            '--standalone', '--enable-plugin=pyside6', '--output-filename=YTSage.exe',
            'YTSage-v$version-ffmpeg.exe', 'YTSage-v$version-ffmpeg-portable.zip',
            '"ffmpeg.exe", "ffprobe.exe"', 'Compress-Archive -Path "$ffmpegDist\\*"',
        ))
        compiler = 'nuitka'
    else:
        require(OLD_SETUP, read(OLD_SETUP), (
            'YTSAGE_EXECUTABLE_SUFFIX', 'target_name=f"YTSage-v{version}{suffix}.exe"',
        ))
        compiler = 'cx_Freeze'
    # Retain existing safety guard: only the known FFmpeg code may mention setx.
    for p in sorted((root / 'ytsage').rglob('*.py')):
        relative = p.relative_to(root).as_posix()
        if relative != 'ytsage/core/ytsage_ffmpeg.py' and 'setx' in p.read_text(encoding='utf-8-sig'):
            raise ValueError('New source file mentions setx: ' + relative)
    return {'windows_build_backend': compiler, 'audited_source_sha256': hashes}


def main():
    try:
        result = audit(Path('work/upstream_source'))
        Path('work/source-audit.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
        print('SOURCE-INSPECTED Windows backend:', result['windows_build_backend'])
        print('SOURCE-INSPECTED invariants confirmed; interactive Windows audit remains required')
    except (ValueError, OSError) as exc:
        sys.exit('Upstream portability audit failed: ' + str(exc))


if __name__ == '__main__':
    main()
