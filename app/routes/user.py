from flask import render_template, Blueprint, request, redirect, url_for, flash, current_app, session
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.models import User, Note, Favorite, Notification, Circle, CircleMember
from app import db
import os
import uuid
import re
import hashlib
import time
from datetime import datetime
from functools import wraps

user = Blueprint('user', __name__)

def generate_csrf_token():
    if 'csrf_token' not in session:
        session['csrf_token'] = hashlib.sha256(os.urandom(64)).hexdigest()
    return session['csrf_token']

def csrf_protected(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.method == 'POST':
            token = request.form.get('csrf_token') or request.headers.get('X-CSRF-Token')
            if not token or token != session.get('csrf_token'):
                flash('请刷新页面后重试', 'danger')
                return redirect(request.url)
        return f(*args, **kwargs)
    return decorated_function

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif'}

def validate_avatar(file):
    if not file:
        return False, '请选择文件'
    
    if not file.filename:
        return False, '文件名无效'
    
    if not allowed_file(file.filename):
        return False, '只支持PNG、JPG、JPEG、GIF格式的图片'
    
    try:
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        max_size = current_app.config.get('AVATAR_MAX_SIZE', 2 * 1024 * 1024)
        if file_size > max_size:
            return False, f'文件大小不能超过{max_size // (1024 * 1024)}MB'
    except Exception as e:
        current_app.logger.error(f'文件大小检查失败: {str(e)}')
        return False, '文件检查失败'
    
    return True, None

def delete_old_avatar(avatar_path):
    if not avatar_path or not avatar_path.startswith('/static/uploads/'):
        return
    
    try:
        basedir = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        file_path = os.path.join(basedir, 'app', avatar_path.lstrip('/'))
        
        if os.path.exists(file_path):
            os.remove(file_path)
            current_app.logger.info(f'已删除旧头像: {file_path}')
    except Exception as e:
        current_app.logger.error(f'删除旧头像失败: {str(e)}')

def save_avatar(file):
    valid, error = validate_avatar(file)
    if not valid:
        return None, error
    
    try:
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = secure_filename(f"avatar_{uuid.uuid4().hex[:16]}.{ext}")
        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'avatars')
        os.makedirs(upload_path, exist_ok=True)
        file_path = os.path.join(upload_path, filename)
        file.save(file_path)
        return f'/static/uploads/avatars/{filename}', None
    except Exception as e:
        current_app.logger.error(f'保存头像失败: {str(e)}')
        return None, '头像保存失败，请稍后重试'

def validate_password_strength(password):
    config = current_app.config
    min_length = config.get('PASSWORD_MIN_LENGTH', 8)
    
    errors = []
    
    if len(password) < min_length:
        errors.append(f'密码长度至少{min_length}位')
    
    if config.get('PASSWORD_REQUIRE_UPPERCASE', True) and not re.search(r'[A-Z]', password):
        errors.append('密码必须包含大写字母')
    
    if config.get('PASSWORD_REQUIRE_LOWERCASE', True) and not re.search(r'[a-z]', password):
        errors.append('密码必须包含小写字母')
    
    if config.get('PASSWORD_REQUIRE_DIGIT', True) and not re.search(r'\d', password):
        errors.append('密码必须包含数字')
    
    if config.get('PASSWORD_REQUIRE_SPECIAL', False):
        special_chars = config.get('PASSWORD_SPECIAL_CHARS', '!@#$%^&*()_+-=[]{}|;:,.<>?')
        if not re.search(f'[{re.escape(special_chars)}]', password):
            errors.append(f'密码必须包含特殊字符: {special_chars}')
    
    return errors

@user.before_request
def before_request():
    if request.method == 'POST':
        pass

@user.route('/profile')
@login_required
def profile():
    try:
        page = request.args.get('page', 1, type=int)
        per_page = current_app.config.get('PER_PAGE_DEFAULT', 10)
        
        user_circles_query = db.session.query(Circle, CircleMember).join(
            CircleMember, Circle.id == CircleMember.circle_id
        ).filter(
            CircleMember.user_id == current_user.id
        ).order_by(CircleMember.joined_at.desc())
        
        user_circles = user_circles_query.limit(6).all()
        
        recent_notes = Note.query.options(
            db.joinedload(Note.circle)
        ).filter_by(
            author_id=current_user.id
        ).order_by(Note.created_at.desc()).limit(5).all()
        
        favorites = Favorite.query.options(
            db.joinedload(Favorite.note).joinedload(Note.author),
            db.joinedload(Favorite.note).joinedload(Note.circle)
        ).filter_by(
            user_id=current_user.id
        ).order_by(Favorite.created_at.desc()).limit(5).all()
        
        csrf_token = generate_csrf_token()
        
        return render_template('user/profile.html',
                              user_circles=user_circles,
                              recent_notes=recent_notes,
                              favorites=favorites,
                              csrf_token=csrf_token)
    except Exception as e:
        current_app.logger.error(f'加载个人中心失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('main.index'))

@user.route('/edit', methods=['GET', 'POST'])
@login_required
@csrf_protected
def edit():
    if request.method == 'POST':
        try:
            new_nickname = request.form.get('nickname', '').strip()
            new_email = request.form.get('email', '').strip()
            new_bio = request.form.get('bio', '').strip()
            
            if new_email:
                existing_user = User.query.filter(
                    User.email == new_email,
                    User.id != current_user.id
                ).first()
                if existing_user:
                    flash('该邮箱已被其他用户使用', 'danger')
                    return redirect(url_for('user.edit'))
                
                current_user.email = new_email
            
            if new_nickname:
                current_user.nickname = new_nickname
            
            if new_bio:
                current_user.bio = new_bio
            elif new_bio == '':
                current_user.bio = None
            
            old_avatar = None
            if 'avatar' in request.files:
                file = request.files['avatar']
                if file and file.filename:
                    old_avatar = current_user.avatar
                    
                    saved_path, error = save_avatar(file)
                    if error:
                        flash(error, 'danger')
                        return redirect(url_for('user.edit'))
                    
                    if saved_path:
                        current_user.avatar = saved_path
            
            db.session.commit()
            
            if old_avatar and saved_path:
                delete_old_avatar(old_avatar)
            
            flash('个人信息已更新', 'success')
            return redirect(url_for('user.profile'))
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f'更新个人信息失败: {str(e)}')
            flash('更新失败，请稍后重试', 'danger')
            return redirect(url_for('user.edit'))
    
    csrf_token = generate_csrf_token()
    return render_template('user/edit.html', csrf_token=csrf_token)

@user.route('/change_password', methods=['GET', 'POST'])
@login_required
@csrf_protected
def change_password():
    if request.method == 'POST':
        try:
            old_password = request.form.get('old_password', '')
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            if not old_password or not new_password or not confirm_password:
                flash('请填写所有必填字段', 'danger')
                return redirect(url_for('user.change_password'))
            
            if not current_user.check_password(old_password):
                flash('原密码错误', 'danger')
                return redirect(url_for('user.change_password'))
            
            if new_password != confirm_password:
                flash('两次输入的新密码不一致', 'danger')
                return redirect(url_for('user.change_password'))
            
            password_errors = validate_password_strength(new_password)
            if password_errors:
                for error in password_errors:
                    flash(error, 'danger')
                return redirect(url_for('user.change_password'))
            
            if old_password == new_password:
                flash('新密码不能与原密码相同', 'danger')
                return redirect(url_for('user.change_password'))
            
            current_user.set_password(new_password)
            db.session.commit()
            
            flash('密码已更新，请使用新密码重新登录', 'success')
            return redirect(url_for('auth.logout'))
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f'修改密码失败: {str(e)}')
            flash('密码修改失败，请稍后重试', 'danger')
            return redirect(url_for('user.change_password'))
    
    csrf_token = generate_csrf_token()
    return render_template('user/change_password.html', csrf_token=csrf_token)

@user.route('/my_notes')
@login_required
def my_notes():
    try:
        page = request.args.get('page', 1, type=int)
        per_page = current_app.config.get('PER_PAGE_NOTE', 10)
        category = request.args.get('category', '')
        
        query = Note.query.options(
            db.joinedload(Note.circle)
        ).filter_by(
            author_id=current_user.id
        )
        
        if category:
            query = query.filter_by(category=category)
        
        categories = db.session.query(Note.category).filter(
            Note.author_id == current_user.id,
            Note.category.isnot(None)
        ).distinct().all()
        categories = [c[0] for c in categories if c[0]]
        
        notes = query.order_by(Note.created_at.desc()).paginate(page=page, per_page=per_page)
        
        return render_template('user/my_notes.html', 
                              notes=notes, 
                              categories=categories,
                              current_category=category)
    except Exception as e:
        current_app.logger.error(f'加载我的笔记失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('user.profile'))

@user.route('/my_favorites')
@login_required
def my_favorites():
    try:
        page = request.args.get('page', 1, type=int)
        per_page = current_app.config.get('PER_PAGE_DEFAULT', 10)
        
        favorites = Favorite.query.options(
            db.joinedload(Favorite.note).joinedload(Note.author),
            db.joinedload(Favorite.note).joinedload(Note.circle)
        ).filter_by(
            user_id=current_user.id
        ).order_by(Favorite.created_at.desc()).paginate(page=page, per_page=per_page)
        
        return render_template('user/my_favorites.html', favorites=favorites)
    except Exception as e:
        current_app.logger.error(f'加载我的收藏失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('user.profile'))

@user.route('/notifications')
@login_required
def notifications():
    try:
        page = request.args.get('page', 1, type=int)
        per_page = current_app.config.get('PER_PAGE_ADMIN', 20)
        filter_type = request.args.get('type', '')
        
        query = Notification.query.filter_by(user_id=current_user.id)
        
        if filter_type and filter_type != 'all':
            query = query.filter_by(type=filter_type)
        
        notifications = query.order_by(
            Notification.is_read.asc(),
            Notification.created_at.desc()
        ).paginate(page=page, per_page=per_page)
        
        unread_count = Notification.query.filter_by(
            user_id=current_user.id, is_read=False
        ).count()
        
        try:
            unread_notifications = Notification.query.filter_by(
                user_id=current_user.id, is_read=False
            ).all()
            
            for notification in unread_notifications:
                notification.is_read = True
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            current_app.logger.warning(f'标记通知已读失败: {str(e)}')
        
        types = db.session.query(Notification.type).filter(
            Notification.user_id == current_user.id
        ).distinct().all()
        types = [t[0] for t in types if t[0]]
        
        return render_template('user/notifications.html', 
                              notifications=notifications,
                              unread_count=unread_count,
                              current_type=filter_type,
                              types=types)
    except Exception as e:
        current_app.logger.error(f'加载通知中心失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('user.profile'))

@user.route('/my_circles')
@login_required
def my_circles():
    try:
        page = request.args.get('page', 1, type=int)
        per_page = current_app.config.get('PER_PAGE_CIRCLE', 12)
        role_filter = request.args.get('role', '')
        
        query = db.session.query(Circle, CircleMember).join(
            CircleMember, Circle.id == CircleMember.circle_id
        ).filter(
            CircleMember.user_id == current_user.id
        )
        
        if role_filter and role_filter in ['creator', 'admin', 'member']:
            query = query.filter(CircleMember.role == role_filter)
        
        total = query.count()
        query = query.order_by(CircleMember.joined_at.desc())
        
        offset = (page - 1) * per_page
        user_circles = query.offset(offset).limit(per_page).all()
        
        total_pages = (total + per_page - 1) // per_page
        
        class Pagination:
            def __init__(self, page, per_page, total, items):
                self.page = page
                self.per_page = per_page
                self.total = total
                self.items = items
                self.pages = (total + per_page - 1) // per_page if per_page > 0 else 0
            
            def iter_pages(self, left_edge=2, left_current=2, right_current=3, right_edge=2):
                pages = []
                last = 0
                for num in range(1, self.pages + 1):
                    if (num <= left_edge or
                        (num > self.page - left_current - 1 and num < self.page + right_current) or
                        num > self.pages - right_edge):
                        if last + 1 != num:
                            pages.append(None)
                        pages.append(num)
                        last = num
                return pages
            
            @property
            def has_prev(self):
                return self.page > 1
            
            @property
            def has_next(self):
                return self.page < self.pages
            
            @property
            def prev_num(self):
                return self.page - 1
            
            @property
            def next_num(self):
                return self.page + 1
        
        pagination = Pagination(page, per_page, total, user_circles)
        
        return render_template('user/my_circles.html', 
                              pagination=pagination,
                              user_circles=user_circles,
                              current_role=role_filter)
    except Exception as e:
        current_app.logger.error(f'加载我的圈子失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('user.profile'))
