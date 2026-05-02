from flask import render_template, Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from functools import wraps
from app.models import User, Note, Circle, Comment, Notification
from app import db

admin = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

@admin.route('/')
@login_required
@admin_required
def index():
    user_count = User.query.count()
    note_count = Note.query.count()
    circle_count = Circle.query.count()
    pending_notes = Note.query.filter_by(is_approved=False).count()
    pending_comments = Comment.query.filter_by(is_approved=False).count()
    
    recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
    recent_notes = Note.query.order_by(Note.created_at.desc()).limit(10).all()
    
    return render_template('admin/index.html',
                          user_count=user_count,
                          note_count=note_count,
                          circle_count=circle_count,
                          pending_notes=pending_notes,
                          pending_comments=pending_comments,
                          recent_users=recent_users,
                          recent_notes=recent_notes)

@admin.route('/users')
@login_required
@admin_required
def users():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    
    query = User.query
    if search:
        query = query.filter(
            User.username.contains(search) | 
            User.email.contains(search) |
            User.nickname.contains(search)
        )
    
    users = query.order_by(User.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/users.html', users=users, search=search)

@admin.route('/users/<int:user_id>/toggle_active', methods=['POST'])
@login_required
@admin_required
def toggle_user_active(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.is_admin:
        flash('不能禁用管理员账户', 'danger')
        return redirect(url_for('admin.users'))
    
    user.is_active = not user.is_active
    db.session.commit()
    
    status = '启用' if user.is_active else '禁用'
    flash(f'用户 {user.username} 已{status}', 'success')
    return redirect(url_for('admin.users'))

@admin.route('/users/<int:user_id>/toggle_admin', methods=['POST'])
@login_required
@admin_required
def toggle_user_admin(user_id):
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        flash('不能修改自己的管理员权限', 'danger')
        return redirect(url_for('admin.users'))
    
    user.is_admin = not user.is_admin
    db.session.commit()
    
    status = '提升为管理员' if user.is_admin else '取消管理员权限'
    flash(f'用户 {user.username} 已{status}', 'success')
    return redirect(url_for('admin.users'))

@admin.route('/notes')
@login_required
@admin_required
def notes():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'all')
    
    query = Note.query
    if status == 'pending':
        query = query.filter_by(is_approved=False)
    elif status == 'approved':
        query = query.filter_by(is_approved=True)
    
    notes = query.order_by(Note.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/notes.html', notes=notes, current_status=status)

@admin.route('/notes/<int:note_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_note(note_id):
    note = Note.query.get_or_404(note_id)
    note.is_approved = True
    db.session.commit()
    
    notification = Notification(
        user_id=note.author_id,
        type='system',
        note_id=note.id,
        message=f'您的笔记「{note.title}」已通过审核'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('笔记已审核通过', 'success')
    return redirect(url_for('admin.notes', status='pending'))

@admin.route('/notes/<int:note_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_note(note_id):
    note = Note.query.get_or_404(note_id)
    
    notification = Notification(
        user_id=note.author_id,
        type='system',
        note_id=note.id,
        message=f'您的笔记「{note.title}」未通过审核，已被删除'
    )
    db.session.add(notification)
    
    db.session.delete(note)
    db.session.commit()
    
    flash('笔记已拒绝并删除', 'success')
    return redirect(url_for('admin.notes', status='pending'))

@admin.route('/circles')
@login_required
@admin_required
def circles():
    page = request.args.get('page', 1, type=int)
    circles = Circle.query.order_by(Circle.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/circles.html', circles=circles)

@admin.route('/circles/<int:circle_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_circle(circle_id):
    circle = Circle.query.get_or_404(circle_id)
    
    for membership in circle.members:
        notification = Notification(
            user_id=membership.user_id,
            type='system',
            circle_id=circle.id,
            message=f'圈子「{circle.name}」已被管理员删除'
        )
        db.session.add(notification)
    
    db.session.delete(circle)
    db.session.commit()
    
    flash('圈子已删除', 'success')
    return redirect(url_for('admin.circles'))

@admin.route('/comments')
@login_required
@admin_required
def comments():
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', 'all')
    
    query = Comment.query
    if status == 'pending':
        query = query.filter_by(is_approved=False)
    elif status == 'approved':
        query = query.filter_by(is_approved=True)
    
    comments = query.order_by(Comment.created_at.desc()).paginate(page=page, per_page=20)
    return render_template('admin/comments.html', comments=comments, current_status=status)

@admin.route('/comments/<int:comment_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    comment.is_approved = True
    db.session.commit()
    
    flash('评论已审核通过', 'success')
    return redirect(url_for('admin.comments', status='pending'))

@admin.route('/comments/<int:comment_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)
    db.session.delete(comment)
    db.session.commit()
    
    flash('评论已删除', 'success')
    return redirect(url_for('admin.comments'))
