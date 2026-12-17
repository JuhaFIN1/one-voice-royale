# PyInstaller runtime hook (Windows): estaa rikkinaisen simplejsonin latautumisen.
# requests yrittaa ensin `import simplejson`; jos exeen paatyy vajaa simplejson
# (namespace-paketti ilman JSONDecodeErroria), requests kaatuu kaynnistyksessa.
# None sys.modulesissa -> ImportError -> requests kayttaa stdlibin jsonia.
import sys

sys.modules["simplejson"] = None
