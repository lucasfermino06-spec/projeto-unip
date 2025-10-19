from flask_sqlalchemy import SQLAlchemy
from app import app

def check_database():
    with app.app_context():
        print("Tabelas no banco de dados:")
        print("------------------------")
        print(app.db.metadata.tables.keys())
        print("\nUsuários cadastrados:")
        print("---------------------")
        users = app.db.session.query(app.User).all()
        for user in users:
            print(f"ID: {user.id}, Usuário: {user.username}")

if __name__ == '__main__':
    check_database()
