from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    nickname = db.Column(db.String(80))
    avatar = db.Column(db.String(200))
    bio = db.Column(db.Text)
    is_admin = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    circles_created = db.relationship('Circle', backref='creator', lazy='dynamic')
    notes = db.relationship('Note', backref='author', lazy='dynamic')
    comments = db.relationship('Comment', backref='author', lazy='dynamic')
    likes = db.relationship('Like', backref='user', lazy='dynamic')
    favorites = db.relationship('Favorite', backref='user', lazy='dynamic')
    notifications = db.relationship('Notification', backref='user', lazy='dynamic')
    circle_memberships = db.relationship('CircleMember', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def join_circle(self, circle, role='member'):
        if not self.is_member_of(circle):
            membership = CircleMember(user_id=self.id, circle_id=circle.id, role=role)
            db.session.add(membership)
            return True
        return False
    
    def leave_circle(self, circle):
        membership = CircleMember.query.filter_by(user_id=self.id, circle_id=circle.id).first()
        if membership:
            db.session.delete(membership)
            return True
        return False
    
    def is_member_of(self, circle):
        return CircleMember.query.filter_by(
            user_id=self.id, circle_id=circle.id
        ).first() is not None
    
    def get_circle_role(self, circle):
        membership = CircleMember.query.filter_by(
            user_id=self.id, circle_id=circle.id
        ).first()
        return membership.role if membership else None
    
    def __repr__(self):
        return f'<User {self.username}>'

class Circle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    avatar = db.Column(db.String(200))
    is_public = db.Column(db.Boolean, default=True)
    creator_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    notes = db.relationship('Note', backref='circle', lazy='dynamic')
    members = db.relationship('CircleMember', backref='circle', lazy='dynamic')
    
    def get_member_count(self):
        return CircleMember.query.filter_by(circle_id=self.id).count()
    
    def get_note_count(self):
        return Note.query.filter_by(circle_id=self.id).count()
    
    def __repr__(self):
        return f'<Circle {self.name}>'

class CircleMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    circle_id = db.Column(db.Integer, db.ForeignKey('circle.id'), nullable=False)
    role = db.Column(db.String(20), default='member')  # creator, admin, member
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'circle_id'),)
    
    def __repr__(self):
        return f'<CircleMember user:{self.user_id} circle:{self.circle_id} role:{self.role}>'

class Note(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    images = db.Column(db.Text)  # JSON格式存储图片路径列表
    category = db.Column(db.String(50))
    is_approved = db.Column(db.Boolean, default=True)
    view_count = db.Column(db.Integer, default=0)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    circle_id = db.Column(db.Integer, db.ForeignKey('circle.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 关联关系
    comments = db.relationship('Comment', backref='note', lazy='dynamic', cascade='all, delete-orphan')
    likes = db.relationship('Like', backref='note', lazy='dynamic', cascade='all, delete-orphan')
    favorites = db.relationship('Favorite', backref='note', lazy='dynamic', cascade='all, delete-orphan')
    
    def get_like_count(self):
        return Like.query.filter_by(note_id=self.id).count()
    
    def get_comment_count(self):
        return Comment.query.filter_by(note_id=self.id).count()
    
    def is_liked_by(self, user):
        return Like.query.filter_by(user_id=user.id, note_id=self.id).first() is not None
    
    def is_favorited_by(self, user):
        return Favorite.query.filter_by(user_id=user.id, note_id=self.id).first() is not None
    
    def get_images_list(self):
        if self.images:
            import json
            try:
                return json.loads(self.images)
            except:
                return []
        return []
    
    def __repr__(self):
        return f'<Note {self.title}>'

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    is_approved = db.Column(db.Boolean, default=True)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    note_id = db.Column(db.Integer, db.ForeignKey('note.id'))
    parent_id = db.Column(db.Integer, db.ForeignKey('comment.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 关联关系
    replies = db.relationship('Comment', backref=db.backref('parent', remote_side=[id]), lazy='dynamic')
    
    def __repr__(self):
        return f'<Comment {self.id}>'

class Like(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    note_id = db.Column(db.Integer, db.ForeignKey('note.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'note_id'),)
    
    def __repr__(self):
        return f'<Like user:{self.user_id} note:{self.note_id}>'

class Favorite(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    note_id = db.Column(db.Integer, db.ForeignKey('note.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (db.UniqueConstraint('user_id', 'note_id'),)
    
    def __repr__(self):
        return f'<Favorite user:{self.user_id} note:{self.note_id}>'

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    notifier_id = db.Column(db.Integer)  # 触发通知的用户ID
    type = db.Column(db.String(50), nullable=False)  # like, comment, favorite, join_circle, system
    note_id = db.Column(db.Integer, db.ForeignKey('note.id'))
    circle_id = db.Column(db.Integer, db.ForeignKey('circle.id'))
    message = db.Column(db.String(200))
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Notification user:{self.user_id} type:{self.type}>'
