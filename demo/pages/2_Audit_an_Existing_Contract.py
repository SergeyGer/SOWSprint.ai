"""Second journey for the public demo: audit an existing contract.

Streamlit discovers this page next to the SOW demo and lists it in the sidebar. The page itself is
`demo/audit_contract_app.py` -- one implementation, not a copy.
"""

from __future__ import annotations

import pathlib
import runpy

runpy.run_path(str(pathlib.Path(__file__).resolve().parents[1] / "audit_contract_app.py"))
