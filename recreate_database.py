#!/usr/bin/env python3
"""Script para recriar completamente o banco de dados"""

import os
import sys

# Adiciona o diretório atual ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db

def recreate_database():
    """Recria completamente o banco de dados"""
    try:
        with app.app_context():
            print("🔄 Recriando banco de dados...")

            # Remove o arquivo do banco existente
            db_path = 'instance/users.db' if os.path.exists('instance/users.db') else 'users.db'
            if os.path.exists(db_path):
                os.remove(db_path)
                print(f"✅ Arquivo {db_path} removido")

            # Cria todas as tabelas
            db.create_all()
            print("✅ Tabelas criadas com sucesso!")

            # Cria o usuário administrador
            from app import User

            # Verifica se o usuário administrador já existe
            admin = User.query.filter_by(username='adm').first()
            if admin is None:
                # Cria o usuário administrador
                admin = User(username='adm', password='adm', email='admin@techhelp.com', is_admin=True)
                db.session.add(admin)
                db.session.commit()
                print("✅ Usuário administrador criado com sucesso!")
                print("   Login: adm")
                print("   Senha: adm")
                print("   Email: admin@techhelp.com")
            else:
                print("ℹ️ Usuário administrador já existe")

            print("🎉 Banco de dados recriado com sucesso!")

    except Exception as e:
        print(f"❌ Erro ao recriar banco de dados: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    recreate_database()
