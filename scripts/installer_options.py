"""Engine selection, release identity and application-specific official preparation."""
import argparse
import configparser
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
ENGINES = {'custom-nsis': ('custom-nsis',), 'official': ('official',),
           'both': ('custom-nsis', 'official')}


def selected(engine):
    if engine not in ENGINES:
        raise ValueError('Unknown installer engine: ' + engine)
    return ENGINES[engine]


def prepare(root):
    root = Path(root)
    if root.name != 'YTSagePortable' or not (root/'App/AppInfo/appinfo.ini').is_file():
        raise ValueError('Not a YTSagePortable stage')
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(root/'App/AppInfo/appinfo.ini', encoding='utf-8')
    if cfg.get('Details', 'AppID') != 'YTSageCommunityPortable':
        raise ValueError('Unexpected AppID; refusing to change existing identity')
    if not re.fullmatch(r'[0-9A-Za-z ._+\-]+', cfg.get('Version', 'DisplayVersion')):
        raise ValueError('DisplayVersion incompatible with official source compiler')
    for source, target in [(ROOT/'resources/help.html', root/'help.html'),
                           (ROOT/'resources/installer.ini', root/'Other/Source/installer.ini')]:
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != source.read_bytes():
            raise ValueError('Refusing to overwrite different existing packaging file: '+str(target))
        shutil.copyfile(source, target)


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage', type=Path)
    args=p.parse_args()
    prepare(args.stage)
