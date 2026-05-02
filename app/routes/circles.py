from flask import render_template, Blueprint, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from app.models import Circle, Note, User, CircleMember, Notification
from app import db
from functools import wraps

circles = Blueprint('circles', __name__)

def circle_admin_required(f):
    @wraps(f)
    def decorated_function(circle_id, *args, **kwargs):
        circle = Circle.query.get_or_404(circle_id)
        if not current_user.is_authenticated:
            flash('请先登录', 'warning')
            return redirect(url_for('auth.login'))
        role = current_user.get_circle_role(circle)
        if role not in ['creator', 'admin'] and not current_user.is_admin:
            flash('您没有权限执行此操作', 'danger')
            return redirect(url_for('circles.view', circle_id=circle_id))
        return f(circle_id, *args, **kwargs)
    return decorated_function

@circles.route('/')
def list():
    page = request.args.get('page', 1, type=int)
    circles = Circle.query.order_by(Circle.created_at.desc()).paginate(page=page, per_page=12)
    return render_template('circles/list.html', circles=circles)

@circles.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    if request.method == 'POST':
        name = request.form.get('name')
        description = request.form.get('description', '')
        is_public = request.form.get('is_public') == 'on'
        
        if not name:
            flash('请输入圈子名称', 'danger')
            return redirect(url_for('circles.create'))
        
        circle = Circle(
            name=name,
            description=description,
            is_public=is_public,
            creator_id=current_user.id
        )
        db.session.add(circle)
        db.session.flush()
        
        membership = CircleMember(
            user_id=current_user.id,
            circle_id=circle.id,
            role='creator'
        )
        db.session.add(membership)
        db.session.commit()
        
        flash('圈子创建成功！', 'success')
        return redirect(url_for('circles.view', circle_id=circle.id))
    
    return render_template('circles/create.html')

@circles.route('/<int:circle_id>')
def view(circle_id):
    circle = Circle.query.get_or_404(circle_id)
    page = request.args.get('page', 1, type=int)
    category = request.args.get('category', '')
    
    query = Note.query.filter_by(circle_id=circle_id, is_approved=True)
    if category:
        query = query.filter_by(category=category)
    
    notes = query.order_by(Note.created_at.desc()).paginate(page=page, per_page=10)
    
    categories = db.session.query(Note.category).filter_by(
        circle_id=circle_id, is_approved=True
    ).distinct().all()
    categories = [c[0] for c in categories if c[0]]
    
    is_member = False
    user_role = None
    if current_user.is_authenticated:
        is_member = current_user.is_member_of(circle)
        user_role = current_user.get_circle_role(circle)
    
    member_count = circle.get_member_count()
    
    return render_template('circles/view.html',
                          circle=circle,
                          notes=notes,
                          categories=categories,
                          current_category=category,
                          is_member=is_member,
                          user_role=user_role,
                          member_count=member_count)

@circles.route('/<int:circle_id>/join', methods=['POST'])
@login_required
def join(circle_id):
    circle = Circle.query.get_or_404(circle_id)
    
    if current_user.is_member_of(circle):
        flash('您已经是该圈子的成员', 'warning')
        return redirect(url_for('circles.view', circle_id=circle_id))
    
    current_user.join_circle(circle)
    
    notification = Notification(
        user_id=circle.creator_id,
        notifier_id=current_user.id,
        type='join_circle',
        circle_id=circle.id,
        message=f'{current_user.nickname or current_user.username} 加入了圈子「{circle.name}」'
    )
    db.session.add(notification)
    db.session.commit()
    
    flash('成功加入圈子！', 'success')
    return redirect(url_for('circles.view', circle_id=circle_id))

@circles.route('/<int:circle_id>/leave', methods=['POST'])
@login_required
def leave(circle_id):
    circle = Circle.query.get_or_404(circle_id)
    
    role = current_user.get_circle_role(circle)
    if role == 'creator':
        flash('创建者不能退出圈子，请先转让或解散圈子', 'danger')
        return redirect(url_for('circles.view', circle_id=circle_id))
    
    if not current_user.is_member_of(circle):
        flash('您不是该圈子的成员', 'warning')
        return redirect(url_for('circles.view', circle_id=circle_id))
    
    current_user.leave_circle(circle)
    db.session.commit()
    
    flash('已退出圈子', 'info')
    return redirect(url_for('circles.list'))

@circles.route('/<int:circle_id>/edit', methods=['GET', 'POST'])
@login_required
@circle_admin_required
def edit(circle_id):
    circle = Circle.query.get_or_404(circle_id)
    
    if request.method == 'POST':
        circle.name = request.form.get('name', circle.name)
        circle.description = request.form.get('description', circle.description)
        circle.is_public = request.form.get('is_public') == 'on'
        db.session.commit()
        
        flash('圈子信息已更新', 'success')
        return redirect(url_for('circles.view', circle_id=circle_id))
    
    return render_template('circles/edit.html', circle=circle)

@circles.route('/<int:circle_id>/members')
@login_required
def members(circle_id):
    circle = Circle.query.get_or_404(circle_id)
    page = request.args.get('page', 1, type=int)
    
    is_member = current_user.is_member_of(circle)
    if not circle.is_public and not is_member:
        flash('该圈子为私有，仅成员可查看', 'warning')
        return redirect(url_for('circles.list'))
    
    members = db.session.query(User, CircleMember).join(
        CircleMember, User.id == CircleMember.user_id
    ).filter(
        CircleMember.circle_id == circle_id
    ).order_by(
        db.case(
            (CircleMember.role == 'creator', 1),
            (CircleMember.role == 'admin', 2),
            else_=3
        ),
        CircleMember.joined_at
    ).paginate(page=page, per_page=20)
    
    user_role = current_user.get_circle_role(circle) if current_user.is_authenticated else None
    
    return render_template('circles/members.html',
                          circle=circle,
                          members=members,
                          user_role=user_role)
