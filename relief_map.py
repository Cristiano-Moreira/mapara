#!/usr/bin/env python3
"""relief_map.py - command-line entry to the Mapará map engine.

The engine itself lives in the `mapara` package next to this file; this
module re-exports its functions so older scripts and the tests keep working.
Run `python3 relief_map.py --help` for all options.
"""
from mapara.cli import *            # noqa: F401,F403
from mapara.elevation import *      # noqa: F401,F403
from mapara.geo import *            # noqa: F401,F403
from mapara.layout import *         # noqa: F401,F403
from mapara.meta import *           # noqa: F401,F403
from mapara.points import *         # noqa: F401,F403
from mapara.relief import *         # noqa: F401,F403
from mapara.render import *         # noqa: F401,F403
from mapara.water import *          # noqa: F401,F403
from mapara.cli import main

if __name__ == "__main__":
    main()
