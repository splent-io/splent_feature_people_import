from flask import flash, redirect, render_template, request, url_for
from flask_babel import ngettext
from flask_login import current_user, login_required
from splent_framework.decorators.decorators import role_required
from splent_framework.roles import ADMIN_ROLES
from splent_framework.services.service_locator import service_proxy

from splent_io.splent_feature_people_import import people_import_bp
from splent_io.splent_feature_people_import.forms import ActionForm
from splent_io.splent_feature_people_import.sheet import SheetError

people_import = service_proxy("PeopleImportService")


@people_import_bp.route("/admin/people-import", methods=["GET", "POST"])
@login_required
@role_required(*ADMIN_ROLES)
def index():
    """The list goes in, and what would happen with it comes out."""
    form, people, status = ActionForm(), None, 200
    if form.validate_on_submit():
        file = request.files.get("file")
        data = file.read() if file and file.filename else b""
        try:
            people = people_import.read(data or request.form.get("list", "").encode())
        except SheetError as error:
            flash(str(error), "danger")
            status = 400
    if people is None:
        page = render_template(
            "people_import/index.html",
            form=form,
            typed=request.form.get("list", ""),
            choose=people_import.choose_their_password(),
        )
        return page, status
    return render_template(
        "people_import/look.html",
        form=form,
        new=[p for p in people if p.new],
        known=[p for p in people if p.known],
        wrong=[p for p in people if p.wrong],
        packed=people_import.pack(people),
    )


@people_import_bp.route("/admin/people-import/open", methods=["POST"])
@login_required
@role_required(*ADMIN_ROLES)
def open_accounts():
    if ActionForm().validate_on_submit():
        try:
            people = people_import.unpack(request.form.get("people", ""))
        except SheetError as error:
            flash(str(error), "danger")
        else:
            opened = people_import.open_accounts(people, current_user)
            done = ngettext(
                "%(num)d account opened.", "%(num)d accounts opened.", opened
            )
            flash(done, "success" if opened else "info")
            return redirect(url_for("auth.admin_users"))
    return redirect(url_for("people_import.index"))
