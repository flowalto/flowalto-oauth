"""The former import name of ``flowalto_oauth``, kept for existing callers.

Each old module name is the same module object as the new one, so classes match
whichever name they were imported by.
"""

import importlib
import sys

from flowalto_oauth import *  # noqa: F403
from flowalto_oauth import __all__, __title__, __version__  # noqa: F401

for _name in (
    "_exceptions",
    "auth",
    "auth.config",
    "auth.pkce",
    "auth.store",
    "auth.token_manager",
    "core_types",
    "errors",
    "registry",
    "store",
    "types",
):
    _module = importlib.import_module(f"flowalto_oauth.{_name}")
    sys.modules[f"{__name__}.{_name}"] = _module
    if "." not in _name:
        globals()[_name] = _module
