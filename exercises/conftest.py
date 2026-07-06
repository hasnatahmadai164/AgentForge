"""Students work on the stubs. Set AGENTFORGE_SOLUTIONS=1 to run the same tests against the reference solutions,
which is what the project checks do to make sure every exercise can be solved."""

import os
import sys
from pathlib import Path

HERE = Path(__file__).parent
USE_SOLUTIONS = os.environ.get("AGENTFORGE_SOLUTIONS") == "1"
base = HERE / "solutions" if USE_SOLUTIONS else HERE

for folder in sorted(base.glob("[0-9][0-9]_*")):
    sys.path.insert(0, str(folder))
