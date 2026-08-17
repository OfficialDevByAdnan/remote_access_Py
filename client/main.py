"""
Main Client - Thread Safe Version
"""

import sys
import os
# Add parent directory to path so 'shared' can be found
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
import socket
import threading
import uuid
import time
import requests
import socketio
from screen import ScreenStreamer
from gui import ClientGUI
from shared.config import SERVER_URL

class Client:
    def __init__(self):
        self.client_id = self.get_id()
        self.machine_name = socket.gethostname()
        self.token = None
        
        self.streamer = ScreenStreamer()
        
        # SocketIO with longer timeouts
        self.sio = socketio.Client(
            reconnection=True,
            reconnection_attempts=5,
            reconnection_delay=1,
            reconnection_delay_max=5
        )
        
        self.setup_events()
        self.gui = ClientGUI(self)
        self.connect_server()
        
        # Start heartbeat thread
        threading.Thread(target=self.heartbeat_loop, daemon=True).start()
    
    def get_id(self):
        id_file = "client_id.json"
        if os.path.exists(id_file):
            with open(id_file, 'r') as f:
                return json.load(f)['id']
        else:
            new_id = str(uuid.uuid4())[:8].upper()
            with open(id_file, 'w') as f:
                json.dump({'id': new_id}, f)
            return new_id
    
    def setup_events(self):
        @self.sio.event
        def connect():
            self.gui.log("✅ Connected to server")
            self.register()
        
        @self.sio.event
        def disconnect():
            self.gui.log("❌ Disconnected")
            self.gui.set_status("🔴 Offline", "red")
        
        @self.sio.event
        def registered(data):
            if data['status'] == 'ok':
                self.gui.log("✅ Registered")
                self.gui.set_status("🟢 Online", "green")
                self.refresh_clients()
            else:
                self.gui.log(f"❌ Registration failed")
        
        @self.sio.event
        def view_request(data):
            from_id = data['from']
            session_id = data['session_id']
            
            self.gui.log(f"📩 {from_id} wants to view your screen")
            
            if self.gui.show_message("View Request", 
                                    f"{from_id} wants to view your screen. Allow?", 
                                    "question"):
                self.sio.emit('view_accept', {
                    'session_id': session_id,
                    'target_id': self.client_id
                })
                self.gui.log(f"✅ Accepted {from_id}")
            else:
                self.sio.emit('view_reject', {'session_id': session_id})
                self.gui.log(f"❌ Rejected {from_id}")
        
        @self.sio.event
        def view_ready(data):
            target_ip = data['target_ip']
            session_id = data['session_id']
            
            self.gui.log(f"📺 Connecting to {target_ip}...")
            # 🔴 FIX: Direct call, background thread handle karega
            self.view_screen(target_ip, session_id)
        
        @self.sio.event
        def viewer_connected(data):
            requester = data['requester']
            self.gui.log(f"👤 {requester} is viewing your screen")
            if not self.streamer.is_streaming:
                self.start_hosting()
        
        @self.sio.event
        def view_rejected(data):
            self.gui.log("❌ Request rejected")
            self.gui.set_bar("Rejected")
        
        @self.sio.event
        def view_ended(data):
            self.gui.log("🔚 Session ended")
            self.streamer.stop_streaming()
            self.gui.set_bar("Session ended")
            self.gui.update_host_buttons(False)
            self.gui.update_view_buttons(True)
        
        @self.sio.event
        def clients_update(data):
            self.gui.update_clients(data['clients'])
        
        @self.sio.event
        def error(data):
            self.gui.log(f"❌ Error: {data.get('msg', 'Unknown')}")
        
        @self.sio.event
        def heartbeat_ack(data):
            pass
        
        @self.sio.event
        def session_ended(data):
            self.gui.log("🔚 Session ended by server")
            self.streamer.stop_streaming()
            self.gui.update_host_buttons(False)
            self.gui.update_view_buttons(True)
    
    def connect_server(self):
        try:
            self.sio.connect(SERVER_URL)
            self.gui.log(f"🔗 Connecting to {SERVER_URL}...")
        except Exception as e:
            self.gui.log(f"❌ Connection failed: {e}")
            self.gui.set_status("🔴 Offline", "red")
    
    def register(self):
        try:
            resp = requests.post(
                f"{SERVER_URL}/api/register",
                json={'id': self.client_id, 'name': self.machine_name}
            )
            data = resp.json()
            if data['status'] == 'success':
                self.token = data['token']
                self.sio.emit('register', {
                    'client_id': self.client_id,
                    'token': self.token
                })
        except Exception as e:
            self.gui.log(f"❌ Register error: {e}")
    
    def heartbeat_loop(self):
        """Send heartbeat every 15 seconds"""
        while True:
            time.sleep(15)
            if self.sio.connected:
                try:
                    self.sio.emit('heartbeat', {'client_id': self.client_id})
                except:
                    pass
    
    def request_view(self):
        target = self.gui.target_entry.get().strip().upper()
        if not target:
            self.gui.show_message("Error", "Enter target ID", "error")
            return
        
        if target == self.client_id:
            self.gui.show_message("Error", "Cannot view yourself", "error")
            return
        
        self.gui.log(f"📤 Requesting to view {target}...")
        self.sio.emit('view_request', {
            'requester': self.client_id,
            'target': target
        })
    
    def start_hosting(self):
        if not self.streamer.is_streaming:
            self.streamer.start_streaming(5001)
            self.gui.update_host_buttons(True)
            self.gui.log("📤 Screen sharing started")
    
    def stop_hosting(self):
        self.streamer.stop_streaming()
        self.gui.update_host_buttons(False)
        self.gui.log("⏹ Screen sharing stopped")
    
    # ========== FIXED: view_screen ==========
    def view_screen(self, target_ip, session_id):
        """Start viewing - streamer handles threading"""
        self.gui.update_view_buttons(False)
        self.gui.set_bar(f"Viewing {target_ip}...")
        
        # 🔴 FIX: streamer.view_screen now creates Toplevel in main thread
        success = self.streamer.view_screen(target_ip, 5001)
        
        self.gui.update_view_buttons(True)
        if success:
            self.gui.log("📺 View ended")
            self.gui.set_bar("View ended")
        else:
            self.gui.log("❌ View failed")
            self.gui.set_bar("View failed")
        
        self.sio.emit('end_view', {'session_id': session_id})
    
    def stop_viewing(self):
        """Stop viewing"""
        self.streamer.stop_viewing()
        self.gui.update_view_buttons(True)
        self.gui.log("⏹ Viewing stopped")
        self.gui.set_bar("Viewing stopped")
    
    def refresh_clients(self):
        try:
            resp = requests.get(f"{SERVER_URL}/api/clients")
            data = resp.json()
            self.gui.update_clients(data['clients'])
        except:
            pass
    
    def on_close(self):
        self.streamer.stop_streaming()
        self.streamer.stop_viewing()
        if self.sio.connected:
            self.sio.disconnect()
        self.gui.root.destroy()

if __name__ == '__main__':
    print("\n" + "="*50)
    print("💻 REMOTE ACCESS CLIENT")
    print("="*50)
    
    client = Client()
    client.gui.root.mainloop()