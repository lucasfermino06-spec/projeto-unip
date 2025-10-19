#!/usr/bin/env python3
"""Script para atualizar o banco de dados com a tabela de mensagens"""

import os
import sys

# Adiciona o diretório atual ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db

def update_database():
    """Atualiza o banco de dados criando as novas tabelas"""
    try:
        with app.app_context():
            print("Atualizando banco de dados...")
            
            # Cria todas as tabelas (incluindo a nova TicketMessage)
            db.create_all()
            
            print("✅ Banco de dados atualizado com sucesso!")
            print("✅ Tabela TicketMessage criada!")
            
    except Exception as e:
        print(f"❌ Erro ao atualizar banco de dados: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    update_database()
