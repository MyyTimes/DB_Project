from flask import render_template, request

from app.database import query

from . import bp
from . import queries as q

PAGE = 20


@bp.route("/")
def list_workshops():
    page = max(request.args.get("page", 1, type=int), 1)
    rows = query(q.LIST_WORKSHOPS, (PAGE + 1, (page - 1) * PAGE))
    return render_template(
        "workshops/list.html",
        workshops=rows[:PAGE],
        page=page,
        has_next=len(rows) > PAGE,
    )