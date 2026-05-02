from flask import render_template, Blueprint, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.models import User, Note, Favorite, Notification, Circle, CircleMember
from app import db
import os
import uuid
from datetime import datetime

user = Blueprint('user', __name__)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in {'png', 'jpg', 'jpeg', 'gif'}

def save_avatar(file):
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = secure_filename(f"avatar_{uuid.uuid4()}.{ext}")
        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], 'avatars')
        os.makedirs(upload_path, exist_ok=True)
        file_path = os.path.join(upload_path, filename)
        file.save(file_path)
        return f'/static/uploads/avatars/{filename}'
    return None

@user.route('/profile')
@login_required
def profile():
    user_circles = db.session.query(Circle, CircleMember).join(
        CircleMember, Circle.id == CircleMember.circle_id
    ).filter(
        CircleMember.user_id == current_user.id
    ).order_by(CircleMember.joined_at.desc()).all()
    
    recent_notes = Note.query.filter_by(
        author_id=current_user.id
    ).order_by(Note.created_at.desc()).limit(5).all()
    
    favorites = Favorite.query.filter_by(
        user_id=current_user.id
    ).order_by(Favorite.created_at.desc()).limit(5).all()
    
    return render_template('user/profile.html',
                          user_circles=user_circles,
                          recent_notes=recent_notes,
                          favorites=favorites)

@user.route('/edit', methods=['GET', 'POST'])
@login_required
def edit():
    if request.method == 'POST':
        current_user.nickname = request.form.get('nickname', current_user.nickname)
        current_user.email = request.form.get('email', current_user.email)
        current_user.bio = request.form.get('bio', current_user.bio)
        
        if 'avatar' in request.files:
            file = request.files['avatar']
            if file.filename:
                saved_path = save_avatar(file)
                if saved_path:
                    current_user.avatar = saved_path
        
        db.session.commit()
        flash('个人信息已更新', 'success')
        return redirect(url_for('user.profile'))
    
    return render_template('user/edit.html')

@user.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        old_password = request.form.get('old_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        if not current_user.check_password(old_password):
            flash('原密码错误', 'danger')
            return redirect(url_for('user.change_password'))
        
        if new_password != confirm_password:
            flash('两次输入的新密码不一致', 'danger')
            return redirect(url_for('user.change_password'))
        
        if len(new_password) < 6:
            flash('密码长度至少6位', 'danger')
            return redirect(url_for('user.change_password'))
        
        current_user.set_password(new_password)
        db.session.commit()
        flash('密码已更新', 'success')
        return redirect(url_for('user.profile'))
    
    return render_template('user/change_password.html')

@user.route('/my_notes')
@login_required
def my_notes():
    page = request.args.get('page', 1, type=int)
    notes = Note.query.filter_by(
        author_id=current_user.id
    ).order_by(Note.created_at.desc()).paginate(page=page, per_page=10)
    return render_template('user/my_notes.html', notes=notes)

@user.route('/my_favorites')
@login_required
def my_favorites():
    page = request.args.get('page', 1, type=int)
    favorites = Favorite.query.filter_by(
        user_id=current_user.id
    ).order_by(Favorite.created_at.desc()).paginate(page=page, per_page=10)
    return render_template('user/my_favorites.html', favorites=favorites)

@user.route('/notifications')
@login_required
def notifications():
    page = request.args.get('page', 1, type=int)
    
    notifications = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(Notification.created_at.desc()).paginate(page=page, per_page=20)
    
    unread_notifications = Notification.query.filter_by(
        user_id=current_user.id, is_read=False
    ).all()
    
    for notification in unread_notifications:
        notification.is_read = True
    db.session.commit()
    
    return render_template('user/notifications.html', notifications=notifications)

@user.route('/my_circles')
@login_required
def my_circles():
    user_circles = db.session.query(Circle, CircleMember).join(
        CircleMember, Circle.id == CircleMember.circle_id
    ).filter(
        CircleMember.user_id == current_user.id
    ).order_by(CircleMember.joined_at.desc()).all()
    
    return render_template('user/my_circles.html', user_circles=user_circles)
