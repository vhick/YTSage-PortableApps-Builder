import configparser
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from installer_options import prepare, selected
from stage import appinfo
from validate_installer import validate_listing, REQUIRED
from verify_selected_installers import verify_outputs


class InstallerOptionsTests(unittest.TestCase):
    def test_three_engine_selections(self):
        self.assertEqual(selected('custom-nsis'),('custom-nsis',))
        self.assertEqual(selected('official'),('official',))
        self.assertEqual(selected('both'),('custom-nsis','official'))
        with self.assertRaises(ValueError): selected('other')

    def test_prepare_legacy_stage_is_idempotent_and_preserves_identity_and_data(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'YTSagePortable'
            info=root/'App/AppInfo/appinfo.ini';info.parent.mkdir(parents=True)
            original=appinfo('5.7.8').replace('b1r7','b1r6')
            info.write_text(original,encoding='utf-8')
            data=root/'Data/private.txt';data.parent.mkdir();data.write_text('preserve')
            prepare(root);prepare(root)
            self.assertEqual(info.read_text(encoding='utf-8'),original)
            self.assertEqual(data.read_text(),'preserve')
            self.assertIn('<body>',(root/'help.html').read_text())
            cfg=configparser.ConfigParser();cfg.read(root/'Other/Source/installer.ini')
            self.assertTrue(cfg.getboolean('Source','IncludeInstallerSource'))
            self.assertEqual(cfg.get('CheckRunning','CloseEXE'),'YTSagePortable.exe')
            (root/'help.html').write_text('user help')
            with self.assertRaises(ValueError):prepare(root)
            self.assertEqual((root/'help.html').read_text(),'user help')

    def test_official_payload_requires_help_and_excludes_data(self):
        listing='Path = test.paf.exe\nType = Nsis\n'+'\n'.join('Path = '+p for p in REQUIRED)+'\n'
        self.assertEqual(validate_listing(listing),'')
        with self.assertRaises(ValueError):validate_listing(listing,'official')
        listing+='Path = help.html\n'
        self.assertEqual(validate_listing(listing,'official'),'')
        with self.assertRaises(ValueError):validate_listing(listing+'Path = Data/private/secret.txt\n','official')

    def test_verify_each_selected_output_and_reject_missing_or_extra(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d); digest='a'*64; version='5.7.8.0';rev='r1'
            custom=out/f'YTSagePortable_{version}_custom-nsis-{rev}.paf.exe'
            official=out/f'YTSagePortable_{version}_official-{rev}.paf.exe'
            for engine in ('custom-nsis','official','both'):
                with self.subTest(engine=engine):
                    outputs={name:('','') for name in ('custom-nsis','official')}
                    for name,path in [('custom-nsis',custom),('official',official)]:
                        if name in selected(engine):path.touch();outputs[name]=(str(path),digest)
                    with patch('verify_selected_installers.verify') as mocked:
                        verify_outputs(engine,out,outputs,rev,version,verifier=mocked)
                        self.assertEqual(mocked.call_count,len(selected(engine)))
                    with self.assertRaises(ValueError):verify_outputs(engine,out,{'custom-nsis':('',''),'official':('','')},rev,version,verifier=lambda *a,**k:None)
                    extra=out/'unexpected.paf.exe';extra.touch()
                    with self.assertRaises(ValueError):verify_outputs(engine,out,outputs,rev,version,verifier=lambda *a,**k:None)
                    for path in out.glob('*.paf.exe'):path.unlink()

    def test_repackage_tags_accept_old_and_new_and_separate_engines(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'output';tags=[]
            for source in ('portable-ytsage-v5.7.8-b1r6-u12345678-babcdef01','portable-ytsage-v5.7.8-b1r7-u12345678-babcdef01-eboth'):
                for engine in ('custom-nsis','official','both'):
                    env=dict(os.environ,SOURCE_RELEASE=source,NEW_REV='r2',GITHUB_SHA='a'*40,GITHUB_OUTPUT=str(out),INSTALLER_ENGINE=engine)
                    result=subprocess.run([sys.executable,str(ROOT/'scripts/repackage.py'),'tag'],env=env,capture_output=True,text=True)
                    self.assertEqual(result.returncode,0,result.stderr)
                    tags.append(out.read_text().splitlines()[-1])
            self.assertEqual(len(set(tags)),6)

    def test_full_release_engine_tags_distinct(self):
        import resolve_release
        with tempfile.TemporaryDirectory() as d:
            previous=Path.cwd();os.chdir(d)
            try:
                tags=[]
                for engine in ('custom-nsis','official','both'):
                    out=Path('output');out.write_text('')
                    result={'version':'5.7.8','tag':'v5.7.8','upstream_commit':'b'*40,'upstream_asset':'test.zip','upstream_asset_sha256':'c'*64}
                    with patch.dict(os.environ,{'GITHUB_SHA':'a'*40,'GITHUB_OUTPUT':str(out),'INSTALLER_ENGINE':engine}),patch.object(resolve_release,'resolve',return_value=result) as mocked:
                        resolve_release.main();mocked.assert_called_once_with('latest',engine)
                    tags.append(out.read_text().splitlines()[0])
                self.assertEqual(len(set(tags)),3)
            finally:os.chdir(previous)

if __name__=='__main__':unittest.main()
