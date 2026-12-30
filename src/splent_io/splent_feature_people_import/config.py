import json
import os


def inject_config(app):
    app.config["PEOPLE_IMPORT_COLUMNS"] = json.loads(
        os.getenv("PEOPLE_IMPORT_COLUMNS") or "{}"
    )
