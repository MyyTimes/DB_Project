from datetime import date, timedelta

from flask import render_template, request

from app.blueprints.categories.queries import CATEGORY_TREE
from app.database import query
from app.services.search_query import DEFAULT_SORT, SEARCH_SQL, SORT_OPTIONS

from . import bp
from . import queries as q

PAGE = 10
MIN_REVIEW_OPTIONS = (1, 2, 3, 5, 10)
DEFAULT_MIN_REVIEWS = 2
TOP_N = 3


def _date_arg(name, default):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return default


def _search_params(page):
    args = request.args
    today = date.today()

    sort = args.get("sort", DEFAULT_SORT)
    if sort not in SORT_OPTIONS:
        sort = DEFAULT_SORT

    min_price = args.get("min_price", type=float)
    max_price = args.get("max_price", type=float)

    return {
        "category_id": args.get("category_id", type=int),
        "q": args.get("q", "").strip() or None,
        "min_price": min_price if min_price is not None else 0,
        "max_price": max_price if max_price is not None else 1000000,
        "date_from": _date_arg("date_from", today),
        "date_to": _date_arg("date_to", today + timedelta(days=365)),
        "city": args.get("city") or None,
        "min_rating": args.get("min_rating", type=float),
        "only_available": args.get("only_available") == "1",
        "sort": sort,
        "limit": PAGE + 1,
        "offset": (page - 1) * PAGE,
    }


@bp.route("/")
def search():
    page = max(request.args.get("page", 1, type=int), 1)
    params = _search_params(page)
    rows = query(SEARCH_SQL, params)

    return render_template(
        "search/index.html",
        results=rows[:PAGE],
        page=page,
        has_next=len(rows) > PAGE,
        filters=params,
        categories=query(CATEGORY_TREE),
        cities=[row["city"] for row in query(q.CITIES)],
        sort_options=SORT_OPTIONS,
    )


@bp.route("/top-rated")
def top_rated():
    min_reviews = request.args.get("min_reviews", type=int)
    if min_reviews not in MIN_REVIEW_OPTIONS:
        min_reviews = DEFAULT_MIN_REVIEWS

    rows = query(q.CATEGORY_CHAMPIONS, {"min_reviews": min_reviews, "top_n": TOP_N})

    return render_template(
        "search/top_rated.html",
        rows=rows,
        min_reviews=min_reviews,
        min_review_options=MIN_REVIEW_OPTIONS,
    )