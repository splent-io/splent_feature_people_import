from splent_framework.fixtures.fixtures import *  # noqa: F401,F403

import pytest
from splent_framework.db import db
from splent_io.splent_feature_auth.models import User


@pytest.fixture
def accounts(test_client, monkeypatch):
    config = test_client.application.config
    monkeypatch.setitem(config, "BABEL_SUPPORTED_LOCALES", ["en"])
    monkeypatch.setitem(config, "BABEL_DEFAULT_LOCALE", "en")
    monkeypatch.setitem(config, "PEOPLE_IMPORT_COLUMNS", {"Correo US": "email"})
    with test_client.application.app_context():
        for name, role in (("root", "admin"), ("ana", "user")):
            user = User(email=f"{name}@us.es", active=True, role=role)
            user.set_password("test1234")
            db.session.add(user)
        db.session.commit()
