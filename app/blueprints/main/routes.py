from flask import jsonify, render_template
from psycopg2 import OperationalError

from app.database import query

from . import bp
from . import queries as q


@bp.route("/")
def index():
    return render_template("main/index.html")


@bp.route("/health")
def health():
    """Checks that Flask can reach PostgreSQL and run SQL (Milestone 3: 'verify the connection')."""
    try:
        info = query(q.HEALTH_CHECK, one=True)
        tables = [row["table_name"] for row in query(q.LIST_TABLES)]
    except OperationalError as exc:
        return jsonify(status="error", database="unreachable", detail=str(exc).strip()), 503

    return jsonify(
        status="ok",
        database=info["database"],
        db_user=info["db_user"],
        timezone=info["timezone"],
        db_time=info["db_time"].isoformat(),
        version=info["version"],
        tables=tables,
    )
