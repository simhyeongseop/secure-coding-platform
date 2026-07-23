import logging

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from extensions import db
from models import Product, User
from security import (
    ValidationError,
    login_required,
    validate_product_description,
    validate_product_title,
    validate_price,
)
from uploads import save_product_image

logger = logging.getLogger("secure_coding")

products_bp = Blueprint("products", __name__)


@products_bp.route("/dashboard")
@login_required
def dashboard():
    user = db.session.get(User, session["user_id"])
    products = Product.query.filter_by(status="active").order_by(Product.created_at.desc()).all()
    return render_template("dashboard.html", products=products, user=user)


@products_bp.route("/product/mine")
@login_required
def my_products():
    products = Product.query.filter_by(seller_id=session["user_id"]).order_by(Product.created_at.desc()).all()
    return render_template("my_products.html", products=products)


@products_bp.route("/product/new", methods=["GET", "POST"])
@login_required
def new_product():
    if request.method == "POST":
        try:
            title = validate_product_title(request.form.get("title", ""))
            description = validate_product_description(request.form.get("description", ""))
            price = validate_price(request.form.get("price", ""))
            image_filename = save_product_image(request.files.get("image"), current_app.config["UPLOAD_FOLDER"])
        except ValidationError as e:
            flash(str(e))
            return redirect(url_for("products.new_product"))

        product = Product(
            title=title,
            description=description,
            price=price,
            image_path=image_filename,
            seller_id=session["user_id"],
            status="active",
        )
        db.session.add(product)
        db.session.commit()
        logger.info("Product created: %s by %s", product.id, session["user_id"])
        flash("Product listed.")
        return redirect(url_for("products.view_product", product_id=product.id))

    return render_template("new_product.html")


@products_bp.route("/product/<product_id>")
@login_required
def view_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    is_owner = product.seller_id == session["user_id"]
    if product.status != "active" and not is_owner and not session.get("is_admin"):
        # spec §4.4: 차단된 상품은 소유자/관리자를 제외한 모두에게 숨긴다.
        abort(404)
    seller = db.session.get(User, product.seller_id)
    return render_template("view_product.html", product=product, seller=seller, is_owner=is_owner)


@products_bp.route("/product/<product_id>/edit", methods=["GET", "POST"])
@login_required
def edit_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    # spec §7.7: 소유권 검증 - URL의 id만 믿지 않는다 (IDOR 방지).
    if product.seller_id != session["user_id"]:
        logger.warning("IDOR attempt: user %s tried to edit product %s owned by %s",
                       session["user_id"], product_id, product.seller_id)
        abort(403)

    if request.method == "POST":
        try:
            title = validate_product_title(request.form.get("title", ""))
            description = validate_product_description(request.form.get("description", ""))
            price = validate_price(request.form.get("price", ""))
            image_filename = save_product_image(request.files.get("image"), current_app.config["UPLOAD_FOLDER"])
        except ValidationError as e:
            flash(str(e))
            return redirect(url_for("products.edit_product", product_id=product_id))

        product.title = title
        product.description = description
        product.price = price
        if image_filename:
            product.image_path = image_filename
        db.session.commit()
        flash("Product updated.")
        return redirect(url_for("products.view_product", product_id=product.id))

    return render_template("edit_product.html", product=product)


@products_bp.route("/product/<product_id>/delete", methods=["POST"])
@login_required
def delete_product(product_id):
    product = db.session.get(Product, product_id)
    if product is None:
        abort(404)
    if product.seller_id != session["user_id"]:
        logger.warning("IDOR attempt: user %s tried to delete product %s owned by %s",
                       session["user_id"], product_id, product.seller_id)
        abort(403)
    db.session.delete(product)
    db.session.commit()
    logger.info("Product deleted: %s by %s", product_id, session["user_id"])
    flash("Product deleted.")
    return redirect(url_for("products.my_products"))
