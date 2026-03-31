from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import requests
import json
from config import *

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_change_me'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///app.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    balance = db.Column(db.Float, default=0.0)
    ton_address = db.Column(db.String(66), nullable=True)

class Novel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    seller_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    content = db.Column(db.Text)  
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class TxLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # deposit/buy/withdraw
    amount_ton = db.Column(db.Float, nullable=False)
    tx_hash = db.Column(db.String(66), nullable=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='txs')

with app.app_context():
    db.create_all()

def get_ton_price_rub():
    try:
        r = requests.get(COINGECKO_TON_RUB, timeout=5)
        return r.json()['the-open-network']['rub']
    except:
        return 600.0  # fallback ~TON price RUB

def check_deposits(user):
    if not SITE_TON_ADDRESS:
        return False
    # Check incoming to site wallet, attribute to user (simplified: last tx from user addr)
    try:
        params = {'address': SITE_TON_ADDRESS, 'limit': 10}
        if TON_API_KEY:
            params['api_key'] = TON_API_KEY
        r = requests.get(TON_API_URL + 'getTransactions', params=params, timeout=10)
        data = r.json()
        if 'result' not in data:
            return False
        txs = data['result']
        price = get_ton_price_rub()
        for tx in reversed(txs):
            if 'in_msg' in tx and tx['in_msg'].get('source', '') == user.ton_address and tx['in_msg'].get('value', 0) / 1e9 > MIN_DEPOSIT_TON:
                amount_ton = tx['in_msg']['value'] / 1e9
                amount_rub = amount_ton * price
                user.balance += amount_rub
                # Log
                txlog = TxLog(user_id=user.id, type='deposit', amount_ton=amount_ton, tx_hash=tx.get('transaction_id', ''))
                db.session.add(txlog)
                db.session.commit()
                flash(f'Deposit {amount_ton:.4f} TON credited!')
                return True
        return False
    except Exception as e:
        print(f'Deposit check error: {e}')
        return False

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('marketplace'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        if User.query.filter_by(username=username).first():
            flash('Username exists')
            return render_template('register.html')
        user = User(username=username, password_hash=password)
        db.session.add(user)
        db.session.commit()
        flash('Registered')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password_hash, request.form['password']):
            session['user_id'] = user.id
            flash('Logged in')
            return redirect(url_for('balance'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

@app.route('/balance')
def balance():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    check_deposits(user)
    return render_template('balance.html', user=user)

@app.route('/connect_ton', methods=['POST'])
def connect_ton():
    if 'user_id' not in session:
        return jsonify({'success': False, 'error': 'Not logged in'}), 401
    data = request.json
    user = User.query.get(session['user_id'])
    user.ton_address = data['ton_address']
    db.session.commit()
    flash('TON wallet connected!')
    return jsonify({'success': True})

@app.route('/connect_ton_manual', methods=['POST'])
def connect_ton_manual():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    ton_addr = request.form['ton_address']
    # Validate TON address
    if len(ton_addr) == 48 and ton_addr.startswith('EQ') and all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_' for c in ton_addr[2:]):
        user.ton_address = ton_addr
        db.session.commit()
        flash('✅ TON адрес верный! Укажите USD для депозита.')
        return render_template('balance.html', user=user, show_deposit=True)
    else:
        flash('❌ Неверный TON адрес!')
        return redirect(url_for('balance'))

@app.route('/deposit_usd', methods=['POST'])
def deposit_usd():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    usd = float(request.form['usd_amount'])
    ton_amount = usd / get_ton_price_rub()
    flash(f'Готовьте {ton_amount:.4f} TON (~{usd}$ на {SITE_TON_ADDRESS}). Отслеживаем...')
    return redirect(url_for('balance'))

@app.route('/api/deposit_address')
def deposit_address():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    user = User.query.get(session['user_id'])
    return jsonify({'address': user.ton_address or None})

@app.route('/api/check_deposit', methods=['POST'])
def api_check_deposit():
    if 'user_id' not in session:
        return jsonify({'updated': False}), 401
    user = User.query.get(session['user_id'])
    updated = check_deposits(user)
    return jsonify({'updated': updated})

@app.route('/balance/topup', methods=['POST'])
def topup():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if user.ton_address:
        flash('TON wallet connected. Send TON to your deposit address. Monitoring active.')
    else:
        flash('Connect TON wallet first to enable deposits.')
    check_deposits(user)
    return redirect(url_for('balance'))

@app.route('/balance/withdraw', methods=['POST'])
def withdraw():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    amount = float(request.form['amount'])
    user = User.query.get(session['user_id'])
    if user.balance >= amount:
        user.balance -= amount
        db.session.commit()
        flash(f'Withdrawal {amount} successful')
    else:
        flash('Insufficient balance')
    return redirect(url_for('balance'))

@app.route('/marketplace')
def marketplace():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    novels = Novel.query.all()
    return render_template('marketplace.html', novels=novels)

@app.route('/sell', methods=['GET', 'POST'])
def sell():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        price = float(request.form['price'])
        content = request.form['content']
        novel = Novel(title=title, description=description, price=price, seller_id=session['user_id'], content=content)
        db.session.add(novel)
        db.session.commit()
        flash('Novel listed for sale')
        return redirect(url_for('marketplace'))
    return render_template('sell.html')

@app.route('/buy/<int:novel_id>', methods=['POST'])
def buy(novel_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    novel = Novel.query.get(novel_id)
    if not novel:
        flash('Novel not found')
        return redirect(url_for('marketplace'))
    buyer = User.query.get(session['user_id'])
    seller = User.query.get(novel.seller_id)
    price_ton = novel.price / get_ton_price_rub()
    # Simulate TON transfer buyer -> seller
    flash(f'TON transfer {price_ton:.4f} TON to seller {seller.username}. Balance deducted {novel.price} RUB.')
    buyer.balance -= novel.price
    seller.balance += novel.price
    db.session.commit()
    flash(f'Bought "{novel.title}" - paid {novel.price} RUB equivalent TON')
    return redirect(url_for('marketplace'))

if __name__ == '__main__':
    app.run(debug=True)

