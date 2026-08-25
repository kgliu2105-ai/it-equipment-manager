from flask import Blueprint, render_template

from ..authz import login_required
from ..services.ip_resources import subnet_summary


bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def dashboard():
    return render_template("dashboard.html", summaries=subnet_summary())

