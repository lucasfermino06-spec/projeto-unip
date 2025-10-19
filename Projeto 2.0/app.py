from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
import os
import logging
from dotenv import load_dotenv
import google.generativeai as genai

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

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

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
    
    return render_template('login.html')
            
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
        if User.query.filter_by(username=username).first():
            return 'Usuário já existe'
            
        new_user = User(username=username, password=password)
        db.session.add(new_user)
        db.session.commit()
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

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Você foi desconectado com sucesso!', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
