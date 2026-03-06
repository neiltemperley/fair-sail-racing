# -*- mode: python ; coding: utf-8 -*-
# Usage: poetry run pyinstaller FairSailRacing.spec --clean --noconfirm
# Most run in poetry to get cyclopts for example.

from PyInstaller.utils.hooks import (collect_all, collect_data_files,
                                     collect_submodules)

project_root = r'Z:\FairSailRacing'

template_datas = collect_data_files("fair_sail_racing.exporters",
                                    includes=["html_templates/*.html"])

# Pandas
scipy_datas, scipy_binaries, scipy_hiddenimports = collect_all('scipy')
pandas_datas, pandas_binaries, pandas_hiddenimports = collect_all('pandas')
numpy_datas, numpy_binaries, numpy_hiddenimports = collect_all('numpy')
cyclopts_datas, cyclopts_binaries, cyclopts_hiddenimports = collect_all(
    'cyclopts')

# datas += [(os.path.join(site_packages, 'numpy'), 'numpy')]

datas = cyclopts_datas + numpy_datas + pandas_datas + scipy_datas + template_datas
binaries = cyclopts_binaries + numpy_binaries + pandas_binaries + scipy_binaries
hiddenimports = (cyclopts_hiddenimports + numpy_hiddenimports +
                 pandas_hiddenimports + scipy_hiddenimports +
                 collect_submodules("numpy.random") + [
                     'pandas._libs.tslibs.nattype',
                     'pandas._libs.tslibs.np_datetime',
                     'pandas._libs.tslibs.timedeltas',
                 ])

# hidden_imports = [
#     'cyclopts',
#     'pandas._libs.tslibs.nattype',
#     'pandas._libs.tslibs.np_datetime',
#     'pandas._libs.tslibs.timedeltas',
# ]

a = Analysis(
    ['src\\fair_sail_racing\\__main__.py'],
    pathex=[project_root],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        ##"scipy.spatial",
        # "scipy.signal",
        # "scipy.fft",
        # ## "scipy.sparse",
        # "scipy.cluster",
        # "scipy.datasets",
        # "scipy.tests",
    ],
    noarchive=False,
    optimize=0,
)

from PyInstaller.building.build_main import COLLECT, EXE, PYZ

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # note: exclude_binaries=True here
    name='FairSailRacing',
    debug=False,
    strip=False,
    upx=False,
    console=True)

coll = COLLECT(exe,
               a.binaries,
               a.zipfiles,
               a.datas,
               strip=False,
               upx=True,
               name='FairSailRacing')

# pyz = PYZ(a.pure)

# exe = EXE(
#     pyz,
#     a.scripts,
#     a.binaries,
#     a.datas,
#     [],
#     name='FairSailRacing',
#     debug=False,
#     bootloader_ignore_signals=False,
#     strip=False,
#     upx=True,
#     upx_exclude=[],
#     runtime_tmpdir=None,
#     console=True,
#     disable_windowed_traceback=False,
#     argv_emulation=False,
#     target_arch=None,
#     codesign_identity=None,
#     entitlements_file=None,
# )
