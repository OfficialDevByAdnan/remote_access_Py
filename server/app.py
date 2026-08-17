"""
Main Server
"""

from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS
import threading
import time
import uuid
from database import db
from config import config

app = Flask(__name__)
app.config['SECRET_KEY'] = config.SECRET_KEY
CORS(app)
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="threading"
)

# Active clients
active_sockets = {}
pending_requests = {}

# ============ ROUTES ============

@app.route('/')
def home():
    return f"""
    <h2>🚀 Remote Access Server</h2>
    <p>Status: Running</p>
    <p>Active Clients: {len(db.get_online_clients())}</p>
    """

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    client_id = data.get('id')
    name = data.get('name', 'Unknown')
    ip = request.remote_addr
    
    token = db.register_client(client_id, name, ip)
    return jsonify({'status': 'success', 'token': token})

@app.route('/api/clients')
def get_clients():
    return jsonify({'clients': db.get_online_clients()})

@app.route('/api/check/<client_id>')
def check_client(client_id):
    online = db.is_client_online(client_id)
    client = db.get_client(client_id)
    return jsonify({'online': online, 'info': client})

# ============ WEBSOCKETS ============

@socketio.on('connect')
def on_connect():
    print(f"🔗 Connected: {request.sid}")

@socketio.on('disconnect')
def on_disconnect():
    for cid, sid in list(active_sockets.items()):
        if sid == request.sid:
            del active_sockets[cid]
            db.update_status(cid, 'offline')
            print(f"❌ {cid} disconnected")
            break

@socketio.on('register')
def on_register(data):
    client_id = data.get('client_id')
    token = data.get('token')
    
    client = db.get_client(client_id)
    if client and client['token'] == token:
        active_sockets[client_id] = request.sid
        db.update_status(client_id, 'online')
        emit('registered', {'status': 'ok'})
        print(f"✅ {client_id} registered")
    else:
        emit('registered', {'status': 'error', 'msg': 'Invalid token'})

@socketio.on('view_request')
def on_view_request(data):
    requester = data.get('requester')
    target = data.get('target')
    
    print(f"📺 {requester} wants to view {target}")
    
    if target not in active_sockets:
        emit('error', {'msg': 'Target offline'}, room=request.sid)
        return
    
    session_id = str(uuid.uuid4())[:8]
    db.create_session(session_id, requester, target)
    
    emit('view_request', {
        'from': requester,
        'session_id': session_id
    }, room=active_sockets[target])
    
    emit('request_sent', {'session_id': session_id}, room=request.sid)
    
    pending_requests[session_id] = {
        'requester': requester,
        'target': target
    }

@socketio.on('view_accept')
def on_view_accept(data):
    session_id = data.get('session_id')
    target = data.get('target_id')
    
    if session_id not in pending_requests:
        return
    
    session = pending_requests[session_id]
    requester = session['requester']
    
    db.update_session(session_id, 'active')
    
    target_client = db.get_client(target)
    
    emit('view_ready', {
        'target_ip': target_client['ip'],
        'session_id': session_id
    }, room=active_sockets[requester])
    
    emit('viewer_connected', {
        'requester': requester
    }, room=active_sockets[target])

@socketio.on('view_reject')
def on_view_reject(data):
    session_id = data.get('session_id')
    
    if session_id in pending_requests:
        session = pending_requests[session_id]
        requester = session['requester']
        
        db.update_session(session_id, 'rejected')
        
        if requester in active_sockets:
            emit('view_rejected', room=active_sockets[requester])
        
        del pending_requests[session_id]

@socketio.on('end_view')
def on_end_view(data):
    session_id = data.get('session_id')
    
    if session_id in pending_requests:
        session = pending_requests[session_id]
        db.update_session(session_id, 'ended')
        
        for cid in [session['requester'], session['target']]:
            if cid in active_sockets:
                emit('view_ended', room=active_sockets[cid])
        
        del pending_requests[session_id]

@socketio.on('heartbeat')
def on_heartbeat(data):
    client_id = data.get('client_id')
    if client_id in active_sockets:
        db.update_status(client_id, 'online')
        emit('heartbeat_ack', {'status': 'ok'}, room=request.sid)

# ============ CLEANUP ============

def cleanup_thread():
    while True:
        time.sleep(60)
        try:
            db.cleanup_inactive()
        except:
            pass

# ============ START ============

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 REMOTE ACCESS SERVER")
    print("="*50)
    print(f"Server: {config.SERVER_IP}:{config.SERVER_PORT}")
    print("="*50 + "\n")
    
    threading.Thread(target=cleanup_thread, daemon=True).start()
    socketio.run(app, host='0.0.0.0', port=config.SERVER_PORT, debug=True)