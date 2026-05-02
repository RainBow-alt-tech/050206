from app import create_app, db
from app.models import User, Circle, Note, Comment, Like, Favorite, Notification, CircleMember

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'User': User, 'Circle': Circle, 'Note': Note,
            'Comment': Comment, 'Like': Like, 'Favorite': Favorite,
            'Notification': Notification, 'CircleMember': CircleMember}

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        # 创建默认管理员
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@circlebook.com',
                is_admin=True
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print('默认管理员已创建: admin / admin123')
    app.run(debug=True, host='0.0.0.0', port=5000)
