from flask import render_template, Blueprint, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user
from functools import wraps
from app.models import User, Note, Circle, Comment, Notification, Like, Favorite
from app import db
from datetime import datetime, timedelta
from sqlalchemy import func, case

admin = Blueprint('admin', __name__)

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('您没有权限访问此页面', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function

def get_date_range(range_type='week'):
    today = datetime.now().date()
    
    if range_type == 'day':
        start_date = today
        end_date = today
    elif range_type == 'week':
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=6)
    elif range_type == 'month':
        start_date = today.replace(day=1)
        if today.month == 12:
            next_month = today.replace(year=today.year + 1, month=1, day=1)
        else:
            next_month = today.replace(month=today.month + 1, day=1)
        end_date = next_month - timedelta(days=1)
    elif range_type == 'year':
        start_date = today.replace(month=1, day=1)
        end_date = today.replace(month=12, day=31)
    else:
        start_date = today - timedelta(days=7)
        end_date = today
    
    return start_date, end_date

@admin.route('/')
@login_required
@admin_required
def index():
    try:
        range_type = request.args.get('range', 'week')
        start_date, end_date = get_date_range(range_type)
        
        start_datetime = datetime.combine(start_date, datetime.min.time())
        end_datetime = datetime.combine(end_date, datetime.max.time())
        
        user_count = User.query.count()
        note_count = Note.query.count()
        circle_count = Circle.query.count()
        pending_notes = Note.query.filter_by(is_approved=False).count()
        pending_comments = Comment.query.filter_by(is_approved=False).count()
        
        new_users_period = User.query.filter(
            User.created_at >= start_datetime,
            User.created_at <= end_datetime
        ).count()
        
        new_notes_period = Note.query.filter(
            Note.created_at >= start_datetime,
            Note.created_at <= end_datetime
        ).count()
        
        new_comments_period = Comment.query.filter(
            Comment.created_at >= start_datetime,
            Comment.created_at <= end_datetime
        ).count()
        
        active_users = User.query.join(Note).filter(
            Note.created_at >= start_datetime
        ).distinct().count()
        
        top_circles = db.session.query(
            Circle,
            func.count(Note.id).label('note_count')
        ).outerjoin(Note).group_by(Circle.id).order_by(
            func.count(Note.id).desc()
        ).limit(5).all()
        
        top_users = db.session.query(
            User,
            func.count(Note.id).label('note_count')
        ).outerjoin(Note).group_by(User.id).order_by(
            func.count(Note.id).desc()
        ).limit(5).all()
        
        recent_users = User.query.order_by(User.created_at.desc()).limit(10).all()
        recent_notes = Note.query.options(
            db.joinedload(Note.author),
            db.joinedload(Note.circle)
        ).order_by(Note.created_at.desc()).limit(10).all()
        
        return render_template('admin/index.html',
                              user_count=user_count,
                              note_count=note_count,
                              circle_count=circle_count,
                              pending_notes=pending_notes,
                              pending_comments=pending_comments,
                              new_users_period=new_users_period,
                              new_notes_period=new_notes_period,
                              new_comments_period=new_comments_period,
                              active_users=active_users,
                              top_circles=top_circles,
                              top_users=top_users,
                              recent_users=recent_users,
                              recent_notes=recent_notes,
                              current_range=range_type,
                              start_date=start_date,
                              end_date=end_date)
    except Exception as e:
        current_app.logger.error(f'加载仪表盘失败: {str(e)}')
        flash('加载仪表盘失败，请稍后重试', 'danger')
        return redirect(url_for('main.index'))

@admin.route('/api/chart_data')
@login_required
@admin_required
def chart_data():
    try:
        range_type = request.args.get('range', 'week')
        start_date, end_date = get_date_range(range_type)
        
        start_datetime = datetime.combine(start_date, datetime.min.time())
        end_datetime = datetime.combine(end_date, datetime.max.time())
        
        if range_type == 'day':
            interval = 'hour'
            format_str = '%Y-%m-%d %H:00'
            delta = timedelta(hours=1)
            labels = []
            current = start_datetime
            while current <= end_datetime:
                labels.append(current.strftime('%H:00'))
                current += delta
        else:
            interval = 'day'
            format_str = '%Y-%m-%d'
            delta = timedelta(days=1)
            labels = []
            current = start_date
            while current <= end_date:
                labels.append(current.strftime('%m-%d'))
                current += delta
        
        user_trend = []
        note_trend = []
        comment_trend = []
        
        for label in labels:
            if interval == 'hour':
                try:
                    hour = int(label.split(':')[0])
                    start_hour = datetime.combine(start_date, datetime.min.time()) + timedelta(hours=hour)
                    end_hour = start_hour + timedelta(hours=1)
                    
                    user_count = User.query.filter(
                        User.created_at >= start_hour,
                        User.created_at < end_hour
                    ).count()
                    
                    note_count = Note.query.filter(
                        Note.created_at >= start_hour,
                        Note.created_at < end_hour
                    ).count()
                    
                    comment_count = Comment.query.filter(
                        Comment.created_at >= start_hour,
                        Comment.created_at < end_hour
                    ).count()
                except:
                    user_count = 0
                    note_count = 0
                    comment_count = 0
            else:
                try:
                    parts = label.split('-')
                    month = int(parts[0])
                    day = int(parts[1])
                    year = start_date.year
                    
                    if month < start_date.month and day < start_date.day:
                        year = end_date.year
                    
                    day_start = datetime(year, month, day, 0, 0, 0)
                    day_end = day_start + timedelta(days=1)
                    
                    user_count = User.query.filter(
                        User.created_at >= day_start,
                        User.created_at < day_end
                    ).count()
                    
                    note_count = Note.query.filter(
                        Note.created_at >= day_start,
                        Note.created_at < day_end
                    ).count()
                    
                    comment_count = Comment.query.filter(
                        Comment.created_at >= day_start,
                        Comment.created_at < day_end
                    ).count()
                except:
                    user_count = 0
                    note_count = 0
                    comment_count = 0
            
            user_trend.append(user_count)
            note_trend.append(note_count)
            comment_trend.append(comment_count)
        
        category_stats = db.session.query(
            Note.category,
            func.count(Note.id).label('count')
        ).filter(
            Note.category.isnot(None),
            Note.created_at >= start_datetime,
            Note.created_at <= end_datetime
        ).group_by(Note.category).all()
        
        category_labels = [c[0] or '未分类' for c in category_stats]
        category_data = [c[1] for c in category_stats]
        
        if not category_labels:
            all_categories = db.session.query(
                Note.category,
                func.count(Note.id).label('count')
            ).filter(
                Note.category.isnot(None)
            ).group_by(Note.category).limit(10).all()
            category_labels = [c[0] or '未分类' for c in all_categories]
            category_data = [c[1] for c in all_categories]
        
        return jsonify({
            'labels': labels,
            'user_trend': user_trend,
            'note_trend': note_trend,
            'comment_trend': comment_trend,
            'category_labels': category_labels,
            'category_data': category_data,
            'range_type': range_type
        })
    except Exception as e:
        current_app.logger.error(f'获取图表数据失败: {str(e)}')
        return jsonify({'error': str(e)}), 500

@admin.route('/users')
@login_required
@admin_required
def users():
    try:
        page = request.args.get('page', 1, type=int)
        search = request.args.get('search', '')
        status_filter = request.args.get('status', '')
        per_page = current_app.config.get('PER_PAGE_ADMIN', 20)
        
        query = User.query
        
        if search:
            query = query.filter(
                User.username.contains(search) | 
                User.email.contains(search) |
                User.nickname.contains(search)
            )
        
        if status_filter == 'active':
            query = query.filter_by(is_active=True)
        elif status_filter == 'inactive':
            query = query.filter_by(is_active=False)
        elif status_filter == 'admin':
            query = query.filter_by(is_admin=True)
        
        users = query.order_by(User.created_at.desc()).paginate(page=page, per_page=per_page)
        
        return render_template('admin/users.html', 
                              users=users, 
                              search=search,
                              current_status=status_filter)
    except Exception as e:
        current_app.logger.error(f'加载用户管理失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('admin.index'))

@admin.route('/users/batch', methods=['POST'])
@login_required
@admin_required
def batch_users():
    try:
        action = request.form.get('action', '')
        user_ids = request.form.getlist('user_ids')
        
        if not user_ids:
            flash('请选择要操作的用户', 'warning')
            return redirect(url_for('admin.users'))
        
        if action == 'activate':
            count = User.query.filter(User.id.in_(user_ids)).update(
                {'is_active': True}, synchronize_session=False
            )
            db.session.commit()
            flash(f'已激活 {count} 个用户', 'success')
        elif action == 'deactivate':
            users = User.query.filter(User.id.in_(user_ids)).all()
            count = 0
            for user in users:
                if not user.is_admin:
                    user.is_active = False
                    count += 1
            db.session.commit()
            flash(f'已禁用 {count} 个用户（管理员账户无法禁用）', 'success')
        elif action == 'delete':
            users = User.query.filter(User.id.in_(user_ids)).all()
            count = 0
            for user in users:
                if not user.is_admin and user.id != current_user.id:
                    db.session.delete(user)
                    count += 1
            db.session.commit()
            flash(f'已删除 {count} 个用户', 'success')
        else:
            flash('无效的操作', 'danger')
        
        return redirect(url_for('admin.users'))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'批量操作用户失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.users'))

@admin.route('/users/<int:user_id>/toggle_active', methods=['POST'])
@login_required
@admin_required
def toggle_user_active(user_id):
    try:
        user = User.query.get_or_404(user_id)
        
        if user.is_admin:
            flash('不能禁用管理员账户', 'danger')
            return redirect(url_for('admin.users'))
        
        user.is_active = not user.is_active
        db.session.commit()
        
        status = '启用' if user.is_active else '禁用'
        flash(f'用户 {user.username} 已{status}', 'success')
        return redirect(url_for('admin.users'))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'切换用户状态失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.users'))

@admin.route('/users/<int:user_id>/toggle_admin', methods=['POST'])
@login_required
@admin_required
def toggle_user_admin(user_id):
    try:
        user = User.query.get_or_404(user_id)
        
        if user.id == current_user.id:
            flash('不能修改自己的管理员权限', 'danger')
            return redirect(url_for('admin.users'))
        
        user.is_admin = not user.is_admin
        db.session.commit()
        
        status = '提升为管理员' if user.is_admin else '取消管理员权限'
        flash(f'用户 {user.username} 已{status}', 'success')
        return redirect(url_for('admin.users'))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'切换管理员权限失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.users'))

@admin.route('/notes')
@login_required
@admin_required
def notes():
    try:
        page = request.args.get('page', 1, type=int)
        status = request.args.get('status', 'all')
        search = request.args.get('search', '')
        per_page = current_app.config.get('PER_PAGE_ADMIN', 20)
        
        query = Note.query.options(
            db.joinedload(Note.author),
            db.joinedload(Note.circle)
        )
        
        if status == 'pending':
            query = query.filter_by(is_approved=False)
        elif status == 'approved':
            query = query.filter_by(is_approved=True)
        
        if search:
            query = query.filter(
                Note.title.contains(search) |
                Note.content.contains(search)
            )
        
        notes = query.order_by(Note.created_at.desc()).paginate(page=page, per_page=per_page)
        pending_count = Note.query.filter_by(is_approved=False).count()
        
        return render_template('admin/notes.html', 
                              notes=notes, 
                              current_status=status,
                              search=search,
                              pending_count=pending_count)
    except Exception as e:
        current_app.logger.error(f'加载笔记管理失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('admin.index'))

@admin.route('/notes/batch', methods=['POST'])
@login_required
@admin_required
def batch_notes():
    try:
        action = request.form.get('action', '')
        note_ids = request.form.getlist('note_ids')
        
        if not note_ids:
            flash('请选择要操作的笔记', 'warning')
            return redirect(url_for('admin.notes'))
        
        notes = Note.query.filter(Note.id.in_(note_ids)).all()
        
        if action == 'approve':
            count = 0
            for note in notes:
                if not note.is_approved:
                    note.is_approved = True
                    notification = Notification(
                        user_id=note.author_id,
                        type='system',
                        note_id=note.id,
                        message=f'您的笔记「{note.title}」已通过审核'
                    )
                    db.session.add(notification)
                    count += 1
            db.session.commit()
            flash(f'已审核通过 {count} 篇笔记', 'success')
        elif action == 'reject':
            count = 0
            for note in notes:
                notification = Notification(
                    user_id=note.author_id,
                    type='system',
                    note_id=note.id,
                    message=f'您的笔记「{note.title}」未通过审核，已被删除'
                )
                db.session.add(notification)
                db.session.delete(note)
                count += 1
            db.session.commit()
            flash(f'已拒绝并删除 {count} 篇笔记', 'success')
        elif action == 'delete':
            count = 0
            for note in notes:
                db.session.delete(note)
                count += 1
            db.session.commit()
            flash(f'已删除 {count} 篇笔记', 'success')
        else:
            flash('无效的操作', 'danger')
        
        return redirect(url_for('admin.notes', status=request.args.get('status', 'all')))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'批量操作笔记失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.notes'))

@admin.route('/notes/<int:note_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_note(note_id):
    try:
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
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'审核笔记失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.notes'))

@admin.route('/notes/<int:note_id>/reject', methods=['POST'])
@login_required
@admin_required
def reject_note(note_id):
    try:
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
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'拒绝笔记失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.notes'))

@admin.route('/circles')
@login_required
@admin_required
def circles():
    try:
        page = request.args.get('page', 1, type=int)
        search = request.args.get('search', '')
        visibility = request.args.get('visibility', '')
        per_page = current_app.config.get('PER_PAGE_ADMIN', 20)
        
        query = Circle.query.options(
            db.joinedload(Circle.creator)
        )
        
        if search:
            query = query.filter(
                Circle.name.contains(search) |
                Circle.description.contains(search)
            )
        
        if visibility == 'public':
            query = query.filter_by(is_public=True)
        elif visibility == 'private':
            query = query.filter_by(is_public=False)
        
        circles = query.order_by(Circle.created_at.desc()).paginate(page=page, per_page=per_page)
        
        return render_template('admin/circles.html', 
                              circles=circles,
                              search=search,
                              current_visibility=visibility)
    except Exception as e:
        current_app.logger.error(f'加载圈子管理失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('admin.index'))

@admin.route('/circles/batch', methods=['POST'])
@login_required
@admin_required
def batch_circles():
    try:
        action = request.form.get('action', '')
        circle_ids = request.form.getlist('circle_ids')
        
        if not circle_ids:
            flash('请选择要操作的圈子', 'warning')
            return redirect(url_for('admin.circles'))
        
        if action == 'delete':
            circles = Circle.query.filter(Circle.id.in_(circle_ids)).all()
            count = 0
            for circle in circles:
                for membership in circle.members:
                    notification = Notification(
                        user_id=membership.user_id,
                        type='system',
                        circle_id=circle.id,
                        message=f'圈子「{circle.name}」已被管理员删除'
                    )
                    db.session.add(notification)
                
                db.session.delete(circle)
                count += 1
            db.session.commit()
            flash(f'已删除 {count} 个圈子', 'success')
        else:
            flash('无效的操作', 'danger')
        
        return redirect(url_for('admin.circles'))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'批量操作圈子失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.circles'))

@admin.route('/circles/<int:circle_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_circle(circle_id):
    try:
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
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'删除圈子失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.circles'))

@admin.route('/comments')
@login_required
@admin_required
def comments():
    try:
        page = request.args.get('page', 1, type=int)
        status = request.args.get('status', 'all')
        search = request.args.get('search', '')
        per_page = current_app.config.get('PER_PAGE_ADMIN', 20)
        
        query = Comment.query.options(
            db.joinedload(Comment.author),
            db.joinedload(Comment.note)
        )
        
        if status == 'pending':
            query = query.filter_by(is_approved=False)
        elif status == 'approved':
            query = query.filter_by(is_approved=True)
        
        if search:
            query = query.filter(Comment.content.contains(search))
        
        comments = query.order_by(Comment.created_at.desc()).paginate(page=page, per_page=per_page)
        pending_count = Comment.query.filter_by(is_approved=False).count()
        
        return render_template('admin/comments.html', 
                              comments=comments, 
                              current_status=status,
                              search=search,
                              pending_count=pending_count)
    except Exception as e:
        current_app.logger.error(f'加载评论管理失败: {str(e)}')
        flash('加载页面失败，请稍后重试', 'danger')
        return redirect(url_for('admin.index'))

@admin.route('/comments/batch', methods=['POST'])
@login_required
@admin_required
def batch_comments():
    try:
        action = request.form.get('action', '')
        comment_ids = request.form.getlist('comment_ids')
        
        if not comment_ids:
            flash('请选择要操作的评论', 'warning')
            return redirect(url_for('admin.comments'))
        
        if action == 'approve':
            count = Comment.query.filter(Comment.id.in_(comment_ids)).update(
                {'is_approved': True}, synchronize_session=False
            )
            db.session.commit()
            flash(f'已审核通过 {count} 条评论', 'success')
        elif action == 'delete':
            comments = Comment.query.filter(Comment.id.in_(comment_ids)).all()
            count = len(comments)
            for comment in comments:
                db.session.delete(comment)
            db.session.commit()
            flash(f'已删除 {count} 条评论', 'success')
        else:
            flash('无效的操作', 'danger')
        
        return redirect(url_for('admin.comments', status=request.args.get('status', 'all')))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'批量操作评论失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.comments'))

@admin.route('/comments/<int:comment_id>/approve', methods=['POST'])
@login_required
@admin_required
def approve_comment(comment_id):
    try:
        comment = Comment.query.get_or_404(comment_id)
        comment.is_approved = True
        db.session.commit()
        
        flash('评论已审核通过', 'success')
        return redirect(url_for('admin.comments', status='pending'))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'审核评论失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.comments'))

@admin.route('/comments/<int:comment_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_comment(comment_id):
    try:
        comment = Comment.query.get_or_404(comment_id)
        db.session.delete(comment)
        db.session.commit()
        
        flash('评论已删除', 'success')
        return redirect(url_for('admin.comments'))
    except Exception as e:
        db.session.rollback()
        current_app.logger.error(f'删除评论失败: {str(e)}')
        flash('操作失败，请稍后重试', 'danger')
        return redirect(url_for('admin.comments'))
