"""Source-contract fixtures, not real upstream checkouts or runtime evidence."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT/'scripts'))
import audit_guard

# Minimal independent snippets matching the source inspected at v5.7.8.
FILES = {
    'ytsage/utils/ytsage_constants.py': '''APP_DIR = Path(os.environ.get("LOCALAPPDATA", home)) / "YTSage"
APP_BIN_DIR = APP_DIR / "bin"
APP_DATA_DIR = APP_DIR / "data"
APP_LOG_DIR = APP_DIR / "logs"
APP_CONFIG_FILE = APP_DATA_DIR / "ytsage_config.json"
APP_HISTORY_FILE = APP_DATA_DIR / "ytsage_history.json"
APP_QUEUE_FILE = APP_DATA_DIR / "ytsage_download_queue.json"
DENO_APP_BIN_PATH = APP_BIN_DIR / "deno.exe"
''',
    'ytsage/core/ytsage_ffmpeg.py': '''def check_ffmpeg_installed() -> bool:
    subprocess.run(["ffmpeg", "-version"], check=True)
    return True
# existing install route
subprocess.run(["setx", "PATH", new_path])
''',
    'ytsage/utils/ytsage_config_manager.py': '''download = os.environ.get("YTSAGE_DOWNLOAD_PATH") or os.environ.get("YTSAGE_DOWNLOAD_DIR")
''',
}
NUITKA = '''python -m nuitka `
  --standalone `
  --enable-plugin=pyside6 `
  --output-filename=YTSage.exe
Rename-Item -NewName "YTSage-v$version-ffmpeg.exe"
foreach ($name in @("ffmpeg.exe", "ffprobe.exe")) {}
$ffZip = "artifacts\\YTSage-v$version-ffmpeg-portable.zip"
Compress-Archive -Path "$ffmpegDist\\*" -DestinationPath $ffZip
'''
OLD = 'python -OO setup-scripts\\setup_cxfreeze.py build_exe --build-exe "dist\\YTSage"\n'
SETUP = '''suffix = os.environ.get("YTSAGE_EXECUTABLE_SUFFIX", "")
Executable(target_name=f"YTSage-v{version}{suffix}.exe")
'''

class AuditGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for path, content in FILES.items():
            self.put(path, content)

    def put(self, path, content):
        p = self.root/path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding='utf-8')

    def test_nuitka_without_legacy_setup(self):
        self.put(audit_guard.WINDOWS_WORKFLOW, NUITKA)
        result = audit_guard.audit(self.root)
        self.assertEqual(result['windows_build_backend'], 'nuitka')
        self.assertEqual(len(result['audited_source_sha256']), 4)
        self.assertNotIn(audit_guard.OLD_SETUP, result['audited_source_sha256'])

    def test_legacy_cxfreeze(self):
        self.put(audit_guard.WINDOWS_WORKFLOW, OLD)
        self.put(audit_guard.OLD_SETUP, SETUP)
        self.assertEqual(audit_guard.audit(self.root)['windows_build_backend'], 'cx_Freeze')
        (self.root/audit_guard.OLD_SETUP).unlink()
        with self.assertRaisesRegex(ValueError, 'missing:'):
            audit_guard.audit(self.root)

    def test_stale_setup_does_not_override_nuitka(self):
        self.put(audit_guard.WINDOWS_WORKFLOW, NUITKA)
        self.put(audit_guard.OLD_SETUP, 'unused stale file')
        self.assertEqual(audit_guard.audit(self.root)['windows_build_backend'], 'nuitka')

    def test_unknown_or_ambiguous_backend_rejected(self):
        self.put(audit_guard.OLD_SETUP, SETUP)
        for workflow in ('python -m PyInstaller', NUITKA+OLD):
            self.put(audit_guard.WINDOWS_WORKFLOW, workflow)
            with self.assertRaisesRegex(ValueError, 'Unknown or ambiguous'):
                audit_guard.audit(self.root)

    def test_changed_runtime_contract_rejected(self):
        self.put(audit_guard.WINDOWS_WORKFLOW, NUITKA)
        for path, marker in [('ytsage/utils/ytsage_constants.py','LOCALAPPDATA'),
                             ('ytsage/core/ytsage_ffmpeg.py','"ffmpeg", "-version"'),
                             ('ytsage/utils/ytsage_config_manager.py','YTSAGE_DOWNLOAD_DIR')]:
            with self.subTest(path=path):
                self.put(path, FILES[path].replace(marker, 'changed'))
                with self.assertRaisesRegex(ValueError, 'missing audited marker'):
                    audit_guard.audit(self.root)
                self.put(path, FILES[path])
        self.put('ytsage/new_integration.py', 'subprocess.run(["setx", "PATH", "x"])')
        with self.assertRaisesRegex(ValueError, 'mentions setx'):
            audit_guard.audit(self.root)

    def test_changed_nuitka_bundle_rejected(self):
        self.put(audit_guard.WINDOWS_WORKFLOW, NUITKA.replace('ffprobe.exe','missing.exe'))
        with self.assertRaisesRegex(ValueError, 'missing audited marker'):
            audit_guard.audit(self.root)

    def test_shared_action_pins_and_outputs(self):
        for name in ('build-portableapps.yml','installer-only.yml'):
            workflow = (ROOT/'.github/workflows'/name).read_text(encoding='utf-8')
            self.assertIn('vhick/Portable-Package-Builder@8bb85bdd4c9f6a75920d626b99a67d77539b509a # v1.1.1', workflow)
            self.assertEqual(workflow.count('vhick/portable-release-publisher@cb64f86ac2d8c67506db5832de07f9ff58cbeaeb # v1.1.1'), 2)
            self.assertIn('engine: ${{ inputs.installer_engine }}',workflow)
            self.assertIn('outputs.custom-installer-file',workflow)
            self.assertIn('outputs.custom-installer-sha256',workflow)
            self.assertIn(r'running-exe: App\YTSage\YTSage.exe',workflow)
            self.assertIn("dry-run: 'true'", workflow)
            self.assertIn("prune: 'false'", workflow)
