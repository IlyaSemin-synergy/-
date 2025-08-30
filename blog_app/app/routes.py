from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import login_user, logout_user, current_user, login_required
from app import db
from app.models import User, Post, Comment, Tag
from app.forms import LoginForm, RegistrationForm, PostForm, CommentForm
from datetime import datetime
from sqlalchemy.orm import joinedload

main = Blueprint('main', __name__)

@main.route('/')
@main.route('/index')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.feed'))
    return render_template('index.html')

@main.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.feed'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user is None or not user.check_password(form.password.data):
            flash('Неверное имя пользователя или пароль')
            return redirect(url_for('main.login'))
        login_user(user, remember=form.remember_me.data)
        return redirect(url_for('main.feed'))
    return render_template('login.html', form=form)

@main.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('main.index'))

@main.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.feed'))
    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Регистрация прошла успешно!')
        return redirect(url_for('main.login'))
    return render_template('register.html', form=form)

@main.route('/feed')
@login_required
def feed():
    page = request.args.get('page', 1, type=int)
    tag_filter = request.args.get('tag')
    
    if tag_filter:
        posts = Post.query.join(Post.tags).filter(Tag.name == tag_filter).order_by(Post.timestamp.desc())
    else:
        posts = current_user.followed_posts()
    
    posts = posts.paginate(page=page, per_page=10, error_out=False)
    tags = Tag.query.all()
    return render_template('feed.html', posts=posts, tag_filter=tag_filter)

@main.route('/create_post', methods=['GET', 'POST'])
@login_required
def create_post():
    form = PostForm()
    if form.validate_on_submit():
        post = Post(title=form.title.data, content=form.content.data, 
                   author=current_user, visibility=form.visibility.data)
        
        # Обработка тегов с проверкой на пустоту
        if form.tags.data and form.tags.data.strip():
            tag_names = [name.strip() for name in form.tags.data.split(',')]
            for tag_name in tag_names:
                if tag_name:  # Проверяем, что название тега не пустое
                    tag = Tag.query.filter_by(name=tag_name).first()
                    if not tag:
                        tag = Tag(name=tag_name)
                        db.session.add(tag)
                    post.tags.append(tag)
        
        db.session.add(post)
        db.session.commit()
        flash('Пост опубликован!')
        return redirect(url_for('main.feed'))
    return render_template('create_post.html', form=form)

@main.route('/post/<int:post_id>', methods=['GET', 'POST'])
@login_required
def view_post(post_id):
    post = Post.query.get_or_404(post_id)
    
    # Проверка доступа к посту
    if post.visibility == 'private' and post.author != current_user:
        abort(403)
    elif post.visibility == 'on_request' and post.author != current_user and not current_user.is_following(post.author):
        abort(403)
    
    form = CommentForm()
    if form.validate_on_submit():
        comment = Comment(content=form.content.data, author=current_user, post=post)
        db.session.add(comment)
        db.session.commit()
        flash('Комментарий добавлен')
        return redirect(url_for('main.view_post', post_id=post.id))
    
    return render_template('post.html', post=post, form=form)

@main.route('/edit_post/<int:post_id>', methods=['GET', 'POST'])
@login_required
def edit_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author != current_user:
        abort(403)
    
    form = PostForm()
    if form.validate_on_submit():
        post.title = form.title.data
        post.content = form.content.data
        post.visibility = form.visibility.data
        
        # Обновление тегов с проверкой на пустоту
        post.tags.clear()
        if form.tags.data and form.tags.data.strip():
            tag_names = [name.strip() for name in form.tags.data.split(',')]
            for tag_name in tag_names:
                if tag_name:  # Проверяем, что название тега не пустое
                    tag = Tag.query.filter_by(name=tag_name).first()
                    if not tag:
                        tag = Tag(name=tag_name)
                        db.session.add(tag)
                    post.tags.append(tag)
        
        db.session.commit()
        flash('Пост обновлен')
        return redirect(url_for('main.view_post', post_id=post.id))
    elif request.method == 'GET':
        form.title.data = post.title
        form.content.data = post.content
        form.visibility.data = post.visibility
        form.tags.data = ', '.join([tag.name for tag in post.tags])
    
    return render_template('create_post.html', form=form, edit=True)

@main.route('/delete_post/<int:post_id>')
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.author != current_user:
        abort(403)
    
    db.session.delete(post)
    db.session.commit()
    flash('Пост удален')
    return redirect(url_for('main.feed'))

@main.route('/follow/<username>')
@login_required
def follow(username):
    user = User.query.filter_by(username=username).first()
    if user is None:
        flash('Пользователь не найден')
        return redirect(url_for('main.feed'))
    if user == current_user:
        flash('Вы не можете подписаться на себя')
        return redirect(url_for('main.feed'))
    current_user.follow(user)
    db.session.commit()
    flash(f'Вы подписались на {username}')
    return redirect(request.referrer or url_for('main.feed'))

@main.route('/unfollow/<username>')
@login_required
def unfollow(username):
    user = User.query.filter_by(username=username).first()
    if user is None:
        flash('Пользователь не найден')
        return redirect(url_for('main.feed'))
    if user == current_user:
        flash('Вы не можете отписаться от себя')
        return redirect(url_for('main.feed'))
    current_user.unfollow(user)
    db.session.commit()
    flash(f'Вы отписались от {username}')
    return redirect(request.referrer or url_for('main.feed'))

@main.route('/profile/<username>')
@login_required
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    page = request.args.get('page', 1, type=int)
    
    # Оптимизированный запрос с загрузкой тегов
    posts = user.posts.options(
        db.joinedload(Post.tags)
    ).order_by(Post.timestamp.desc()).paginate(page=page, per_page=10, error_out=False)
    
    return render_template('profile.html', user=user, posts=posts)
    # Обработчики ошибок
@main.app_errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@main.app_errorhandler(500)
def internal_error(error):
    db.session.rollback()  # Откатываем сессию в случае ошибки БД
    return render_template('500.html'), 500

@main.app_errorhandler(403)
def forbidden_error(error):
    return render_template('403.html'), 403