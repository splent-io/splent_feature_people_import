"""people_import: many accounts at once, from a list of people.

An administrator uploads a spreadsheet or pastes the list, sees what would
happen with each row and says yes. The accounts are opened by auth, which
tells whoever keeps something else of a person, such as the name.
"""

from flask_babel import lazy_gettext as _l
from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.nav.menu_registry import register_menu_item
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_people_import.services import PeopleImportService

people_import_bp = create_blueprint(__name__)


def init_feature(app):
    register_service(app, "PeopleImportService", PeopleImportService)
    register_menu_item(
        "people_import",
        _l("Import people"),
        endpoint="people_import.index",
        icon="user-plus",
        section="admin",
        order=25,
    )


def inject_context_vars(app):
    return {}
