from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, decode_token
from flask_socketio import SocketIO, emit
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import paramiko
import io
import threading
import time
from typing import Dict, Any
import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'ssh-tool-secret-key-2024'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'ssh_tool.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY') or 'jwt-secret-key-ssh-2024'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)

app = Flask(__name__)
app.config.from_object(Config)

CORS(app, supports_credentials=True)
db = SQLAlchemy(app)
jwt = JWTManager(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

ssh_sessions: Dict[str, Dict[str, Any]] = {}

@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    return jsonify({
        'msg': 'Token已过期，请重新登录'
    }), 401

@jwt.invalid_token_loader
def invalid_token_callback(error):
    return jsonify({
        'msg': f'Token无效: {str(error)}'
    }), 422

@jwt.unauthorized_loader
def missing_token_callback(error):
    return jsonify({
        'msg': '缺少Token，请先登录'
    }), 401

@jwt.revoked_token_loader
def revoked_token_callback(jwt_header, jwt_payload):
    return jsonify({
        'msg': 'Token已被撤销'
    }), 401

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    ssh_keys = db.relationship('SSHKey', backref='owner', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class SSHKey(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    host = db.Column(db.String(255), nullable=False)
    port = db.Column(db.Integer, default=22)
    username = db.Column(db.String(100), nullable=False)
    password = db.Column(db.String(255), nullable=True)
    private_key = db.Column(db.Text, nullable=True)
    passphrase = db.Column(db.String(255), nullable=True)
    auth_type = db.Column(db.String(20), default='password')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'host': self.host,
            'port': self.port,
            'username': self.username,
            'auth_type': self.auth_type,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class SSHClient:
    def __init__(self, sid):
        self.sid = sid
        self.client = None
        self.channel = None
        self.thread = None
        self.running = False

    def connect(self, host, port, username, password=None, private_key=None, passphrase=None):
        try:
            self.client = paramiko.SSHClient()
            self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            if private_key:
                pkey = paramiko.RSAKey.from_private_key(
                    io.StringIO(private_key),
                    password=passphrase
                )
                self.client.connect(
                    hostname=host,
                    port=port,
                    username=username,
                    pkey=pkey,
                    timeout=10
                )
            else:
                self.client.connect(
                    hostname=host,
                    port=port,
                    username=username,
                    password=password,
                    timeout=10
                )

            self.channel = self.client.invoke_shell(term='xterm', width=120, height=40)
            self.running = True
            self.thread = threading.Thread(target=self._receive_data)
            self.thread.daemon = True
            self.thread.start()

            return True, "连接成功"
        except paramiko.AuthenticationException:
            return False, "身份验证失败"
        except paramiko.SSHException as e:
            return False, f"SSH错误: {str(e)}"
        except Exception as e:
            return False, f"连接失败: {str(e)}"

    def _receive_data(self):
        while self.running and self.channel:
            try:
                if self.channel.recv_ready():
                    data = self.channel.recv(4096).decode('utf-8', errors='replace')
                    socketio.emit('ssh_output', {'data': data}, room=self.sid)
                else:
                    time.sleep(0.05)
            except Exception as e:
                socketio.emit('ssh_output', {'data': f'\r\n[错误: {str(e)}]\r\n'}, room=self.sid)
                break

    def send_data(self, data):
        if self.channel and self.running:
            self.channel.send(data)
            return True
        return False

    def resize(self, width, height):
        if self.channel:
            self.channel.resize_pty(width=width, height=height)

    def close(self):
        self.running = False
        if self.channel:
            try:
                self.channel.close()
            except:
                pass
        if self.client:
            try:
                self.client.close()
            except:
                pass

@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({'msg': '用户名和密码不能为空'}), 400
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'msg': '用户名已存在'}), 400
    
    user = User(username=data['username'])
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    
    return jsonify({'msg': '注册成功'}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    
    if not data or 'username' not in data or 'password' not in data:
        return jsonify({'msg': '用户名和密码不能为空'}), 400
    
    user = User.query.filter_by(username=data['username']).first()
    
    if not user or not user.check_password(data['password']):
        return jsonify({'msg': '用户名或密码错误'}), 401
    
    access_token = create_access_token(identity=user.id)
    return jsonify({
        'access_token': access_token,
        'username': user.username
    }), 200

@app.route('/api/user', methods=['GET'])
@jwt_required()
def get_user():
    user_id = get_jwt_identity()
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'msg': '用户不存在'}), 404
    
    return jsonify({
        'id': user.id,
        'username': user.username,
        'created_at': user.created_at.isoformat()
    }), 200

@app.route('/api/ssh-keys', methods=['GET', 'POST'])
@jwt_required()
def manage_ssh_keys():
    user_id = get_jwt_identity()
    
    if request.method == 'GET':
        keys = SSHKey.query.filter_by(user_id=user_id).all()
        return jsonify([key.to_dict() for key in keys]), 200
    
    if request.method == 'POST':
        data = request.get_json()
        
        if not data or 'name' not in data or 'host' not in data or 'username' not in data:
            return jsonify({'msg': '缺少必要字段'}), 400
        
        auth_type = data.get('auth_type', 'password')
        
        if auth_type == 'password' and 'password' not in data:
            return jsonify({'msg': '密码不能为空'}), 400
        
        if auth_type == 'key' and 'private_key' not in data:
            return jsonify({'msg': '私钥不能为空'}), 400
        
        key = SSHKey(
            user_id=user_id,
            name=data['name'],
            host=data['host'],
            port=data.get('port', 22),
            username=data['username'],
            auth_type=auth_type,
            password=data.get('password'),
            private_key=data.get('private_key'),
            passphrase=data.get('passphrase')
        )
        db.session.add(key)
        db.session.commit()
        
        return jsonify({'msg': '密钥保存成功', 'id': key.id}), 201

@app.route('/api/ssh-keys/<int:key_id>', methods=['GET', 'PUT', 'DELETE'])
@jwt_required()
def manage_ssh_key(key_id):
    user_id = get_jwt_identity()
    
    key = SSHKey.query.filter_by(id=key_id, user_id=user_id).first()
    
    if not key:
        return jsonify({'msg': '密钥不存在'}), 404
    
    if request.method == 'GET':
        return jsonify(key.to_dict()), 200
    
    if request.method == 'PUT':
        data = request.get_json()
        
        if 'name' in data:
            key.name = data['name']
        if 'host' in data:
            key.host = data['host']
        if 'port' in data:
            key.port = data['port']
        if 'username' in data:
            key.username = data['username']
        if 'auth_type' in data:
            key.auth_type = data['auth_type']
        if 'password' in data:
            key.password = data['password']
        if 'private_key' in data:
            key.private_key = data['private_key']
        if 'passphrase' in data:
            key.passphrase = data['passphrase']
        
        db.session.commit()
        return jsonify({'msg': '密钥更新成功'}), 200
    
    if request.method == 'DELETE':
        db.session.delete(key)
        db.session.commit()
        return jsonify({'msg': '密钥删除成功'}), 200

@app.route('/api/ssh-keys/<int:key_id>/connect', methods=['POST'])
@jwt_required()
def connect_with_key(key_id):
    user_id = get_jwt_identity()
    
    key = SSHKey.query.filter_by(id=key_id, user_id=user_id).first()
    
    if not key:
        return jsonify({'msg': '密钥不存在'}), 404
    
    return jsonify({
        'host': key.host,
        'port': key.port,
        'username': key.username,
        'auth_type': key.auth_type,
        'password': key.password,
        'private_key': key.private_key,
        'passphrase': key.passphrase
    }), 200

@socketio.on('connect')
def handle_connect():
    sid = request.sid
    ssh_sessions[sid] = {
        'client': None,
        'user_id': None
    }

@socketio.on('authenticate')
def handle_authenticate(data):
    sid = request.sid
    token = data.get('token')
    
    if not token:
        emit('auth_error', {'msg': '未提供token'})
        return
    
    try:
        decoded = decode_token(token)
        user_id = decoded['sub']
        ssh_sessions[sid]['user_id'] = user_id
        emit('auth_success', {'msg': '认证成功'})
    except Exception as e:
        emit('auth_error', {'msg': f'Token无效: {str(e)}'})

@socketio.on('ssh_connect')
def handle_ssh_connect(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session:
        emit('ssh_error', {'msg': '会话不存在'})
        return
    
    host = data.get('host')
    port = data.get('port', 22)
    username = data.get('username')
    password = data.get('password')
    private_key = data.get('private_key')
    passphrase = data.get('passphrase')
    
    if not all([host, username]):
        emit('ssh_error', {'msg': '缺少必要连接信息'})
        return
    
    if session['client']:
        session['client'].close()
    
    ssh_client = SSHClient(sid)
    success, message = ssh_client.connect(
        host=host,
        port=port,
        username=username,
        password=password,
        private_key=private_key,
        passphrase=passphrase
    )
    
    if success:
        session['client'] = ssh_client
        emit('ssh_connected', {'msg': message})
    else:
        emit('ssh_error', {'msg': message})

@socketio.on('ssh_input')
def handle_ssh_input(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        emit('ssh_error', {'msg': '未连接SSH'})
        return
    
    data_str = data.get('data')
    if data_str is not None:
        session['client'].send_data(data_str)

@socketio.on('ssh_resize')
def handle_ssh_resize(data):
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if not session or not session['client']:
        return
    
    width = data.get('width', 120)
    height = data.get('height', 40)
    session['client'].resize(width, height)

@socketio.on('ssh_disconnect')
def handle_ssh_disconnect():
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if session and session['client']:
        session['client'].close()
        session['client'] = None
        emit('ssh_disconnected', {'msg': '已断开连接'})

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    session = ssh_sessions.get(sid)
    
    if session and session['client']:
        session['client'].close()
    
    if sid in ssh_sessions:
        del ssh_sessions[sid]

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
