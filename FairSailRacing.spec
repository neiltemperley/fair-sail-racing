# -*- mode: python ; coding: utf-8 -*-
# Usage: poetry run pyinstaller FairSailRacing.spec --clean --noconfirm
# Poetry ensures we use the modules based on pyproject.toml settings

from PyInstaller.utils.hooks import (collect_all, collect_data_files,
                                     collect_submodules)

project_root = r'Z:\FairSailRacing'

# ==============================================================
# These aren't usually discovered by pyinstaller:
template_datas = collect_data_files("fair_sail_racing.adapters.presentation",
                                    includes=["html_templates/*.html"])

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
# ==============================================================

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
        ##"scipy.spatial", # Needed
        # "scipy.signal",
        # "scipy.fft",
        # ## "scipy.sparse", # Needed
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
