#!/usr/bin/env python3
import os
import sys

# Adiciona o diretório atual ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, User, db

def check_users():
    try:
        with app.app_context():
            # Verifica se há usuários
            all_users = User.query.all()
            print(f"Total de usuários encontrados: {len(all_users)}")

            for user in all_users:
                print(f"- Usuário: '{user.username}' | Admin: {user.is_admin} | ID: {user.id}")

            # Verifica especificamente o usuário 'adm'
            admin = User.query.filter_by(username='adm').first()
            if admin:
                print(f"\nUsuário 'adm' encontrado:")
                print(f"  Username: '{admin.username}'")
                print(f"  Is Admin: {admin.is_admin}")
                print(f"  ID: {admin.id}")
            else:
                print("\nUsuário 'adm' NÃO foi encontrado!")

    except Exception as e:
        print(f"Erro ao conectar ao banco de dados: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_users()
