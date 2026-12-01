"""One package per feature area. Each package has:

    __init__.py   bp = Blueprint("<name>", __name__)  and  from . import routes
    routes.py     view functions (validation, calls to app.database, render_template)
    queries.py    the raw SQL strings of this blueprint, as module-level constants

Templates live in app/templates/<name>/.
"""
