"""
This is needed for beget.com shared web hosting, do not edit.
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INTERP = os.path.join(BASE_DIR, ".venv", "bin", "python")

if os.path.exists(INTERP) and sys.executable != INTERP:
    os.execl(INTERP, INTERP, *sys.argv)

sys.path.insert(0, BASE_DIR)

from easycite import create_app

application = create_app()
