#!/usr/bin/env python3
"""Script de diagnóstico do banco de dados"""

import os
import sys

# Adiciona o diretório atual ao path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app import app, db, User, Ticket, TicketMessage

def diagnose_database():
    """Diagnostica problemas no banco de dados"""
    try:
        with app.app_context():
            print("🔍 Diagnóstico do Banco de Dados")
            print("=" * 50)

            # Verifica se consegue conectar ao banco
            try:
                db.engine.connect()
                print("✅ Conexão com banco de dados OK")
            except Exception as e:
                print(f"❌ Erro na conexão com banco: {e}")
                return

            # Lista tabelas existentes
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"📋 Tabelas encontradas: {tables}")

            # Verifica tabelas específicas
            expected_tables = ['user', 'ticket', 'ticket_message']
            for table in expected_tables:
                if table in tables:
                    print(f"✅ Tabela '{table}' existe")
                else:
                    print(f"❌ Tabela '{table}' NÃO existe")

            # Verifica usuários
            try:
                users = User.query.all()
                print(f"👥 Total de usuários: {len(users)}")
                for user in users:
                    print(f"   - {user.username} (Admin: {user.is_admin})")
            except Exception as e:
                print(f"❌ Erro ao consultar usuários: {e}")

            # Verifica tickets
            try:
                tickets = Ticket.query.all()
                print(f"🎫 Total de chamados: {len(tickets)}")
                for ticket in tickets[:3]:  # Mostra apenas os primeiros 3
                    print(f"   - #{ticket.id}: {ticket.titulo[:30]}... ({ticket.status})")
            except Exception as e:
                print(f"❌ Erro ao consultar chamados: {e}")

            # Verifica mensagens
            try:
                messages = TicketMessage.query.all()
                print(f"💬 Total de mensagens: {len(messages)}")
            except Exception as e:
                print(f"❌ Erro ao consultar mensagens: {e}")

            print("\n✅ Diagnóstico concluído!")

    except Exception as e:
        print(f"❌ Erro geral no diagnóstico: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    diagnose_database()
