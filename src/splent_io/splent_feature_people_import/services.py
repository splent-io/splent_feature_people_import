import json
import re
import secrets
import unicodedata
from dataclasses import dataclass

from flask import current_app
from flask_babel import gettext as _
from splent_framework.audit import record_event
from splent_framework.services.service_locator import get_service_class
from splent_io.splent_feature_auth.errors import EmailTaken
from splent_io.splent_feature_auth.forms import EMAIL_SHAPE
from splent_io.splent_feature_auth.models import VERIFIED_BY_ADMIN, canonical_email
from splent_io.splent_feature_auth.services import (
    PASSWORD_RESET_SERVICE,
    AuthenticationService,
    email_taken_by,
)
from sqlalchemy.exc import IntegrityError

from splent_io.splent_feature_people_import.sheet import SheetError, rows_of

ORIGIN = "import"
NAME_MAX = 100

#: What a column may be called. PEOPLE_IMPORT_COLUMNS adds the product's.
COLUMNS = {
    "email": "email",
    "e-mail": "email",
    "mail": "email",
    "correo": "email",
    "correo electronico": "email",
    "name": "name",
    "first name": "name",
    "nombre": "name",
    "surname": "surname",
    "last name": "surname",
    "apellidos": "surname",
}


@dataclass
class Person:
    row: int
    email: str
    name: str = ""
    surname: str = ""
    #: Why no account is opened, or empty.
    wrong: str = ""
    known: bool = False

    @property
    def new(self) -> bool:
        return not self.wrong and not self.known


class PeopleImportService:
    def read(self, data: bytes) -> list[Person]:
        """The people of a list, with what would happen to each."""
        rows = rows_of(data)
        top = next((i for i, row in enumerate(rows) if any(row)), None)
        if top is None:
            raise SheetError(_("The list is empty."))
        places = self._places(rows[top])
        if "email" not in places:
            raise SheetError(
                _("The first row has to name the columns, and one of them is Email.")
            )
        people = [
            Person(
                row=number,
                **{
                    field: row[at] if at < len(row) else ""
                    for field, at in places.items()
                },
            )
            for number, row in enumerate(rows[top + 1 :], top + 2)
            if any(row)
        ]
        if not people:
            raise SheetError(_("The list is empty."))
        return self._look(people)

    def pack(self, people: list[Person]) -> str:
        """The new ones, to come back with the yes."""
        return json.dumps(
            [[p.row, p.email, p.name, p.surname] for p in people if p.new],
            ensure_ascii=False,
        )

    def unpack(self, text: str) -> list[Person]:
        try:
            people = [
                Person(int(row), str(email), str(name), str(surname))
                for row, email, name, surname in json.loads(text)
            ]
        except (ValueError, TypeError) as error:
            raise SheetError(_("Choose the list again.")) from error
        return self._look(people)

    def open_accounts(self, people: list[Person], by) -> int:
        """Open the ones that are new. How many it opened."""
        service, opened = AuthenticationService(), 0
        for person in people:
            if not person.new:
                continue
            try:
                service.create_user(
                    email=person.email,
                    # Nobody knows it: each one chooses theirs.
                    password=secrets.token_urlsafe(32),
                    usable_password=False,
                    email_verified=True,
                    email_verified_via=VERIFIED_BY_ADMIN,
                    account_origin=ORIGIN,
                    name=person.name,
                    surname=person.surname,
                )
            except EmailTaken:
                continue
            except IntegrityError as error:
                # Somebody opened it at the same moment.
                if not email_taken_by(error):
                    raise
                continue
            opened += 1
        if opened:
            record_event("people.imported", actor=by, data={"accounts": opened})
        return opened

    @staticmethod
    def choose_their_password() -> bool:
        """Whether the product lets them ask for one."""
        try:
            get_service_class(current_app, PASSWORD_RESET_SERVICE)
        except KeyError:
            return False
        return True

    @staticmethod
    def _places(titles: list[str]) -> dict[str, int]:
        ours = current_app.config.get("PEOPLE_IMPORT_COLUMNS") or {}
        names = {**COLUMNS, **{_plain(k): v for k, v in ours.items()}}
        places = {}
        for at, title in enumerate(titles):
            field = names.get(_plain(title))
            if field:
                places.setdefault(field, at)
        return places

    @staticmethod
    def _look(people: list[Person]) -> list[Person]:
        find, seen = AuthenticationService().find_by_email, set()
        for person in people:
            address = canonical_email(person.email)
            if not person.email:
                person.wrong = _("No address")
            elif not re.match(EMAIL_SHAPE, person.email) or len(person.email) > 256:
                person.wrong = _("That is not an address")
            elif address in seen:
                person.wrong = _("Twice in the list")
            elif max(len(person.name), len(person.surname)) > NAME_MAX:
                person.wrong = _("The name is too long")
            else:
                person.known = find(person.email) is not None
            seen.add(address)
        return people


def _plain(title: str) -> str:
    """Without accents or capitals: "Correo electrónico" is "correo electronico"."""
    apart = unicodedata.normalize("NFKD", title.casefold().strip())
    return "".join(c for c in apart if not unicodedata.combining(c))
