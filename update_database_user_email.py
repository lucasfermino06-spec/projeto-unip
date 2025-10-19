#!/usr/bin/env python3
"""Script para atualizar o banco de dados com o campo email no modelo User"""

import os
import sys

# Adiciona o diretório atual ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, User

def update_database():
    """Atualiza o banco de dados adicionando o campo email ao modelo User"""
    try:
        with app.app_context():
            print("Atualizando banco de dados...")

            # Adiciona a coluna email à tabela user (se não existir)
            try:
                # Tenta adicionar a coluna email se ela não existir
                db.engine.execute('ALTER TABLE user ADD COLUMN email VARCHAR(120) UNIQUE')
                print("✅ Coluna email adicionada à tabela user")
            except Exception as e:
                print(f"ℹ️ Coluna email já existe ou erro: {e}")

            # Cria todas as tabelas (para garantir que TicketMessage exista)
            db.create_all()

            print("✅ Banco de dados atualizado com sucesso!")

    except Exception as e:
        print(f"❌ Erro ao atualizar banco de dados: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    update_database()
