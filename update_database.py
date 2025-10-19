from app import app, db, User
from sqlalchemy import inspect

with app.app_context():
    # Verifica se a coluna is_admin existe
    inspector = inspect(db.engine)
    columns = [col['name'] for col in inspector.get_columns('user')]
    
    if 'is_admin' not in columns:
        print("Adicionando coluna is_admin...")
        # Adiciona a coluna is_admin
        with db.engine.connect() as conn:
            conn.execute(db.text('ALTER TABLE user ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0'))
            conn.commit()
        print("✅ Coluna is_admin adicionada com sucesso!")
    else:
        print("ℹ️ Coluna is_admin já existe")
    
    # Atualiza o usuário 'adm' para ser administrador e define a nova senha
    admin = User.query.filter_by(username='adm').first()
    if admin:
        admin.is_admin = True
        admin.password = '142536789@PIM'  # Nova senha definida pelo usuário
        db.session.commit()
        print("✅ Usuário 'adm' marcado como administrador e senha atualizada")
    else:
        print("❌ Usuário 'adm' não encontrado")
    
    # Lista todos os usuários
    print("\nUsuários no sistema:")
    users = User.query.all()
    for user in users:
        admin_status = "ADMIN" if user.is_admin else "Usuário"
        print(f"- {user.username} ({admin_status})")
