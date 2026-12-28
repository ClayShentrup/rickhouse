"""hardware/spice/netlist.py under its old import path (SPDX-License-Identifier: AGPL-3.0-or-later): the deck builders live in one
directory, the one treestamp.json declares. Importing this gives that module itself."""
import importlib.util as _u, os as _o, sys as _s
_d = _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), "spice"); _s.path.insert(0, _d) if _d not in _s.path else None
_sp = _u.spec_from_file_location(__name__, _o.path.join(_d, "netlist.py")); _m = _u.module_from_spec(_sp); _s.modules[__name__] = _m; _sp.loader.exec_module(_m)
