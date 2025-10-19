#!/usr/bin/env python3
"""Script para testar o login"""

import os
import sys

# Adiciona o diretório atual ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, User

def test_login():
    """Testa se o login funciona"""
    try:
        with app.app_context():
            print("🧪 Testando conexão com banco de dados...")

            # Testa conexão
            db.engine.connect()
            print("✅ Conexão OK")

            # Testa consulta de usuários
            users = User.query.all()
            print(f"👥 Usuários encontrados: {len(users)}")

            if users:
                for user in users:
                    print(f"   - {user.username} (ID: {user.id})")
            else:
                print("   Nenhum usuário encontrado")

            print("✅ Teste concluído!")

    except Exception as e:
        print(f"❌ Erro no teste: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_login()
