# PyInstaller spec. Build with: python build_installer.py
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

hidden = (collect_submodules("apps") + collect_submodules("config") + collect_submodules("django.contrib") + collect_submodules("rest_framework")
          + collect_submodules("rest_framework_simplejwt") + collect_submodules("drf_spectacular") + collect_submodules("channels") + collect_submodules("daphne")
          + ["django.contrib.staticfiles", "whitenoise.middleware", "corsheaders", "django_filters", "reportlab"])
datas = ([("frontend", "frontend"), ("VERSION", ".")] + collect_data_files("django") + collect_data_files("rest_framework") + collect_data_files("drf_spectacular")
         + collect_data_files("drf_spectacular_sidecar") + collect_data_files("rest_framework_simplejwt") + collect_data_files("reportlab"))
a = Analysis(["backend/run_server.py"], pathex=["backend"], datas=datas, hiddenimports=hidden, excludes=["tkinter"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="RuralLearnServer", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="RuralLearnServer")
