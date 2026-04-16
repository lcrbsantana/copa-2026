from flask import (Flask, render_template, request, redirect, url_for,
                   session, jsonify, send_file, flash)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import sqlite3
import os
import json
from datetime import datetime, date, timedelta
from functools import wraps
from io import BytesIO

load_dotenv()  # carrega .env em desenvolvimento; ignorado no Render (usa env vars)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'copa2026_secret_key_xK8mP2nQ9r')
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.environ.get('DATABASE_PATH', os.path.join(BASE_DIR, 'copa_apostas.db'))


# ---------------------------------------------------------------------------
# Estrutura das apostas
# ---------------------------------------------------------------------------
BETTING_OPTIONS = [
    {
        'id': 'resultado',
        'name': 'Resultado da Partida',
        'rows': [
            ['Casa', 'Empate', 'Fora'],
            ['Empate Anula (Casa)', 'Empate Anula (Fora)'],
            ['Dupla Chance (Casa)', 'Dupla Chance (Fora)'],
        ]
    },
    {
        'id': 'intervalo',
        'name': 'Resultado no Intervalo',
        'rows': [
            ['Casa', 'Empate', 'Fora'],
            ['Empate Anula (Casa)', 'Empate Anula (Fora)'],
            ['Dupla Chance (Casa)', 'Dupla Chance (Fora)'],
        ]
    },
    {
        'id': 'gols',
        'name': 'Gols',
        'rows': [
            ['+1,5gols FT', '+2,5gols FT', '+3,5gols FT'],
            ['+0,5gols FT Casa', '+0,5gols FT Fora'],
            ['+0,5gols HT', '+1,5gols HT'],
            ['Ambos Marcam'],
        ]
    },
    {
        'id': 'escanteios',
        'name': 'Escanteios',
        'rows': [
            ['Casa FT', 'Fora FT'],
            ['+4,5cantos FT Casa', '+4,5cantos FT Fora'],
            ['+5,5cantos FT Casa', '+5,5cantos FT Fora'],
            ['+6,5cantos FT Casa', '+6,5cantos FT Fora'],
            ['Casa HT', 'Fora HT'],
            ['+2,5cantos HT Casa', '+2,5cantos HT Fora'],
            ['+3,5cantos HT Casa', '+3,5cantos HT Fora'],
            ['+4,5cantos HT Casa', '+4,5cantos HT Fora'],
        ]
    }
]

# Códigos ISO 3166-1 alpha-2 → usados com flagcdn.com
FLAGS = {
    'México': 'mx', 'Canadá': 'ca', 'Noruega': 'no', 'Jordânia': 'jo',
    'EUA': 'us', 'Honduras': 'hn', 'Ucrânia': 'ua', 'Qatar': 'qa',
    'Brasil': 'br', 'Chile': 'cl', 'Japão': 'jp', 'Camarões': 'cm',
    'Argentina': 'ar', 'Peru': 'pe', 'Coreia do Sul': 'kr', 'Nigéria': 'ng',
    'França': 'fr', 'Bolívia': 'bo', 'Senegal': 'sn', 'Indonésia': 'id',
    'Espanha': 'es', 'Colômbia': 'co', 'Tunísia': 'tn', 'Austrália': 'au',
    'Alemanha': 'de', 'Equador': 'ec', 'Costa do Marfim': 'ci', 'Eslováquia': 'sk',
    'Inglaterra': 'gb-eng', 'Uruguai': 'uy', 'Egito': 'eg', 'Sérvia': 'rs',
    'Portugal': 'pt', 'Venezuela': 've', 'Marrocos': 'ma', 'África do Sul': 'za',
    'Holanda': 'nl', 'Paraguai': 'py', 'Argélia': 'dz', 'Turquia': 'tr',
    'Bélgica': 'be', 'Irã': 'ir', 'Gana': 'gh', 'Dinamarca': 'dk',
    'Itália': 'it', 'Croácia': 'hr', 'Arábia Saudita': 'sa', 'Polônia': 'pl',
}

GROUPS_DATA = [
    ('Grupo A', ['México', 'Canadá', 'Noruega', 'Jordânia']),
    ('Grupo B', ['EUA', 'Honduras', 'Ucrânia', 'Qatar']),
    ('Grupo C', ['Brasil', 'Chile', 'Japão', 'Camarões']),
    ('Grupo D', ['Argentina', 'Peru', 'Coreia do Sul', 'Nigéria']),
    ('Grupo E', ['França', 'Bolívia', 'Senegal', 'Indonésia']),
    ('Grupo F', ['Espanha', 'Colômbia', 'Tunísia', 'Austrália']),
    ('Grupo G', ['Alemanha', 'Equador', 'Costa do Marfim', 'Eslováquia']),
    ('Grupo H', ['Inglaterra', 'Uruguai', 'Egito', 'Sérvia']),
    ('Grupo I', ['Portugal', 'Venezuela', 'Marrocos', 'África do Sul']),
    ('Grupo J', ['Holanda', 'Paraguai', 'Argélia', 'Turquia']),
    ('Grupo K', ['Bélgica', 'Irã', 'Gana', 'Dinamarca']),
    ('Grupo L', ['Itália', 'Croácia', 'Arábia Saudita', 'Polônia']),
]

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


def generate_group_stage():
    """Gera os 72 jogos da fase de grupos (3 rodadas, 2 jogos por grupo por rodada)."""
    games = []
    times_a = ['13:00', '22:00']
    times_b = ['16:00', '19:00']

    for g_idx, (group_name, teams) in enumerate(GROUPS_DATA):
        t1, t2, t3, t4 = teams
        day_offset = g_idx // 2
        is_even = (g_idx % 2 == 0)

        # Rodada 1
        d1 = (date(2026, 6, 11) + timedelta(days=day_offset)).strftime('%Y-%m-%d')
        games += [
            (group_name, t1, FLAGS.get(t1, ''), t2, FLAGS.get(t2, ''), d1,
             times_a[0] if is_even else times_a[1], 'Fase de Grupos'),
            (group_name, t3, FLAGS.get(t3, ''), t4, FLAGS.get(t4, ''), d1,
             times_b[0] if is_even else times_b[1], 'Fase de Grupos'),
        ]

        # Rodada 2
        d2 = (date(2026, 6, 18) + timedelta(days=day_offset)).strftime('%Y-%m-%d')
        games += [
            (group_name, t1, FLAGS.get(t1, ''), t3, FLAGS.get(t3, ''), d2,
             times_a[0] if is_even else times_a[1], 'Fase de Grupos'),
            (group_name, t2, FLAGS.get(t2, ''), t4, FLAGS.get(t4, ''), d2,
             times_b[0] if is_even else times_b[1], 'Fase de Grupos'),
        ]

        # Rodada 3 (simultâneas)
        d3 = (date(2026, 6, 25) + timedelta(days=day_offset)).strftime('%Y-%m-%d')
        games += [
            (group_name, t1, FLAGS.get(t1, ''), t4, FLAGS.get(t4, ''), d3,
             '20:00', 'Fase de Grupos'),
            (group_name, t2, FLAGS.get(t2, ''), t3, FLAGS.get(t3, ''), d3,
             '20:00', 'Fase de Grupos'),
        ]

    return games


def generate_knockout_games():
    """Gera jogos placeholder das fases eliminatórias."""
    phases = [
        ('Oitavas de Final',  'Jul 04', '2026-07-04', '2026-07-07'),
        ('Quartas de Final',  'Jul 11', '2026-07-11', '2026-07-13'),
        ('Semifinal',         'Jul 17', '2026-07-17', '2026-07-18'),
        ('Final / 3º Lugar',  'Jul 21', '2026-07-21', '2026-07-22'),
    ]
    times_ko = ['16:00', '20:00', '16:00', '20:00',
                '16:00', '20:00', '16:00', '20:00',
                '16:00', '20:00', '20:00', '16:00',
                '20:00', '16:00', '20:00', '20:00']
    counts = [16, 8, 4, 3]
    games = []
    t_idx = 0
    for (phase, _, d_start, d_end), total in zip(phases, counts):
        start = date.fromisoformat(d_start)
        end = date.fromisoformat(d_end)
        days = (end - start).days + 1
        for i in range(total):
            day = start + timedelta(days=(i * days) // total)
            games.append((
                phase,
                f'A Definir ({phase[:3]}{i*2+1})', '',
                f'A Definir ({phase[:3]}{i*2+2})', '',
                day.strftime('%Y-%m-%d'),
                times_ko[t_idx % len(times_ko)],
                phase
            ))
            t_idx += 1
    return games


def init_db():
    db = get_db()
    db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL DEFAULT '',
            role TEXT NOT NULL DEFAULT 'user',
            must_change_password INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_name TEXT,
            home_team TEXT NOT NULL,
            home_flag TEXT DEFAULT '',
            away_team TEXT NOT NULL,
            away_flag TEXT DEFAULT '',
            game_date TEXT NOT NULL,
            game_time TEXT NOT NULL,
            phase TEXT DEFAULT 'Fase de Grupos'
        );

        CREATE TABLE IF NOT EXISTS bet_selections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            game_id INTEGER NOT NULL,
            bet_group_id TEXT NOT NULL,
            bet_row_index INTEGER NOT NULL,
            bet_option TEXT NOT NULL,
            is_submitted INTEGER DEFAULT 0,
            submitted_at TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, game_id, bet_group_id, bet_row_index),
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (game_id) REFERENCES games(id)
        );
    ''')

    # Admin padrão
    cur = db.execute('SELECT id FROM users WHERE username = ?', ('admin',))
    if not cur.fetchone():
        hashed = generate_password_hash('copa1234')
        db.execute(
            'INSERT INTO users (username,password_hash,full_name,role,must_change_password) '
            'VALUES (?,?,?,?,?)',
            ('admin', hashed, 'Administrador', 'admin', 1)
        )

    # Jogos
    cur = db.execute('SELECT COUNT(*) FROM games')
    if cur.fetchone()[0] == 0:
        all_games = generate_group_stage() + generate_knockout_games()
        db.executemany(
            'INSERT INTO games (group_name,home_team,home_flag,away_team,away_flag,game_date,game_time,phase) '
            'VALUES (?,?,?,?,?,?,?,?)',
            all_games
        )

    db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Decorators de autenticação
# ---------------------------------------------------------------------------

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Acesso restrito ao Administrador.', 'danger')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated


# ---------------------------------------------------------------------------
# Helpers de lógica
# ---------------------------------------------------------------------------

def game_datetime(game):
    return datetime.strptime(f"{game['game_date']} {game['game_time']}", '%Y-%m-%d %H:%M')


def get_bet_status(db, user_id, game_id):
    """Retorna 'enviado', 'preenchendo' ou 'pendente'."""
    rows = db.execute(
        'SELECT is_submitted FROM bet_selections WHERE user_id=? AND game_id=?',
        (user_id, game_id)
    ).fetchall()
    if not rows:
        return 'pendente'
    if any(r['is_submitted'] for r in rows):
        return 'enviado'
    return 'preenchendo'


def enrich_games(db, games, user_id):
    """Adiciona status de aposta e flag de jogo passado a cada jogo."""
    now = datetime.now()
    result = []
    for g in games:
        gd = dict(g)
        gd['past'] = game_datetime(gd) < now
        gd['status'] = get_bet_status(db, user_id, gd['id'])
        result.append(gd)
    return result


# ---------------------------------------------------------------------------
# Rotas de autenticação
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('home'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        db = get_db()
        user = db.execute('SELECT * FROM users WHERE username=?', (username,)).fetchone()
        db.close()
        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['full_name'] = user['full_name']
            session['role'] = user['role']
            if user['must_change_password']:
                return redirect(url_for('change_password'))
            return redirect(url_for('home'))
        flash('Usuário ou senha inválidos.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        new_pw = request.form.get('new_password', '')
        confirm = request.form.get('confirm_password', '')
        if len(new_pw) < 6:
            flash('A senha deve ter pelo menos 6 caracteres.', 'danger')
        elif new_pw != confirm:
            flash('As senhas não coincidem.', 'danger')
        elif new_pw == 'copa1234':
            flash('A nova senha não pode ser igual à senha padrão.', 'danger')
        else:
            db = get_db()
            db.execute(
                'UPDATE users SET password_hash=?, must_change_password=0 WHERE id=?',
                (generate_password_hash(new_pw), session['user_id'])
            )
            db.commit()
            db.close()
            flash('Senha alterada com sucesso!', 'success')
            return redirect(url_for('home'))
    return render_template('change_password.html')


# ---------------------------------------------------------------------------
# Página Início
# ---------------------------------------------------------------------------

@app.route('/inicio')
@login_required
def home():
    db = get_db()
    today = date.today().strftime('%Y-%m-%d')
    tomorrow = (date.today() + timedelta(days=1)).strftime('%Y-%m-%d')
    games = db.execute(
        'SELECT * FROM games WHERE game_date IN (?,?) ORDER BY game_date, game_time',
        (today, tomorrow)
    ).fetchall()
    games = enrich_games(db, games, session['user_id'])
    db.close()
    return render_template('index.html', games=games, today=today, tomorrow=tomorrow,
                           betting_options=BETTING_OPTIONS)


# ---------------------------------------------------------------------------
# Página Jogos
# ---------------------------------------------------------------------------

@app.route('/jogos')
@login_required
def games_page():
    db = get_db()
    games = db.execute(
        'SELECT * FROM games ORDER BY game_date, game_time'
    ).fetchall()
    games = enrich_games(db, games, session['user_id'])
    db.close()
    return render_template('games.html', games=games, betting_options=BETTING_OPTIONS)


# ---------------------------------------------------------------------------
# API: Carregar apostas de um jogo
# ---------------------------------------------------------------------------

@app.route('/api/bets/<int:game_id>')
@login_required
def api_get_bets(game_id):
    db = get_db()
    # Verifica se jogo ainda não ocorreu
    game = db.execute('SELECT * FROM games WHERE id=?', (game_id,)).fetchone()
    if not game:
        db.close()
        return jsonify({'error': 'Jogo não encontrado'}), 404

    if game_datetime(dict(game)) < datetime.now():
        db.close()
        return jsonify({'error': 'Jogo já encerrado'}), 403

    rows = db.execute(
        'SELECT bet_group_id, bet_row_index, bet_option, is_submitted '
        'FROM bet_selections WHERE user_id=? AND game_id=?',
        (session['user_id'], game_id)
    ).fetchall()
    db.close()

    selections = {}
    is_submitted = False
    for r in rows:
        key = f"{r['bet_group_id']}_{r['bet_row_index']}"
        selections[key] = r['bet_option']
        if r['is_submitted']:
            is_submitted = True

    return jsonify({'selections': selections, 'is_submitted': is_submitted})


# ---------------------------------------------------------------------------
# API: Salvar seleção individual
# ---------------------------------------------------------------------------

@app.route('/api/bets/save', methods=['POST'])
@login_required
def api_save_bet():
    data = request.get_json()
    game_id = data.get('game_id')
    group_id = data.get('group_id')
    row_index = data.get('row_index')
    option = data.get('option')

    if None in (game_id, group_id, row_index, option):
        return jsonify({'error': 'Dados incompletos'}), 400

    db = get_db()
    game = db.execute('SELECT * FROM games WHERE id=?', (game_id,)).fetchone()
    if not game or game_datetime(dict(game)) < datetime.now():
        db.close()
        return jsonify({'error': 'Jogo não disponível'}), 403

    db.execute(
        '''INSERT INTO bet_selections (user_id, game_id, bet_group_id, bet_row_index, bet_option, is_submitted, updated_at)
           VALUES (?, ?, ?, ?, ?, 0, CURRENT_TIMESTAMP)
           ON CONFLICT(user_id, game_id, bet_group_id, bet_row_index)
           DO UPDATE SET bet_option=excluded.bet_option, is_submitted=0, updated_at=CURRENT_TIMESTAMP''',
        (session['user_id'], game_id, group_id, row_index, option)
    )
    db.commit()
    db.close()
    return jsonify({'ok': True})


# ---------------------------------------------------------------------------
# API: Enviar apostas (submeter)
# ---------------------------------------------------------------------------

@app.route('/api/bets/submit', methods=['POST'])
@login_required
def api_submit_bets():
    data = request.get_json()
    game_id = data.get('game_id')
    if not game_id:
        return jsonify({'error': 'game_id ausente'}), 400

    db = get_db()
    game = db.execute('SELECT * FROM games WHERE id=?', (game_id,)).fetchone()
    if not game or game_datetime(dict(game)) < datetime.now():
        db.close()
        return jsonify({'error': 'Jogo não disponível'}), 403

    db.execute(
        '''UPDATE bet_selections
           SET is_submitted=1, submitted_at=CURRENT_TIMESTAMP
           WHERE user_id=? AND game_id=?''',
        (session['user_id'], game_id)
    )
    db.commit()
    db.close()
    return jsonify({'ok': True})


# ---------------------------------------------------------------------------
# Página Apostas (admin)
# ---------------------------------------------------------------------------

@app.route('/apostas')
@admin_required
def bets_admin():
    db = get_db()
    games = db.execute('SELECT * FROM games ORDER BY game_date, game_time').fetchall()
    users = db.execute("SELECT * FROM users ORDER BY full_name").fetchall()

    now = datetime.now()
    result_games = []
    for g in games:
        gd = dict(g)
        gd['past'] = game_datetime(gd) < now

        # Todas as apostas submetidas para este jogo
        all_sels = db.execute(
            '''SELECT bs.user_id, bs.bet_group_id, bs.bet_row_index, bs.bet_option
               FROM bet_selections bs
               WHERE bs.game_id=? AND bs.is_submitted=1''',
            (g['id'],)
        ).fetchall()

        # Por usuário
        user_bets = {}
        for u in users:
            user_bets[u['id']] = {}
        for sel in all_sels:
            uid = sel['user_id']
            key = f"{sel['bet_group_id']}_{sel['bet_row_index']}"
            if uid not in user_bets:
                user_bets[uid] = {}
            user_bets[uid][key] = sel['bet_option']

        # Contagem por opção — chave "group_id|row_idx|option" para evitar colisão entre grupos
        option_counts = {}
        submitted_user_ids = set()
        for sel in all_sels:
            submitted_user_ids.add(sel['user_id'])
            key = f"{sel['bet_group_id']}|{sel['bet_row_index']}|{sel['bet_option']}"
            option_counts[key] = option_counts.get(key, 0) + 1

        total_submitted = len(submitted_user_ids)

        # Destaques (>= 80%) — conjunto de chaves compostas
        highlights = set()
        if total_submitted > 0:
            for key, cnt in option_counts.items():
                if cnt / total_submitted >= 0.8:
                    highlights.add(key)

        gd['user_bets'] = user_bets
        gd['option_counts'] = option_counts
        gd['total_submitted'] = total_submitted
        gd['highlights'] = list(highlights)
        result_games.append(gd)

    db.close()
    return render_template('bets.html', games=result_games, users=list(users),
                           betting_options=BETTING_OPTIONS)


# ---------------------------------------------------------------------------
# PDF: Relatório de Apostas
# ---------------------------------------------------------------------------

@app.route('/apostas/pdf')
@admin_required
def bets_pdf():
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer,
                                        Table, TableStyle, HRFlowable)
        from reportlab.lib.enums import TA_CENTER, TA_LEFT
    except ImportError:
        return "reportlab não instalado. Execute: pip install reportlab", 500

    db = get_db()
    games = db.execute('SELECT * FROM games ORDER BY game_date, game_time').fetchall()
    users = db.execute("SELECT * FROM users ORDER BY full_name").fetchall()

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                            leftMargin=1.5*cm, rightMargin=1.5*cm,
                            topMargin=2*cm, bottomMargin=2*cm)

    styles = getSampleStyleSheet()
    style_title = ParagraphStyle('title', parent=styles['Title'], fontSize=18,
                                 textColor=colors.HexColor('#003087'), spaceAfter=4)
    style_sub = ParagraphStyle('sub', parent=styles['Normal'], fontSize=9,
                               textColor=colors.grey, spaceAfter=12)
    style_game = ParagraphStyle('game', parent=styles['Heading2'], fontSize=12,
                                textColor=colors.white, backColor=colors.HexColor('#003087'),
                                spaceAfter=2, spaceBefore=10, leftIndent=6)
    style_group_hdr = ParagraphStyle('grphdr', parent=styles['Heading3'], fontSize=10,
                                     textColor=colors.HexColor('#003087'), spaceBefore=6)
    style_normal = ParagraphStyle('norm', parent=styles['Normal'], fontSize=9)
    style_highlight = ParagraphStyle('hl', parent=styles['Normal'], fontSize=9,
                                     backColor=colors.HexColor('#FFF3CD'),
                                     textColor=colors.HexColor('#856404'))

    story = []
    story.append(Paragraph('Copa do Mundo 2026', style_title))
    story.append(Paragraph(
        f'Relatório de Apostas — gerado em {datetime.now().strftime("%d/%m/%Y %H:%M")}',
        style_sub))
    story.append(HRFlowable(width='100%', thickness=2, color=colors.HexColor('#003087')))
    story.append(Spacer(1, 0.3*cm))

    for g in games:
        gd = dict(g)
        all_sels = db.execute(
            'SELECT user_id, bet_group_id, bet_row_index, bet_option '
            'FROM bet_selections WHERE game_id=? AND is_submitted=1',
            (g['id'],)
        ).fetchall()

        if not all_sels:
            continue

        submitted_users = set(s['user_id'] for s in all_sels)
        total = len(submitted_users)
        # Chave composta: "group_id|row_idx|option"
        option_counts = {}
        for s in all_sels:
            key = f"{s['bet_group_id']}|{s['bet_row_index']}|{s['bet_option']}"
            option_counts[key] = option_counts.get(key, 0) + 1

        highlights = {k for k, cnt in option_counts.items()
                      if total > 0 and cnt / total >= 0.8}

        game_dt = f"{gd['game_date'][8:10]}/{gd['game_date'][5:7]}/{gd['game_date'][:4]}"
        header_txt = (f"  {gd.get('group_name','') or gd['phase']}  |  "
                      f"{gd['home_team']}  vs  "
                      f"{gd['away_team']}  |  "
                      f"{game_dt} {gd['game_time']}  |  {total} aposta(s) enviada(s)")
        story.append(Paragraph(header_txt, style_game))

        for grp in BETTING_OPTIONS:
            has_data = False
            grp_rows = []
            for r_idx, row_opts in enumerate(grp['rows']):
                for opt in row_opts:
                    opt_key = f"{grp['id']}|{r_idx}|{opt}"
                    cnt = option_counts.get(opt_key, 0)
                    if cnt > 0:
                        has_data = True
                        pct = round(cnt / total * 100) if total else 0
                        is_hl = opt_key in highlights
                        txt = f"{'★ ' if is_hl else ''}{opt}"
                        grp_rows.append([txt, f"{cnt}", f"{pct}%"])

            if has_data:
                story.append(Paragraph(grp['name'], style_group_hdr))
                col_widths = [11*cm, 2*cm, 2.5*cm]
                tbl = Table([['Opção', 'Votos', '%']] + grp_rows,
                            colWidths=col_widths)
                tbl_style = TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#003087')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.lightgrey),
                    ('ROWBACKGROUNDS', (0, 1), (-1, -1),
                     [colors.white, colors.HexColor('#f8f9fa')]),
                    ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ])
                # Destaca linhas com >= 80%
                for i, row in enumerate(grp_rows):
                    if row[0].startswith('★'):
                        tbl_style.add('BACKGROUND', (0, i+1), (-1, i+1),
                                      colors.HexColor('#FFF3CD'))
                        tbl_style.add('TEXTCOLOR', (0, i+1), (-1, i+1),
                                      colors.HexColor('#856404'))
                        tbl_style.add('FONTNAME', (0, i+1), (-1, i+1), 'Helvetica-Bold')
                tbl.setStyle(tbl_style)
                story.append(tbl)
                story.append(Spacer(1, 0.2*cm))

        story.append(Spacer(1, 0.3*cm))

    db.close()
    doc.build(story)
    buffer.seek(0)
    return send_file(buffer, mimetype='application/pdf',
                     download_name='relatorio_apostas_copa2026.pdf',
                     as_attachment=True)


# ---------------------------------------------------------------------------
# Página Usuários (admin)
# ---------------------------------------------------------------------------

@app.route('/usuarios')
@admin_required
def users_page():
    db = get_db()
    users = db.execute('SELECT * FROM users ORDER BY full_name').fetchall()
    db.close()
    return render_template('users.html', users=users)


@app.route('/usuarios/novo', methods=['POST'])
@admin_required
def user_new():
    username = request.form.get('username', '').strip()
    full_name = request.form.get('full_name', '').strip()
    role = request.form.get('role', 'user')

    if not username or not full_name:
        flash('Nome de usuário e nome completo são obrigatórios.', 'danger')
        return redirect(url_for('users_page'))

    db = get_db()
    try:
        hashed = generate_password_hash('copa1234')
        db.execute(
            'INSERT INTO users (username, password_hash, full_name, role, must_change_password) '
            'VALUES (?,?,?,?,1)',
            (username, hashed, full_name, role)
        )
        db.commit()
        flash(f'Usuário "{username}" criado com senha padrão copa1234.', 'success')
    except sqlite3.IntegrityError:
        flash(f'Usuário "{username}" já existe.', 'danger')
    finally:
        db.close()
    return redirect(url_for('users_page'))


@app.route('/usuarios/editar/<int:user_id>', methods=['POST'])
@admin_required
def user_edit(user_id):
    full_name = request.form.get('full_name', '').strip()
    role = request.form.get('role', 'user')
    reset_pw = request.form.get('reset_password') == '1'

    if not full_name:
        flash('Nome completo é obrigatório.', 'danger')
        return redirect(url_for('users_page'))

    db = get_db()
    if reset_pw:
        hashed = generate_password_hash('copa1234')
        db.execute(
            'UPDATE users SET full_name=?, role=?, password_hash=?, must_change_password=1 WHERE id=?',
            (full_name, role, hashed, user_id)
        )
        flash('Usuário atualizado e senha redefinida para copa1234.', 'success')
    else:
        db.execute(
            'UPDATE users SET full_name=?, role=? WHERE id=?',
            (full_name, role, user_id)
        )
        flash('Usuário atualizado com sucesso.', 'success')
    db.commit()
    db.close()
    return redirect(url_for('users_page'))


@app.route('/usuarios/excluir/<int:user_id>', methods=['POST'])
@admin_required
def user_delete(user_id):
    if user_id == session['user_id']:
        flash('Você não pode excluir seu próprio usuário.', 'danger')
        return redirect(url_for('users_page'))
    db = get_db()
    db.execute('DELETE FROM bet_selections WHERE user_id=?', (user_id,))
    db.execute('DELETE FROM users WHERE id=?', (user_id,))
    db.commit()
    db.close()
    flash('Usuário excluído.', 'success')
    return redirect(url_for('users_page'))


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Filtros Jinja2
# ---------------------------------------------------------------------------

@app.template_filter('flag_img')
def flag_img_filter(code, size='20x15', css_class='flag-img'):
    """Gera <img> de bandeira a partir do código ISO (ex: 'br')."""
    if not code:
        return ''
    # Inglaterra usa gb-eng (subdivisão) — usa flagcdn com /40x30/
    url = f"https://flagcdn.com/{size}/{code}.png"
    return f'<img src="{url}" alt="{code}" class="{css_class}" loading="lazy">'


@app.template_filter('format_date')
def format_date_filter(value):
    """Converte '2026-06-11' para '11/06/2026'."""
    try:
        return datetime.strptime(value, '%Y-%m-%d').strftime('%d/%m/%Y')
    except Exception:
        return value


@app.template_filter('enumerate')
def enumerate_filter(iterable, start=0):
    return enumerate(iterable, start)


@app.context_processor
def inject_betting_options_js():
    """Injeta BETTING_OPTIONS como JSON para uso no JS e variáveis globais."""
    return {
        'betting_options_json': json.dumps(BETTING_OPTIONS),
        'betting_options': BETTING_OPTIONS,
        'current_year': date.today().year,
    }


# ---------------------------------------------------------------------------
# Inicialização do banco (executada sempre que o processo sobe, inclusive no reloader)
# ---------------------------------------------------------------------------

init_db()

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
    app.run(debug=debug, host='0.0.0.0', port=port)
