from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    abort
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user
)

from sqlalchemy import or_

from extensions import db
from models import User, Post, Category, Tag
from forms import (
    LoginForm,
    RegisterForm,
    PostForm,
    CategoryForm,
    TagForm
)


bp = Blueprint("main", __name__)


# -------------------------
# Регистрация
# -------------------------

@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = RegisterForm()

    if form.validate_on_submit():

        if User.query.filter(
            or_(
                User.username == form.username.data,
                User.email == form.email.data
            )
        ).first():
            flash("Пользователь с таким логином или email уже существует")
            return render_template("register.html", form=form)

        user = User(
            username=form.username.data,
            email=form.email.data
        )

        user.set_password(form.password.data)

        db.session.add(user)
        db.session.commit()

        flash("Регистрация прошла успешно")
        return redirect(url_for("main.login"))

    return render_template("register.html", form=form)


# -------------------------
# Авторизация
# -------------------------

@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = LoginForm()

    if form.validate_on_submit():

        user = User.query.filter_by(
            username=form.username.data
        ).first()

        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Вы успешно вошли")

            next_page = request.args.get("next")

            # Защита от внешнего redirect.
            if next_page and next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)

            return redirect(url_for("main.index"))

        flash("Неверный логин или пароль")

    return render_template("login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("Вы вышли из системы")
    return redirect(url_for("main.index"))


# -------------------------
# Главная и фильтрация
# -------------------------

@bp.route("/")
def index():

    query = Post.query

    # Анонимные пользователи видят только публичные посты.
    if not current_user.is_authenticated:
        query = query.filter_by(is_private=False)

    category_id = request.args.get("category", type=int)
    author_id = request.args.get("author", type=int)
    tag_id = request.args.get("tag", type=int)

    if category_id:
        query = query.filter(
            Post.category_id == category_id
        )

    if author_id:
        query = query.filter(
            Post.user_id == author_id
        )

    if tag_id:
        query = query.filter(
            Post.tags.any(Tag.id == tag_id)
        )

    posts = query.order_by(
        Post.created_at.desc()
    ).all()

    categories = Category.query.all()
    tags = Tag.query.all()
    authors = User.query.all()

    return render_template(
        "index.html",
        posts=posts,
        categories=categories,
        tags=tags,
        authors=authors
    )


# -------------------------
# Проверка владельца поста
# -------------------------

def get_user_post(post_id):
    post = db.session.get(Post, post_id)

    if post is None:
        abort(404)

    if post.user_id != current_user.id:
        abort(403)

    return post


# -------------------------
# Создание поста
# -------------------------

@bp.route("/post/create", methods=["GET", "POST"])
@login_required
def create_post():

    form = PostForm()

    if form.validate_on_submit():

        category_name = form.category.data.strip()

        category = Category.query.filter_by(
            name=category_name,
            user_id=current_user.id
        ).first()

        if not category:
            category = Category(
                name=category_name,
                user_id=current_user.id
            )
            db.session.add(category)
            db.session.flush()

        post = Post(
            title=form.title.data,
            content=form.content.data,
            is_private=form.is_private.data,
            user_id=current_user.id,
            category_id=category.id
        )

        tag_names = {
            name.strip()
            for name in form.tags.data.split(",")
            if name.strip()
        }

        for name in tag_names:

            tag = Tag.query.filter_by(
                name=name,
                user_id=current_user.id
            ).first()

            if not tag:
                tag = Tag(
                    name=name,
                    user_id=current_user.id
                )
                db.session.add(tag)
                db.session.flush()

            post.tags.append(tag)

        db.session.add(post)
        db.session.commit()

        flash("Публикация создана")

        return redirect(url_for("main.index"))

    return render_template(
        "post_form.html",
        form=form,
        title="Создание публикации"
    )


# -------------------------
# Редактирование поста
# -------------------------

@bp.route("/post/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(post_id):

    post = get_user_post(post_id)
    form = PostForm(obj=post)

    if request.method == "GET":
        form.category.data = post.category.name
        form.tags.data = ", ".join(
            tag.name for tag in post.tags
        )

    if form.validate_on_submit():

        category_name = form.category.data.strip()

        category = Category.query.filter_by(
            name=category_name,
            user_id=current_user.id
        ).first()

        if not category:
            category = Category(
                name=category_name,
                user_id=current_user.id
            )
            db.session.add(category)
            db.session.flush()

        post.title = form.title.data
        post.content = form.content.data
        post.is_private = form.is_private.data
        post.category_id = category.id

        post.tags.clear()

        tag_names = {
            name.strip()
            for name in form.tags.data.split(",")
            if name.strip()
        }

        for name in tag_names:

            tag = Tag.query.filter_by(
                name=name,
                user_id=current_user.id
            ).first()

            if not tag:
                tag = Tag(
                    name=name,
                    user_id=current_user.id
                )
                db.session.add(tag)
                db.session.flush()

            post.tags.append(tag)

        db.session.commit()

        flash("Публикация обновлена")
        return redirect(url_for("main.index"))

    return render_template(
        "post_form.html",
        form=form,
        title="Редактирование публикации"
    )


# -------------------------
# Удаление поста
# -------------------------

@bp.route("/post/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id):

    post = get_user_post(post_id)

    db.session.delete(post)
    db.session.commit()

    flash("Публикация удалена")

    return redirect(url_for("main.index"))


# -------------------------
# CRUD категорий
# -------------------------

@bp.route("/categories", methods=["GET", "POST"])
@login_required
def categories():

    form = CategoryForm()

    if form.validate_on_submit():

        name = form.name.data.strip()

        if not name:
            flash("Название категории не может быть пустым")
        elif Category.query.filter_by(
            name=name,
            user_id=current_user.id
        ).first():
            flash("Такая категория уже существует")
        else:
            db.session.add(
                Category(name=name, user_id=current_user.id)
            )
            db.session.commit()
            flash("Категория создана")

        return redirect(url_for("main.categories"))

    items = Category.query.filter_by(
        user_id=current_user.id
    ).all()

    return render_template(
        "categories.html",
        form=form,
        items=items
    )


@bp.route("/category/<int:category_id>/edit",
          methods=["GET", "POST"])
@login_required
def edit_category(category_id):

    category = db.session.get(Category, category_id)

    if category is None:
        abort(404)

    if category.user_id != current_user.id:
        abort(403)

    form = CategoryForm(obj=category)

    if form.validate_on_submit():

        name = form.name.data.strip()

        duplicate = Category.query.filter(
            Category.name == name,
            Category.user_id == current_user.id,
            Category.id != category.id
        ).first()

        if duplicate:
            flash("Такая категория уже существует")
        else:
            category.name = name
            db.session.commit()
            flash("Категория обновлена")

        return redirect(url_for("main.categories"))

    return render_template(
        "post_form.html",
        form=form,
        title="Редактирование категории"
    )


@bp.route("/category/<int:category_id>/delete",
          methods=["POST"])
@login_required
def delete_category(category_id):

    category = db.session.get(Category, category_id)

    if category is None:
        abort(404)

    if category.user_id != current_user.id:
        abort(403)

    if category.posts:
        flash("Нельзя удалить категорию, содержащую публикации")
    else:
        db.session.delete(category)
        db.session.commit()
        flash("Категория удалена")

    return redirect(url_for("main.categories"))


# -------------------------
# CRUD тегов
# -------------------------

@bp.route("/tags", methods=["GET", "POST"])
@login_required
def tags():

    form = TagForm()

    if form.validate_on_submit():

        name = form.name.data.strip()

        if not name:
            flash("Введите название тега")
        elif Tag.query.filter_by(
            name=name,
            user_id=current_user.id
        ).first():
            flash("Такой тег уже существует")
        else:
            db.session.add(
                Tag(name=name, user_id=current_user.id)
            )
            db.session.commit()
            flash("Тег создан")

        return redirect(url_for("main.tags"))

    items = Tag.query.filter_by(
        user_id=current_user.id
    ).all()

    return render_template(
        "tags.html",
        form=form,
        items=items
    )


@bp.route("/tag/<int:tag_id>/edit", methods=["GET", "POST"])
@login_required
def edit_tag(tag_id):

    tag = db.session.get(Tag, tag_id)

    if tag is None:
        abort(404)

    if tag.user_id != current_user.id:
        abort(403)

    form = TagForm(obj=tag)

    if form.validate_on_submit():

        name = form.name.data.strip()

        duplicate = Tag.query.filter(
            Tag.name == name,
            Tag.user_id == current_user.id,
            Tag.id != tag.id
        ).first()

        if duplicate:
            flash("Такой тег уже существует")
        else:
            tag.name = name
            db.session.commit()
            flash("Тег обновлён")

        return redirect(url_for("main.tags"))

    return render_template(
        "post_form.html",
        form=form,
        title="Редактирование тега"
    )


@bp.route("/tag/<int:tag_id>/delete", methods=["POST"])
@login_required
def delete_tag(tag_id):

    tag = db.session.get(Tag, tag_id)

    if tag is None:
        abort(404)

    if tag.user_id != current_user.id:
        abort(403)

    db.session.delete(tag)
    db.session.commit()

    flash("Тег удалён")

    return redirect(url_for("main.tags"))