from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
import json 
import os
from werkzeug.utils import secure_filename
from flask_socketio import SocketIO, emit

app = Flask(__name__)
app.secret_key = 'biblioteca_secreta_de_alexandria'

socketio = SocketIO(app)

def get_db_connection():
    conn = sqlite3.connect('Alexandria.db') 
    conn.row_factory = sqlite3.Row
    return conn

# ===================================================================
# ROTAS DA INICIÇÃO
# ===================================================================

# ROTA BASE OU INDEX.
@app.route('/')
def dashboard():
    # Se NÃO estiver logado, redireciona para a tela onde ele digita a senha
    if 'usuario_logado' not in session:
        return redirect(url_for('login')) 
        
    conn = get_db_connection()
    
    # 1. CARD: Faturamento Total
    faturamento = conn.execute('SELECT SUM(valor_total) FROM PEDIDO').fetchone()[0]
    faturamento = faturamento if faturamento else 0.0
    
    # 2. CARD: Total de Livros em Estoque
    total_estoque = conn.execute('SELECT SUM(quantidade) FROM ESTOQUE').fetchone()[0]
    total_estoque = total_estoque if total_estoque else 0
    
    # 3. CARD: Total de Clientes
    total_clientes = conn.execute('SELECT COUNT(*) FROM CLIENTE').fetchone()[0]
    
    # 4. DADOS DO GRÁFICO 1: Vendas por Data (Linha)
    vendas_data = conn.execute('''
        SELECT data_pedido, SUM(valor_total) 
        FROM PEDIDO 
        GROUP BY data_pedido 
        ORDER BY data_pedido ASC 
        LIMIT 7
    ''').fetchall()
    
    labels_vendas = [row[0] for row in vendas_data]
    valores_vendas = [row[1] for row in vendas_data]
    
    # 5. DADOS DO GRÁFICO 2: Gêneros mais populares (Pizza)
    generos_data = conn.execute('''
        SELECT l.genero, SUM(e.quantidade) 
        FROM LIVRO l
        LEFT JOIN ESTOQUE e ON l.id_livro = e.id_livro
        GROUP BY l.genero
    ''').fetchall()
    
    # Aqui nas listas do Python mantemos os nomes das variáveis normais
    labels_generos = [row[0] if row[0] else 'Não Definido' for row in generos_data]
    valores_generos = [row[1] if row[1] is not None else 0 for row in generos_data]
    
    conn.close()
    
    # Renderizar os gráficos
    return render_template(
        'index.html',
        faturamento=faturamento,
        total_estoque=total_estoque,
        total_clientes=total_clientes,
        labels_vendas=json.dumps(labels_vendas),
        valores_vendas=json.dumps(valores_vendas),
        labels_generos=json.dumps(labels_generos),
        valores_generos=json.dumps(valores_generos)
    )

# ROTA PARA A PÁGINA DE LOGIN CASO NÃO ESTEJA ATIVO: (e para mostrar no Dashboard)
@app.route('/login', methods=['GET', 'POST']) 
def login():

    if request.method == 'GET':
        return render_template('login.html') 
        
    login_digitado = request.form['login']
    senha_digitada = request.form['senha']

    conn = get_db_connection()
    user_db = conn.execute('SELECT * FROM USUARIO WHERE login = ?', (login_digitado,)).fetchone()
    conn.close()

    if user_db and str(user_db['senha']) == senha_digitada:
        session['usuario_logado'] = user_db['login']
        return redirect(url_for('dashboard'))
    else:
        return render_template('login.html', erro="Usuário ou senha incorretos!")

# ROTA PARA O LOGOUT:
@app.route('/logout')
def logout():
    # Remove o usuário da sessão, deslogando ele oficialmente
    session.pop('usuario_logado', None)
    # Redireciona de volta para a tela de login
    return redirect(url_for('login'))

# ===================================================================
# ROTAS DE GESTÃO DE USUÁRIOS
# ===================================================================

# ROTA PARA OS USUARIOS EXISTENTES
@app.route('/usuarios')
def listar_usuarios():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    lista_usuarios = conn.execute('SELECT id_usuario, nome, login, senha FROM USUARIO').fetchall()
    conn.close()
    
    return render_template('usuario.html', usuarios=lista_usuarios)

# ROTA PARA CRIAR UM USUARIO NOVO
@app.route('/usuarios/adicionar', methods=['POST'])
def adicionar_usuario():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    # Pega os dados do formulário do HTML
    nome = request.form['nome']
    login = request.form['login']
    senha = request.form['senha']
    
    # Insere no banco de dados
    conn = get_db_connection()
    try:
        conn.execute('INSERT INTO USUARIO (nome, login, senha) VALUES (?, ?, ?)', (nome, login, senha))
        conn.commit()
    except sqlite3.IntegrityError:
        # Caso o login já exista
        flash('Esse login já está em uso!')
    finally:
        conn.close()
        
    # Redireciona de volta para a página de listagem para atualizar a tabela
    return redirect(url_for('listar_usuarios'))

# ROTA PARA EXCLUIR UM USUARIO EXISTENTE
@app.route('/usuarios/excluir/<int:id_usuario>', methods=['POST'])
def excluir_usuario(id_usuario): 
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    id_para_deletar = id_usuario
    
    conn = get_db_connection()
    conn.execute('DELETE FROM USUARIO WHERE id_usuario = ?', (id_para_deletar,))
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_usuarios'))

# ===================================================================
# ROTAS DE GESTÃO DE CLIENTES
# ===================================================================

@app.route('/clientes')
def listar_clientes():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    lista_clientes = conn.execute('SELECT id_cliente, nome, telefone, email, endereco FROM CLIENTE').fetchall()
    conn.close()
    
    return render_template('cliente.html', clientes=lista_clientes)

# ROTA PARA ADICIONAR UM NOVO CLIENTE
@app.route('/clientes/adicionar', methods=['POST'])
def adicionar_cliente():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    nome = request.form['nome']
    telefone = request.form['telefone']
    email = request.form['email']
    endereco = request.form['endereco']
    
    conn = get_db_connection()
    conn.execute('INSERT INTO CLIENTE (nome, telefone, email, endereco) VALUES (?, ?, ?, ?)', 
                 (nome, telefone, email, endereco))
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_clientes'))

# ROTA PARA EXCLUIR UM CLIENTE JÁ EXISTENTE
@app.route('/clientes/excluir/<int:id_cliente>', methods=['POST'])
def excluir_cliente(id_cliente):
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    conn.execute('DELETE FROM CLIENTE WHERE id_cliente = ?', (id_cliente,))
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_clientes'))

# ===================================================================
# ROTAS DE GESTÃO DE AUTORES
# ===================================================================

@app.route('/autores')
def listar_autores():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()

    lista_autores = conn.execute('SELECT id_autor, nome_contato, telefone, email FROM AUTOR').fetchall()
    conn.close()
    
    return render_template('autores.html', autores=lista_autores)

# ROTA PARA ADICIONAR UM AUTOR PARCEIRO
@app.route('/autores/adicionar', methods=['POST'])
def adicionar_autor():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    nome_contato = request.form['nome']
    telefone = request.form['telefone']
    email = request.form['email']
    
    conn = get_db_connection()
    conn.execute('INSERT INTO AUTOR (nome_contato, telefone, email) VALUES (?, ?, ?)', 
                 (nome_contato, telefone, email))
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_autores'))

# ROTA PARA EXCLUIR UM AUTOR DA LISTA
@app.route('/autores/excluir/<int:id_autor>', methods=['POST'])
def excluir_autor(id_autor):
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    conn.execute('DELETE FROM AUTOR WHERE id_autor = ?', (id_autor,))
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_autores'))

# ===================================================================
# ROTAS DE GESTÃO DO ACERVO (LIVROS + ESTOQUE)
# ===================================================================

@app.route('/acervo')
def listar_acervo():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    
    # APRESENTA OS LIVROS, DIALOGANDO COM A TABELA AUTORES E ESTOQUE
    query_livros = '''
        SELECT l.id_livro, l.capa, l.titulo, l.sinopse, l.paginas, l.genero, l.lancamento, l.preco, 
               a.nome_contato AS autor, e.quantidade
        FROM LIVRO l
        LEFT JOIN AUTOR a ON l.id_autor = a.id_autor
        LEFT JOIN ESTOQUE e ON l.id_livro = e.id_livro
    '''
    lista_livros = conn.execute(query_livros).fetchall()
    
    # BUSCA TODOS OS AUTORES EXISTENTES NO SITE PARA VINCULAR AO LIVRO
    lista_autores = conn.execute('SELECT id_autor, nome_contato FROM AUTOR').fetchall()
    
    conn.close()
    
    return render_template('acervo.html', livros=lista_livros, autores=lista_autores)

# ROTAS PARA ADICIONAR LIVROS AO ACERVO
PASTA_UPLOAD = os.path.join('static', 'capas') # Esqueminha pra usar imagens no static e não URL
@app.route('/acervo/adicionar', methods=['POST'])
def adicionar_livro():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    titulo = request.form['titulo']
    sinopse = request.form['sinopse']
    paginas = request.form['paginas']
    genero = request.form['genero']
    lancamento = request.form['lancamento']
    preco = request.form['preco']
    id_autor = request.form['id_autor']
    quantidade = request.form['quantidade']
    
    # UPLOAD DE IMAGEM PARA O SITE
    capa_url = "" # Valor padrão caso não envie foto
    
    if 'capa' in request.files:
        arquivo = request.files['capa']
        
        # Se o usuário realmente escolheu um arquivo
        if arquivo.filename != '':
            # Limpa o nome do arquivo (ex: "capa do livro.jpg" vira "capa_do_livro.jpg")
            nome_arquivo = secure_filename(arquivo.filename)
            
            # Caminho completo de onde salvar o arquivo no computador
            caminho_salvar = os.path.join(PASTA_UPLOAD, nome_arquivo)
            
            # Salva o arquivo fisicamente na pasta static/capas/
            arquivo.save(caminho_salvar)
            
            # Guarda no banco apenas o caminho relativo que o HTML vai usar
            capa_url = f"capas/{nome_arquivo}"

    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO LIVRO (capa, titulo, sinopse, paginas, genero, lancamento, preco, id_autor)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (capa_url, titulo, sinopse, paginas, genero, lancamento, preco, id_autor))
    
    novo_id_livro = cursor.lastrowid
    
    cursor.execute('''
        INSERT INTO ESTOQUE (id_livro, quantidade)
        VALUES (?, ?)
    ''', (novo_id_livro, quantidade))
    
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_acervo'))

# ROTA PARA EXCLUIR UM LIVRO DA TABELA (estoque também)
@app.route('/acervo/excluir/<int:id_livro>', methods=['POST'])
def excluir_livro(id_livro):
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    conn.execute('DELETE FROM LIVRO WHERE id_livro = ?', (id_livro,))
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_acervo'))

# ===================================================================
# ROTAS DE GESTÃO DE PEDIDOS
# ===================================================================

@app.route('/pedidos')
def listar_pedidos():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    
    # Super QUERY com múltiplos JOINs para trazer tudo mastigado para o HTML
    query_pedidos = '''
        SELECT p.id_pedido, p.data_pedido, p.valor_total, 
               u.nome AS operador, 
               c.nome AS cliente,
               l.titulo AS livro,
               i.quantidade AS qtd_itens
        FROM PEDIDO p
        INNER JOIN USUARIO u ON p.id_usuario = u.id_usuario
        INNER JOIN CLIENTE c ON p.id_cliente = c.id_cliente
        INNER JOIN ITEM_PEDIDO i ON p.id_pedido = i.id_pedido
        INNER JOIN LIVRO l ON i.id_livro = l.id_livro
        ORDER BY p.id_pedido DESC
    '''
    lista_pedidos = conn.execute(query_pedidos).fetchall()
    
    lista_livros = conn.execute('SELECT id_livro, titulo, preco FROM LIVRO').fetchall()
    lista_clientes = conn.execute('SELECT id_cliente, nome FROM CLIENTE').fetchall()
    lista_usuarios = conn.execute('SELECT id_usuario, nome FROM USUARIO').fetchall()
    
    conn.close()
    
    return render_template('pedidos.html', pedidos=lista_pedidos, livros=lista_livros, clientes=lista_clientes, usuarios=lista_usuarios)

# ROTA PARA ADICIONAR NOVOS PEDIDOS
@app.route('/pedidos/adicionar', methods=['POST'])
def adicionar_pedido():
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    id_cliente = request.form['id_cliente']
    id_usuario = request.form['id_usuario']
    id_livro = request.form['id_livro']
    quantidade = int(request.form['quantidade'])
    data_pedido = request.form['data_pedido']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # CALCULAR PREÇO AUTOMATICAMENTE
    livro = cursor.execute('SELECT preco FROM LIVRO WHERE id_livro = ?', (id_livro,)).fetchone()
    valor_total = livro['preco'] * quantidade
    
    cursor.execute('''
        INSERT INTO PEDIDO (data_pedido, valor_total, id_usuario, id_cliente)
        VALUES (?, ?, ?, ?)
    ''', (data_pedido, valor_total, id_usuario, id_cliente))
    
    id_novo_pedido = cursor.lastrowid
    
    cursor.execute('''
        INSERT INTO ITEM_PEDIDO (id_pedido, id_livro, quantidade)
        VALUES (?, ?, ?)
    ''', (id_novo_pedido, id_livro, quantidade))
    
    # MODIFICAR AUTOMATICAMENTE O ESTOQUE
    cursor.execute('''
        UPDATE ESTOQUE 
        SET quantidade = quantidade - ? 
        WHERE id_livro = ?
    ''', (quantidade, id_livro))
    
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_pedidos'))

    dados_atualizados = {
        "labels_vendas": [...],
        "valores_vendas": [...],
        "labels_generos": [...],
        "valores_generos": [...]
    }
    
    # O comando 'broadcast=True' envia o dado para TODOS os computadores com o painel aberto
    socketio.emit('venda_realizada', dados_atualizados, broadcast=True) 

# ROTA PARA EXCLUIR UM PEDIDO JÁ FEITO
@app.route('/pedidos/excluir/<int:id_pedido>', methods=['POST'])
def excluir_pedido(id_pedido):
    if 'usuario_logado' not in session:
        return redirect(url_for('index'))
        
    conn = get_db_connection()
    conn.execute('DELETE FROM PEDIDO WHERE id_pedido = ?', (id_pedido,))
    conn.commit()
    conn.close()
    
    return redirect(url_for('listar_pedidos'))

# ===================================================================
if __name__ == '__main__':
    socketio.run(app, debug=True)