from app import app, db, User

def create_test_user():
    with app.app_context():
        # Verifica se o usuário já existe
        if not User.query.filter_by(username='testuser').first():
            # Cria um novo usuário
            test_user = User(username='testuser', password='testpass')
            db.session.add(test_user)
            db.session.commit()
            print("Usuário de teste criado com sucesso!")
            print("Username: testuser")
            print("Password: testpass")
        else:
            print("Usuário de teste já existe!")

if __name__ == '__main__':
    create_test_user()
