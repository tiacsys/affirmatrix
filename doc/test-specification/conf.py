# affirmatrix — test specification (Sphinx + sphinx-needs)
# Thin per-document shim; all shared configuration lives in doc/conf_common.py.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from conf_common import configure

configure(globals(), doc_dir=Path(__file__).resolve().parent)

# Generated from the tests and the test run (doc/_extensions/testdocs.py).
globals()["extensions"].append("testdocs")
testdocs_page = "specification"
# A link to a test: "SEG-TS-123, title".
needs_role_need_template = "{{ id }}, {{ title }}"
# The navigation shows the chapter, its pages and their sections, also below a page
# that has pages of its own (the command line interface).
globals()["html_theme_options"]["navigation_depth"] = 4
