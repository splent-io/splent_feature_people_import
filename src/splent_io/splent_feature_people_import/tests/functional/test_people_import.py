"""From a list of people to their accounts."""

import io
import json

from openpyxl import Workbook
from splent_framework.helpers.test_helpers_auth import login
from splent_io.splent_feature_auth.models import User
from splent_io.splent_feature_auth.signals import user_registered

WHERE = "/admin/people-import"


def _send(client, data, name="list.xlsx"):
    return client.post(WHERE, data={"file": (io.BytesIO(data), name)})


def _excel(*rows):
    book, file = Workbook(), io.BytesIO()
    for row in rows:
        book.active.append(row)
    book.save(file)
    return file.getvalue()


def _packed(page):
    import html
    import re

    return html.unescape(re.search(r'name="people" value="([^"]*)"', page).group(1))


def test_from_the_spreadsheet_to_the_accounts(test_client, accounts):
    login(test_client, "root@us.es", "test1234")
    data = _excel(
        ["Apellidos", "Nombre", "UVUS", "Correo US"],
        ["Núñez Gil", " Bea ", "beanun", "bea@us.es"],
        [None, None, None, None],
        ["Ruiz", "Ana", "anarui", "ANA@us.es"],
        ["Mora", "Leo", "leomor", "leo"],
        ["Núñez", "Bea", "beanun", "Bea@us.es"],
        ["Sin", "Correo", "x", None],
    )
    answer = _send(test_client, data)
    page = answer.get_data(as_text=True)
    assert answer.status_code == 200 and "Open 1 account<" in page
    for text in ("That is not an address", "Twice in the list", "No address"):
        assert text in page
    assert page.index("already have an account") < page.index("ANA@us.es")
    assert "<td>4</td>" in page
    with test_client.application.app_context():
        assert User.query.count() == 2

    told = []

    def listen(sender, user, **said):
        told.append((user.email, said["name"], said["surname"]))

    with user_registered.connected_to(listen):
        packed = _packed(page)
        assert json.loads(packed) == [[2, "bea@us.es", "Bea", "Núñez Gil"]]
        for expected in ("1 account opened", "0 accounts opened"):
            done = test_client.post(
                f"{WHERE}/open", data={"people": packed}, follow_redirects=True
            )
            assert expected in done.get_data(as_text=True)
    assert told == [("bea@us.es", "Bea", "Núñez Gil")]
    with test_client.application.app_context():
        bea = User.query.filter_by(email="bea@us.es").one()
        assert bea.role == "user" and bea.is_email_verified
        assert bea.has_usable_password is False and bea.account_origin == "import"


def test_csv_and_pasted_cells(test_client, accounts):
    login(test_client, "root@us.es", "test1234")
    windows = "Correo electrónico;Nombre\nbea@us.es;Begoña\n".encode("cp1252")
    assert "Begoña" in _send(test_client, windows, "list.csv").text
    pasted = test_client.post(WHERE, data={"list": "Email\tName\nleo@us.es\tLeo, J."})
    assert "Leo, J." in pasted.text and "Open 1 account<" in pasted.text


def test_what_cannot_be_read(test_client, accounts):
    login(test_client, "root@us.es", "test1234")
    many = "email\n" + "a@us.es\n" * 2001
    for data, said in (
        (b"", "The list is empty"),
        (b"Email\n", "The list is empty"),
        (b"Name\nBea\n", "one of them is Email"),
        (b"PK\x03\x04broken", "cannot be read"),
        (b"\xd0\xcf\x11\xe0\0\0", "Use an Excel file"),
        (many.encode(), "more than 2000 rows"),
        (b"x" * (5 * 1024 * 1024 + 1), "too big"),
    ):
        answer = _send(test_client, data)
        assert answer.status_code == 400 and said in answer.text, said
    for bad in ("", "{", "[1]", '[["x", 1, 2, 3]]'):
        answer = test_client.post(
            f"{WHERE}/open", data={"people": bad}, follow_redirects=True
        )
        assert "Choose the list again" in answer.text


def test_only_the_administrators(test_client, accounts):
    login(test_client, "ana@us.es", "test1234")
    assert test_client.get(WHERE).status_code == 403
    assert test_client.post(f"{WHERE}/open").status_code == 403
