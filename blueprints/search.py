from flask import Blueprint, render_template, request

from models import Product
from security import ValidationError, login_required, validate_search_query

search_bp = Blueprint("search", __name__)


@search_bp.route("/search")
@login_required
def search():
    raw_query = request.args.get("q", "")
    try:
        query = validate_search_query(raw_query)
    except ValidationError:
        query = ""

    results = []
    if query:
        # spec §4.6 / §7.2: SQLAlchemy bound parameter를 통한 파라미터라이즈드
        # 쿼리 - 사용자 입력을 절대 SQL 문자열에 직접 끼워넣지 않는다.
        # 사용자가 입력한 %, _ 같은 LIKE 와일드카드 메타문자는 이스케이프해서
        # 사용자가 임의로 와일드카드를 제어하지 못하게 한다.
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        results = (
            Product.query.filter(Product.status == "active")
            .filter(Product.title.ilike(f"%{escaped}%", escape="\\"))
            .order_by(Product.created_at.desc())
            .limit(100)
            .all()
        )

    return render_template("search.html", query=raw_query, results=results)
