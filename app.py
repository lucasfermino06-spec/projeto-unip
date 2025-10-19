from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, abort
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from functools import wraps
import os
import logging
from dotenv import load_dotenv
import google.generativeai as genai
from datetime import datetime

# Configuração de logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('app.log')
    ]
)
logger = logging.getLogger(__name__)

# Carrega as variáveis de ambiente do arquivo .env
dotenv_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(dotenv_path)

# Carrega manualmente as variáveis de ambiente se necessário
if not os.getenv('GEMINI_API_KEY') and os.path.exists(dotenv_path):
    with open(dotenv_path, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                key, value = line.split('=', 1)
                os.environ[key] = value.strip('"\'')

# Verifica se a chave da API foi carregada corretamente
if not os.getenv('GEMINI_API_KEY'):
    print("❌ ATENÇÃO: A chave da API não foi encontrada no arquivo .env")
    print(f"Caminho do arquivo .env: {dotenv_path}")
    print("Conteúdo do arquivo .env:")
    if os.path.exists(dotenv_path):
        with open(dotenv_path, 'r') as f:
            print(f.read())
    else:
        print("O arquivo .env não foi encontrado no diretório do projeto.")
    print("Verifique se o arquivo .env existe e contém a chave GEMINI_API_KEY")

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'chave-secreta-padrao')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Exportando o objeto db para uso externo
app.db = db

# Configuração da API Gemini
def init_gemini_chat():
    try:
        logger.info("\n" + "="*50)
        logger.info("Iniciando configuração da API Gemini...")
        
        # Carrega a chave da API
        GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
        logger.info(f"Chave da API: {'Encontrada' if GEMINI_API_KEY else 'Não encontrada'}")
        
        if not GEMINI_API_KEY:
            error_msg = "❌ Erro: Chave da API não encontrada no arquivo .env"
            logger.error(error_msg)
            return None
        
        # Configura a API
        logger.info("Configurando a API do Gemini...")
        genai.configure(api_key=GEMINI_API_KEY)
        
        try:
            # Tenta listar os modelos disponíveis para verificar a conexão
            logger.info("Listando modelos disponíveis...")
            models = list(genai.list_models())
            logger.info(f"✅ Conectado à API Gemini. Total de modelos disponíveis: {len(models)}")
            
            # Mostra os primeiros 3 modelos disponíveis
            logger.info("\nAlguns modelos disponíveis:")
            for model in models[:3]:
                logger.info(f"- {model.name}")
            
            # Tenta carregar o modelo mais recente disponível
            model_priority = [
                "gemini-2.0-flash",
                "models/gemini-2.0-flash",
                "models/gemini-2.5-flash",
                "models/gemini-flash-latest",
                "models/gemini-pro-latest"
            ]
            
            model = None
            model_name_found = None
            model_errors = []
            
            # Configurações de geração
            generation_config = {
                "temperature": 0.9,
                "top_p": 1,
                "top_k": 1,
                "max_output_tokens": 2048,
            }
            
            for model_name in model_priority:
                try:
                    logger.info(f"\nTentando carregar o modelo: {model_name}")
                    test_model = genai.GenerativeModel(
                        model_name=model_name,
                        generation_config=generation_config
                    )
                    logger.info(f"✅ Modelo {model_name} carregado com sucesso")
                    
                    # Testa o modelo
                    try:
                        logger.info("Testando o modelo com uma mensagem de exemplo...")
                        response = test_model.generate_content("Olá!")
                        if hasattr(response, 'text'):
                            logger.info(f"✅ Resposta do modelo: {response.text[:100]}...")
                            model = test_model
                            model_name_found = model_name
                            break
                        else:
                            logger.warning("⚠️ Modelo carregado, mas não foi possível obter texto da resposta")
                            error_msg = f"⚠️ Modelo {model_name} não retornou texto válido"
                            model_errors.append(error_msg)
                            continue
                    except Exception as test_error:
                        error_msg = f"⚠️ Erro ao testar o modelo {model_name}: {str(test_error)}"
                        logger.warning(error_msg)
                        model_errors.append(error_msg)
                        continue
                            
                except Exception as e:
                    error_msg = f"⚠️ Não foi possível carregar {model_name}: {str(e)}"
                    logger.warning(error_msg)
                    model_errors.append(error_msg)
                    continue
            
            if model is None:
                error_msg = "❌ Nenhum dos modelos pôde ser carregado. Erros encontrados:\n" + "\n".join(model_errors)
                logger.error(error_msg)
                return None
            
            # Inicia o chat
            logger.info(f"\nIniciando sessão de chat com o modelo {model_name_found}...")
            
            chat = model.start_chat(history=[])
            
            # Instruções de personalidade
            system_instruction = """
            Você é o ThAI, um assistente de T.I. amigável e prestativo, especializado em ajudar com problemas de tecnologia.
            Seu objetivo é fornecer respostas claras, objetivas e úteis para os usuários.
            Seja educado, paciente e mantenha um tom amigável em todas as interações.
            Se não souber a resposta, seja honesto e ofereça-se para ajudar de outra forma.
            """
            
            # Envia uma mensagem de teste
            try:
                logger.info("Enviando mensagem de teste...")
                response = chat.send_message(system_instruction)
                
                if hasattr(response, 'text'):
                    logger.info(f"✅ Resposta do chat: {response.text[:100]}...")
                else:
                    logger.warning("✅ Chat inicializado, mas não foi possível verificar a resposta")
                    logger.warning(f"Tipo da resposta: {type(response)}")
                    logger.warning(f"Atributos da resposta: {dir(response)}")
                
                # Verifica se o histórico está sendo mantido corretamente
                if hasattr(chat, 'history') and chat.history:
                    logger.info(f"Histórico inicial do chat: {len(chat.history)} mensagens")
                else:
                    logger.warning("Aviso: O chat foi iniciado, mas o histórico não está disponível")
                
                return chat
                
            except Exception as e:
                logger.error(f"❌ Erro ao testar o chat: {str(e)}")
                logger.exception("Detalhes do erro:")
                return None
                
        except Exception as e:
            logger.error(f"❌ Erro ao conectar à API Gemini: {str(e)}")
            logger.exception("Detalhes do erro:")
            return None
            
    except Exception as e:
        logger.error(f"❌ Erro inesperado ao inicializar o chat: {str(e)}")
        logger.exception("Detalhes do erro:")
        return None

# Inicializa o chat
chat = None
try:
    print("Iniciando inicialização do chat Gemini...")
    chat = init_gemini_chat()
    if chat is not None:
        print("Chat Gemini inicializado com sucesso!")
    else:
        print("Aviso: Inicialização do chat Gemini retornou None")
except Exception as e:
    print(f"Aviso: Não foi possível inicializar o chat Gemini: {e}")
    chat = None

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    tickets = db.relationship('Ticket', backref='author', lazy=True)

class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(200), nullable=False)
    descricao = db.Column(db.Text, nullable=False)
    categoria = db.Column(db.String(50), nullable=False)
    prioridade = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), nullable=False, default='aberto')
    data_abertura = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    data_fechamento = db.Column(db.DateTime, nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    nome_solicitante = db.Column(db.String(100), nullable=False)
    atendente = db.Column(db.String(100), nullable=True)
    resposta = db.Column(db.Text, nullable=True)
    mensagens = db.relationship('TicketMessage', backref='ticket', lazy=True, cascade='all, delete-orphan', order_by='TicketMessage.data_envio')
    
    def __repr__(self):
        return f'<Ticket {self.id}: {self.titulo}>'

class TicketMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey('ticket.id'), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    mensagem = db.Column(db.Text, nullable=False)
    data_envio = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    author = db.relationship('User', backref='mensagens_tickets')
    
    def __repr__(self):
        return f'<TicketMessage {self.id} - Ticket {self.ticket_id}>'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Decorator para verificar se o usuário é administrador
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for('login'))
        if not current_user.is_admin:
            flash('Acesso negado. Você precisa ser um administrador para acessar esta página.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/sobre')
def about():
    return render_template('about.html')

@app.route('/contato')
def contato():
    return render_template('contato.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if not username or not password:
            flash('Por favor, preencha todos os campos', 'error')
            return redirect(url_for('login'))

        try:
            # Verifica se consegue conectar ao banco primeiro
            db.engine.connect()

            user = User.query.filter_by(username=username).first()

            if user is None:
                flash('Usuário não encontrado', 'error')
                return redirect(url_for('login'))

            if user.password != password:  # Em uma aplicação real, use hash de senha
                flash('Senha incorreta', 'error')
                return redirect(url_for('login'))

            login_user(user)
            flash('Login realizado com sucesso!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))

        except Exception as e:
            logger.exception(f"Erro no login: {str(e)}")
            flash(f'Erro interno do servidor. Tente novamente mais tarde. Detalhes: {str(e)[:100]}', 'error')
            return redirect(url_for('login'))

    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email')
        
        # Verifica se o usuário já existe
        if User.query.filter_by(username=username).first():
            flash('Nome de usuário já está em uso', 'error')
            return redirect(url_for('register'))
        
        # Verifica se o email já existe (se foi fornecido)
        if email and User.query.filter_by(email=email).first():
            flash('E-mail já está em uso', 'error')
            return redirect(url_for('register'))
            
        new_user = User(username=username, password=password, email=email)
        db.session.add(new_user)
        db.session.commit()
        flash('Conta criada com sucesso! Faça o login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

def get_initial_conversation():
    return [
        {
            "role": "user",
            "parts": ["Olá! Eu sou o ThAI, seu assistente de T.I. 😊 Estou aqui para te ajudar com qualquer problema tecnológico de um jeito fácil e descomplicado. Pode me chamar de ThAI! Antes de começarmos, qual é o seu nome?"]
        },
        {
            "role": "model",
            "parts": ["Olá! 😊 Meu nome é ThAI, seu assistente de T.I. Estou aqui para te ajudar com qualquer dúvida ou problema tecnológico de um jeito bem tranquilo. Vou tentar explicar tudo de forma simples, sem termos complicados. Se algo não ficar claro, é só me avisar! Antes de começarmos, qual é o seu nome?"]
        }
    ]

# Initialize conversation history with system prompt
conversation_history = get_initial_conversation()

# Exporta a variável para o escopo global
globals()['conversation_history'] = conversation_history

@app.route('/clear_chat', methods=['POST'])
@login_required
def clear_chat():
    global chat, conversation_history
    try:
        # Reinicia o histórico de conversa
        conversation_history = get_initial_conversation()
        globals()['conversation_history'] = conversation_history
        
        # Reinicia o chat
        chat = init_gemini_chat()
        
        return jsonify({'status': 'success', 'message': 'Histórico de conversa limpo com sucesso'})
    except Exception as e:
        logger.exception(f"Erro ao limpar o histórico de conversa: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Erro ao limpar o histórico de conversa'}), 500

@app.route('/chat', methods=['GET', 'POST'])
@login_required
def chat_route():
    global chat  # Usa a variável global chat
    
    logger.info(f"\n{'='*50}")
    logger.info(f"Nova requisição - Método: {request.method}")
    
    if request.method == 'POST':
        logger.info(f"Headers da requisição: {dict(request.headers)}")
        
        try:
            # Tenta obter os dados JSON da requisição
            data = request.get_json()
            logger.info(f"Dados recebidos: {data}")
            
            if not data:
                error_msg = "Nenhum dado JSON encontrado na requisição"
                logger.error(error_msg)
                return jsonify({
                    'error': 'Dados inválidos',
                    'details': error_msg
                }), 400
                
            user_message = data.get('message')
            if not user_message or not user_message.strip():
                error_msg = "Campo 'message' não encontrado ou vazio"
                logger.error(error_msg)
                return jsonify({
                    'error': 'Mensagem não fornecida',
                    'details': error_msg
                }), 400
                
            logger.info(f"Mensagem recebida: {user_message}")
            
            # Verifica se o chat foi inicializado corretamente
            if chat is None:
                logger.info("Inicializando o chat...")
                chat = init_gemini_chat()
                if chat is None:
                    error_msg = "Falha ao inicializar o chat. Verifique os logs para mais detalhes."
                    logger.error(error_msg)
                    return jsonify({
                        'error': 'Não foi possível conectar ao serviço de chat',
                        'details': error_msg
                    }), 500
            
            # Verifica se o chat tem o método send_message
            if not hasattr(chat, 'send_message'):
                error_msg = "O objeto de chat não possui o método 'send_message'"
                logger.error(error_msg)
                return jsonify({
                    'error': 'Erro na configuração do chat',
                    'details': error_msg
                }), 500
            
            try:
                # Adiciona a mensagem do usuário ao histórico, se disponível
                if hasattr(chat, 'history'):
                    try:
                        chat.history.append({
                            'role': 'user',
                            'parts': [user_message]
                        })
                        logger.info("Mensagem do usuário adicionada ao histórico")
                    except Exception as history_error:
                        logger.warning(f"Não foi possível adicionar mensagem ao histórico: {str(history_error)}")
                
                # Envia a mensagem para o modelo Gemini
                logger.info("Enviando mensagem para o Gemini...")
                response = chat.send_message(user_message)
                
                # Log detalhado da resposta
                logger.info(f"Tipo da resposta: {type(response)}")
                logger.info(f"Atributos da resposta: {dir(response)}")
                
                # Tenta extrair o texto da resposta
                resposta_texto = None
                
                # Tentativa 1: Verifica se a resposta tem o atributo 'text'
                if hasattr(response, 'text'):
                    resposta_texto = response.text
                    logger.info("Resposta obtida através do atributo 'text'")
                # Tentativa 2: Verifica se a resposta tem o atributo 'parts'
                elif hasattr(response, 'parts') and len(response.parts) > 0:
                    resposta_texto = ' '.join([str(part) for part in response.parts])
                    logger.info("Resposta obtida através do atributo 'parts'")
                # Tentativa 3: Tenta converter para string
                else:
                    resposta_texto = str(response)
                    logger.warning(f"Resposta não estava no formato esperado. Usando str(): {resposta_texto[:200]}...")
                
                # Se não conseguiu extrair o texto, retorna erro
                if not resposta_texto or not resposta_texto.strip():
                    error_msg = "Não foi possível extrair o texto da resposta"
                    logger.error(error_msg)
                    return jsonify({
                        'error': 'Resposta inválida do serviço de chat',
                        'details': error_msg
                    }), 500
                
                # Adiciona a resposta ao histórico, se disponível
                if hasattr(chat, 'history'):
                    try:
                        chat.history.append({
                            'role': 'model',
                            'parts': [resposta_texto]
                        })
                        logger.info(f"Resposta adicionada ao histórico. Total de mensagens: {len(chat.history)}")
                    except Exception as history_error:
                        logger.warning(f"Não foi possível adicionar resposta ao histórico: {str(history_error)}")
                
                logger.info(f"Resposta recebida (início): {resposta_texto[:100]}...")
                
                # Retorna a resposta formatada
                return jsonify({
                    'response': resposta_texto.replace('\\*', '*').replace('\\_', '_')
                })
                
            except Exception as e:
                logger.exception(f"Erro ao enviar mensagem para o Gemini: {str(e)}")
                
                # Tenta obter mais detalhes do erro
                error_details = str(e)
                if hasattr(e, 'response'):
                    if hasattr(e.response, 'text'):
                        error_details = e.response.text
                    elif hasattr(e.response, 'status_code'):
                        error_details = f"Status code: {e.response.status_code}"
                
                return jsonify({
                    'error': 'Ocorreu um erro ao processar sua mensagem',
                    'details': error_details[:500]  # Limita o tamanho da mensagem de erro
                }), 500
                
        except Exception as e:
            logger.exception(f"Erro ao processar a requisição: {str(e)}")
            return jsonify({
                'error': 'Erro ao processar a requisição',
                'details': str(e)[:500]  # Limita o tamanho da mensagem de erro
            }), 500
    
    # Se for uma requisição GET, apenas retorna a página de chat
    return render_template('chat.html')

@app.route('/abrir-chamado', methods=['GET', 'POST'])
@login_required
def abrir_chamado():
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        descricao = request.form.get('descricao')
        categoria = request.form.get('categoria')
        prioridade = request.form.get('prioridade')
        nome_solicitante = request.form.get('nome_solicitante')
        
        if not titulo or not descricao or not categoria or not prioridade or not nome_solicitante:
            flash('Por favor, preencha todos os campos', 'error')
            return redirect(url_for('abrir_chamado'))
        
        novo_ticket = Ticket(
            titulo=titulo,
            descricao=descricao,
            categoria=categoria,
            prioridade=prioridade,
            nome_solicitante=nome_solicitante,
            status='aberto',
            user_id=current_user.id
        )
        
        db.session.add(novo_ticket)
        db.session.commit()
        
        flash('Chamado aberto com sucesso!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('abrir_chamado.html')

@app.route('/visualizar-chamados')
@login_required
def visualizar_chamados():
    # Admins veem todos os chamados, usuários comuns veem apenas os seus
    if current_user.is_admin:
        tickets = Ticket.query.order_by(Ticket.data_abertura.desc()).all()
    else:
        tickets = Ticket.query.filter_by(user_id=current_user.id).order_by(Ticket.data_abertura.desc()).all()
    
    # Separa os tickets por status
    tickets_abertos = [t for t in tickets if t.status == 'aberto']
    tickets_em_andamento = [t for t in tickets if t.status == 'em_andamento']
    tickets_finalizados = [t for t in tickets if t.status == 'finalizado']
    
    return render_template('visualizar_chamados.html', 
                         tickets_abertos=tickets_abertos,
                         tickets_em_andamento=tickets_em_andamento,
                         tickets_finalizados=tickets_finalizados)

@app.route('/chamado/<int:ticket_id>')
@login_required
def detalhes_chamado(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    
    # Usuários comuns podem ver apenas seus próprios chamados, admins veem todos
    if not current_user.is_admin and ticket.user_id != current_user.id:
        flash('Você não tem permissão para visualizar este chamado', 'error')
        return redirect(url_for('dashboard'))
    
    return render_template('detalhes_chamado.html', ticket=ticket)

@app.route('/atualizar-chamado/<int:ticket_id>', methods=['POST'])
@login_required
@admin_required
def atualizar_chamado(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    
    # Apenas admins podem atualizar chamados
    if not current_user.is_admin:
        return jsonify({'error': 'Permissão negada'}), 403
    
    novo_status = request.form.get('status')
    atendente = request.form.get('atendente')
    resposta = request.form.get('resposta')
    
    if novo_status in ['aberto', 'em_andamento', 'finalizado']:
        ticket.status = novo_status
        if novo_status == 'finalizado':
            ticket.data_fechamento = datetime.utcnow()
        else:
            # Se reabrir o chamado, limpa a data de fechamento
            ticket.data_fechamento = None
    
    if atendente:
        ticket.atendente = atendente
    
    if resposta:
        # Cria uma nova mensagem de resposta do admin
        nova_mensagem = TicketMessage(
            ticket_id=ticket_id,
            user_id=current_user.id,
            mensagem=resposta,
            is_admin=True
        )
        db.session.add(nova_mensagem)
    
    db.session.commit()
    flash('Chamado atualizado com sucesso!', 'success')
    
    return redirect(url_for('detalhes_chamado', ticket_id=ticket_id))

@app.route('/adicionar-info-chamado/<int:ticket_id>', methods=['POST'])
@login_required
def adicionar_info_chamado(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    
    # Apenas o dono do chamado pode adicionar informações
    if ticket.user_id != current_user.id:
        flash('Você não tem permissão para adicionar informações a este chamado', 'error')
        return redirect(url_for('dashboard'))
    
    # Não pode adicionar informações a chamados finalizados
    if ticket.status == 'finalizado':
        flash('Não é possível adicionar informações a chamados finalizados', 'error')
        return redirect(url_for('detalhes_chamado', ticket_id=ticket_id))
    
    informacao_adicional = request.form.get('informacao_adicional', '').strip()
    
    if informacao_adicional:
        # Cria uma nova mensagem no chamado
        nova_mensagem = TicketMessage(
            ticket_id=ticket_id,
            user_id=current_user.id,
            mensagem=informacao_adicional,
            is_admin=False
        )
        db.session.add(nova_mensagem)
        db.session.commit()
        flash('Mensagem enviada com sucesso!', 'success')
    else:
        flash('Por favor, digite alguma informação', 'error')
    
    return redirect(url_for('detalhes_chamado', ticket_id=ticket_id))

@app.route('/conta', methods=['GET', 'POST'])
@login_required
def conta():
    if request.method == 'POST':
        new_username = request.form.get('username', '').strip()
        current_password = request.form.get('current_password', '').strip()
        new_password = request.form.get('new_password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()

        alterado = False

        # Alterar username se fornecido e diferente do atual
        if new_username and new_username != current_user.username:
            # Verificar se o novo username já existe
            existing_user = User.query.filter_by(username=new_username).first()
            if existing_user:
                flash('Este nome de usuário já está em uso', 'error')
                return redirect(url_for('conta'))

            current_user.username = new_username
            flash('Nome de usuário alterado com sucesso!', 'success')
            alterado = True

        # Alterar senha se fornecida
        if new_password:
            # Verificar se a senha atual está correta
            if not current_password:
                flash('Digite sua senha atual para alterar a senha', 'error')
                return redirect(url_for('conta'))

            if current_user.password != current_password:
                flash('Senha atual incorreta', 'error')
                return redirect(url_for('conta'))

            if new_password != confirm_password:
                flash('A nova senha e a confirmação não coincidem', 'error')
                return redirect(url_for('conta'))

            if len(new_password) < 6:
                flash('A senha deve ter pelo menos 6 caracteres', 'error')
                return redirect(url_for('conta'))

            current_user.password = new_password
            flash('Senha alterada com sucesso!', 'success')
            alterado = True

        # Salva as alterações se houver
        if alterado:
            db.session.commit()
            return redirect(url_for('conta'))
        else:
            flash('Nenhuma alteração foi feita', 'error')
            return redirect(url_for('conta'))

    return render_template('conta.html')

@app.route('/relatorios')
@login_required
@admin_required
def relatorios():
    # Busca todos os chamados de todos os usuários (apenas admins)
    tickets = Ticket.query.order_by(Ticket.data_abertura.desc()).all()
    
    # Estatísticas
    total_chamados = len(tickets)
    tickets_abertos = len([t for t in tickets if t.status == 'aberto'])
    tickets_em_andamento = len([t for t in tickets if t.status == 'em_andamento'])
    tickets_finalizados = len([t for t in tickets if t.status == 'finalizado'])
    
    return render_template('relatorios.html', 
                         tickets=tickets,
                         total_chamados=total_chamados,
                         tickets_abertos=tickets_abertos,
                         tickets_em_andamento=tickets_em_andamento,
                         tickets_finalizados=tickets_finalizados)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Você foi desconectado com sucesso!', 'success')
    return redirect(url_for('login'))

# Função para criar usuário administrador
def create_admin_user():
    """Cria um usuário administrador se ele não existir"""
    try:
        # Verifica se o usuário administrador já existe
        admin = User.query.filter_by(username='adm').first()
        if admin is None:
            # Cria o usuário administrador
            admin = User(username='adm', password='adm', is_admin=True)
            db.session.add(admin)
            db.session.commit()
            print("✅ Usuário administrador criado com sucesso!")
            print("   Login: adm")
            print("   Senha: adm")
        else:
            # Garante que o usuário adm tenha privilégios de admin
            if not admin.is_admin:
                admin.is_admin = True
                db.session.commit()
                print("✅ Privilégios de administrador atualizados para o usuário 'adm'")
            else:
                print("ℹ️ Usuário administrador já existe")
    except Exception as e:
        print(f"❌ Erro ao criar usuário administrador: {e}")
        db.session.rollback()

if __name__ == '__main__':
    with app.app_context():
        # Cria as tabelas
        db.create_all()

        # Cria o usuário administrador
        create_admin_user()

    app.run(debug=True)
