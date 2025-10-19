from app import app, db, User

def add_test_user():
    with app.app_context():
        # Verifica se o usuário já existe
        user = User.query.filter_by(username='teste').first()
        if not user:
            # Cria um novo usuário
            new_user = User(username='teste', password='123456')
            db.session.add(new_user)
            db.session.commit()
            print("Usuário 'teste' criado com sucesso!")
        else:
            print("Usuário 'teste' já existe!")

if __name__ == '__main__':
    add_test_user()
