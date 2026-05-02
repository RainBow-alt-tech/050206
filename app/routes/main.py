from flask import render_template, Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.models import Circle, Note, User, CircleMember
from app import db
from sqlalchemy import or_

main = Blueprint('main', __name__)

@main.route('/')
def index():
    page = request.args.get('page', 1, type=int)
    search_query = request.args.get('q', '')
    
    if search_query:
        notes = Note.query.filter(
            Note.is_approved == True,
            or_(
                Note.title.contains(search_query),
                Note.content.contains(search_query)
            )
        ).order_by(Note.created_at.desc()).paginate(page=page, per_page=10)
    else:
        notes = Note.query.filter_by(is_approved=True).order_by(
            Note.created_at.desc()
        ).paginate(page=page, per_page=10)
    
    hot_circles = db.session.query(
        Circle, db.func.count(CircleMember.id).label('member_count')
    ).outerjoin(CircleMember).group_by(Circle.id).order_by(
        db.desc('member_count')
    ).limit(5).all()
    
    hot_notes = Note.query.filter_by(is_approved=True).order_by(
        Note.view_count.desc()
    ).limit(5).all()
    
    return render_template('index.html', 
                          notes=notes, 
                          hot_circles=hot_circles,
                          hot_notes=hot_notes,
                          search_query=search_query)

@main.route('/search')
def search():
    query = request.args.get('q', '')
    page = request.args.get('page', 1, type=int)
    search_type = request.args.get('type', 'note')
    
    if search_type == 'circle':
        circles = Circle.query.filter(
            Circle.name.contains(query) | Circle.description.contains(query)
        ).order_by(Circle.created_at.desc()).paginate(page=page, per_page=10)
        return render_template('search_circles.html', circles=circles, query=query)
    else:
        notes = Note.query.filter(
            Note.is_approved == True,
            (Note.title.contains(query) | Note.content.contains(query))
        ).order_by(Note.created_at.desc()).paginate(page=page, per_page=10)
        return render_template('search_notes.html', notes=notes, query=query)
