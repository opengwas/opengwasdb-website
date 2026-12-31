"""Start the pages made on request (sitegen/app.py) from the release being served.

    gunicorn --chdir deploy --config deploy/gunicorn.conf.py wsgi:app

The app's code comes from the release itself, in site/.app/, so this file is all
that has to be installed. Each gunicorn worker runs it afresh; when the site link
moves to another release the worker stops, and the next one loads that release.

    OPENGWAS_WEB_ROOT   the folder holding the built site in site/
"""
import os
import sys
from pathlib import Path

link = Path(os.environ["OPENGWAS_WEB_ROOT"]) / "site"
site = link.resolve(strict=True)  # once, so the code and the pages are one release's
sys.path.insert(0, str(site / ".app"))
sys.dont_write_bytecode = True

from sitegen.app import App, follow  # noqa: E402

app = App(site)
follow(link, site)
