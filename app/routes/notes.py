from flask import render_template, Blueprint, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.models import Note, Circle, Comment, Like, Favorite, Notification, CircleMember
from app import db
import os
import json
import uuid
from datetime import datetime

notes = Blueprint('notes', __name__)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

def save_file(file):
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = secure_filename(f"{uuid.uuid4()}.{ext}")
        date_folder = datetime.now().strftime('%Y%m%d')
        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], date_folder)
        os.makedirs(upload_path, exist_ok=True)
        file_path = os.path.join(upload_path, filename)
        file.save(file_path)
        return f'/static/uploads/{date_folder}/{filename}'
    return None

@notes.route('/create/<int:circle_id>', methods=['GET', 'POST'])
@login_required
def create(circle_id):
    circle = Circle.query.get_or_404(circle_id)
    
    if not current_user.is_member_of(circle):
        flash('您需要先加入圈子才能发布笔记', 'warning')
        return redirect(url_for('circles.view', circle_id=circle_id))
    
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        category = request.form.get('category', '')
        
        if not title or not content:
            flash('请填写标题和内容', 'danger')
            return redirect(url_for('notes.create', circle_id=circle_id))
        
        images = []
        if 'images' in request.files:
            files = request.files.getlist('images')
            for file in files:
                if file.filename:
                    saved_path = save_file(file)
                    if saved_path:
                        images.append(saved_path)
        
        note = Note(
            title=title,
            content=content,
            category=category,
            images=json.dumps(images) if images else None,
            author_id=current_user.id,
            circle_id=circle_id
        )
        db.session.add(note)
        db.session.commit()
        
        flash('笔记发布成功！', 'success')
        return redirect(url_for('notes.view', note_id=note.id))
    
    categories = db.session.query(Note.category).filter_by(
        circle_id=circle_id, is_approved=True
    ).distinct().all()
    categories = [c[0] for c in categories if c[0]]
    
    return render_template('notes/create.html', circle=circle, categories=categories)

@notes.route('/<int:note_id>')
def view(note_id):
    note = Note.query.get_or_404(note_id)
    circle = note.circle
    
    if not note.is_approved:
        if not current_user.is_authenticated or (not current_user.is_admin and note.author_id != current_user.id):
            flash('该笔记正在审核中', 'warning')
            return redirect(url_for('main.index'))
    
    note.view_count += 1
    db.session.commit()
    
    comments = Comment.query.filter_by(note_id=note_id, is_approved=True).order_by(
        Comment.created_at.desc()
    ).all()
    
    is_liked = False
    is_favorited = False
    is_author = False
    is_member = False
    
    if current_user.is_authenticated:
        is_liked = note.is_liked_by(current_user)
        is_favorited = note.is_favorited_by(current_user)
        is_author = note.author_id == current_user.id
        is_member = current_user.is_member_of(circle)
    
    like_count = note.get_like_count()
    comment_count = note.get_comment_count()
    
    return render_template('notes/view.html',
                          note=note,
                          circle=circle,
                          comments=comments,
                          is_liked=is_liked,
                          is_favorited=is_favorited,
                          is_author=is_author,
                          is_member=is_member,
                          like_count=like_count,
                          comment_count=comment_count)

@notes.route('/<int:note_id>/edit', methods=['GET', 'POST'])
@login_required
def edit(note_id):
    note = Note.query.get_or_404(note_id)
    
    if note.author_id != current_user.id and not current_user.is_admin:
        flash('您没有权限编辑此笔记', 'danger')
        return redirect(url_for('notes.view', note_id=note_id))
    
    if request.method == 'POST':
        note.title = request.form.get('title', note.title)
        note.content = request.form.get('content', note.content)
        note.category = request.form.get('category', note.category)
        
        if 'images' in request.files:
            files = request.files.getlist('images')
            existing_images = note.get_images_list()
            
            for file in files:
                if file.filename:
                    saved_path = save_file(file)
                    if saved_path:
                        existing_images.append(saved_path)
            
            note.images = json.dumps(existing_images) if existing_images else None
        
        db.session.commit()
        flash('笔记已更新', 'success')
        return redirect(url_for('notes.view', note_id=note_id))
    
    categories = db.session.query(Note.category).filter_by(
        circle_id=note.circle_id, is_approved=True
    ).distinct().all()
    categories = [c[0] for c in categories if c[0]]
    
    return render_template('notes/edit.html', note=note, categories=categories)

@notes.route('/<int:note_id>/delete', methods=['POST'])
@login_required
def delete(note_id):
    note = Note.query.get_or_404(note_id)
    circle_id = note.circle_id
    
    if note.author_id != current_user.id and not current_user.is_admin:
        flash('您没有权限删除此笔记', 'danger')
        return redirect(url_for('notes.view', note_id=note_id))
    
    db.session.delete(note)
    db.session.commit()
    
    flash('笔记已删除', 'success')
    return redirect(url_for('circles.view', circle_id=circle_id))

@notes.route('/<int:note_id>/like', methods=['POST'])
@login_required
def like(note_id):
    note = Note.query.get_or_404(note_id)
    
    if note.is_liked_by(current_user):
        Like.query.filter_by(user_id=current_user.id, note_id=note_id).delete()
        liked = False
    else:
        like = Like(user_id=current_user.id, note_id=note_id)
        db.session.add(like)
        liked = True
        
        if note.author_id != current_user.id:
            notification = Notification(
                user_id=note.author_id,
                notifier_id=current_user.id,
                type='like',
                note_id=note.id,
                message=f'{current_user.nickname or current_user.username} 赞了您的笔记「{note.title}」'
            )
            db.session.add(notification)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'liked': liked,
        'count': note.get_like_count()
    })

@notes.route('/<int:note_id>/favorite', methods=['POST'])
@login_required
def favorite(note_id):
    note = Note.query.get_or_404(note_id)
    
    if note.is_favorited_by(current_user):
        Favorite.query.filter_by(user_id=current_user.id, note_id=note_id).delete()
        favorited = False
    else:
        favorite = Favorite(user_id=current_user.id, note_id=note_id)
        db.session.add(favorite)
        favorited = True
        
        if note.author_id != current_user.id:
            notification = Notification(
                user_id=note.author_id,
                notifier_id=current_user.id,
                type='favorite',
                note_id=note.id,
                message=f'{current_user.nickname or current_user.username} 收藏了您的笔记「{note.title}」'
            )
            db.session.add(notification)
    
    db.session.commit()
    
    return jsonify({
        'success': True,
        'favorited': favorited
    })

@notes.route('/<int:note_id>/comment', methods=['POST'])
@login_required
def comment(note_id):
    note = Note.query.get_or_404(note_id)
    content = request.form.get('content')
    parent_id = request.form.get('parent_id', type=int)
    
    if not content:
        flash('请输入评论内容', 'danger')
        return redirect(url_for('notes.view', note_id=note_id))
    
    comment = Comment(
        content=content,
        author_id=current_user.id,
        note_id=note_id,
        parent_id=parent_id
    )
    db.session.add(comment)
    
    if note.author_id != current_user.id:
        notification = Notification(
            user_id=note.author_id,
            notifier_id=current_user.id,
            type='comment',
            note_id=note.id,
            message=f'{current_user.nickname or current_user.username} 评论了您的笔记「{note.title}」'
        )
        db.session.add(notification)
    
    db.session.commit()
    flash('评论成功', 'success')
    return redirect(url_for('notes.view', note_id=note_id))
