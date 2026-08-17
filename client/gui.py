"""
Simple GUI - Thread Safe Version
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import datetime
import queue

class ClientGUI:
    def __init__(self, client):
        self.client = client
        self.root = tk.Tk()
        self.root.title(f"Remote Access - {client.client_id}")
        self.root.geometry("600x550")
        self.root.resizable(False, False)
        
        # 🔴 FIX: Set main root in screen streamer
        self.client.streamer.set_main_root(self.root)
        
        # Thread-safe queue
        self.queue = []
        self.queue_lock = threading.Lock()
        
        self.setup_ui()
        self.start_queue_processor()
    
    def setup_ui(self):
        # Header
        tk.Label(self.root, text="🏢 Remote Access", 
                font=("Arial", 18, "bold"), fg="#2196F3").pack(pady=10)
        
        # ID
        frame_id = tk.Frame(self.root)
        frame_id.pack(pady=5)
        tk.Label(frame_id, text="Your ID:", font=("Arial", 12)).pack(side=tk.LEFT)
        tk.Label(frame_id, text=self.client.client_id, 
                font=("Arial", 14, "bold"), fg="red").pack(side=tk.LEFT, padx=10)
        
        # Status
        self.status_label = tk.Label(self.root, text="🟢 Online", 
                                     font=("Arial", 11), fg="green")
        self.status_label.pack(pady=5)
        
        ttk.Separator(self.root, orient='horizontal').pack(fill='x', pady=10)
        
        # View Section
        tk.Label(self.root, text="📺 View Other Computer", 
                font=("Arial", 13, "bold")).pack(pady=5)
        
        frame_view = tk.Frame(self.root)
        frame_view.pack(pady=5)
        
        tk.Label(frame_view, text="Target ID:").pack(side=tk.LEFT, padx=5)
        self.target_entry = tk.Entry(frame_view, width=15, font=("Arial", 12))
        self.target_entry.pack(side=tk.LEFT, padx=5)
        
        self.view_btn = tk.Button(frame_view, text="🔍 View", 
                                 command=self.client.request_view,
                                 bg="#4CAF50", fg="white", font=("Arial", 10, "bold"),
                                 padx=15, pady=5)
        self.view_btn.pack(side=tk.LEFT, padx=5)
        
        ttk.Separator(self.root, orient='horizontal').pack(fill='x', pady=10)
        
        # Host Section
        tk.Label(self.root, text="📤 Share Your Screen", 
                font=("Arial", 13, "bold")).pack(pady=5)
        
        frame_host = tk.Frame(self.root)
        frame_host.pack(pady=5)
        
        self.host_btn = tk.Button(frame_host, text="▶ Start Sharing", 
                                 command=self.client.start_hosting,
                                 bg="#2196F3", fg="white", font=("Arial", 10, "bold"),
                                 padx=15, pady=5)
        self.host_btn.pack(side=tk.LEFT, padx=5)
        
        self.stop_btn = tk.Button(frame_host, text="⏹ Stop", 
                                 command=self.client.stop_hosting,
                                 bg="#f44336", fg="white", font=("Arial", 10, "bold"),
                                 padx=15, pady=5)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        self.stop_btn.config(state=tk.DISABLED)
        
        ttk.Separator(self.root, orient='horizontal').pack(fill='x', pady=10)
        
        # Online Clients
        tk.Label(self.root, text="👥 Online Clients", 
                font=("Arial", 13, "bold")).pack(pady=5)
        
        self.clients_list = tk.Listbox(self.root, height=5, font=("Arial", 11))
        self.clients_list.pack(fill=tk.BOTH, padx=20, pady=5)
        
        btn_refresh = tk.Button(self.root, text="🔄 Refresh", 
                               command=self.client.refresh_clients,
                               bg="#FF9800", fg="white", font=("Arial", 10))
        btn_refresh.pack(pady=5)
        
        ttk.Separator(self.root, orient='horizontal').pack(fill='x', pady=10)
        
        # Log
        tk.Label(self.root, text="📋 Log", font=("Arial", 10, "bold")).pack(pady=5)
        self.log_text = scrolledtext.ScrolledText(self.root, height=5, font=("Arial", 9))
        self.log_text.pack(fill=tk.BOTH, padx=20, pady=5)
        
        # Status Bar
        self.status_bar = tk.Label(self.root, text="Ready", font=("Arial", 9), fg="gray")
        self.status_bar.pack(side=tk.BOTTOM, pady=5)
        
        # Events
        self.root.protocol("WM_DELETE_WINDOW", self.client.on_close)
        self.root.after(3000, self.auto_refresh)
    
    # ========== THREAD-SAFE METHODS ==========
    
    def start_queue_processor(self):
        self.process_queue()
    
    def process_queue(self):
        with self.queue_lock:
            while self.queue:
                func, args = self.queue.pop(0)
                try:
                    func(*args)
                except Exception as e:
                    print(f"Queue error: {e}")
        self.root.after(100, self.process_queue)
    
    def safe_call(self, func, *args):
        with self.queue_lock:
            self.queue.append((func, args))
    
    # ========== GUI UPDATE METHODS ==========
    
    def auto_refresh(self):
        self.client.refresh_clients()
        self.root.after(5000, self.auto_refresh)
    
    def log(self, msg):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self.safe_call(self._log_impl, f"[{timestamp}] {msg}\n")
    
    def _log_impl(self, msg):
        self.log_text.insert(tk.END, msg)
        self.log_text.see(tk.END)
    
    def set_status(self, text, color="green"):
        self.safe_call(self._set_status_impl, text, color)
    
    def _set_status_impl(self, text, color):
        self.status_label.config(text=text, fg=color)
    
    def set_bar(self, text):
        self.safe_call(self._set_bar_impl, text)
    
    def _set_bar_impl(self, text):
        self.status_bar.config(text=text)
    
    def update_clients(self, clients):
        self.safe_call(self._update_clients_impl, clients)
    
    def _update_clients_impl(self, clients):
        self.clients_list.delete(0, tk.END)
        for c in clients:
            if c['id'] != self.client.client_id:
                self.clients_list.insert(tk.END, f"{c['id']} - {c['name']}")
    
    # ========== BUTTON CONTROL METHODS ==========
    
    def update_host_buttons(self, is_hosting):
        """Update host buttons state"""
        self.safe_call(self._update_host_buttons_impl, is_hosting)
    
    def _update_host_buttons_impl(self, is_hosting):
        if is_hosting:
            self.host_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
        else:
            self.host_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
    
    def update_view_buttons(self, is_viewing):
        """Update view buttons state"""
        self.safe_call(self._update_view_buttons_impl, is_viewing)
    
    def _update_view_buttons_impl(self, is_viewing):
        if is_viewing:
            self.view_btn.config(state=tk.DISABLED)
        else:
            self.view_btn.config(state=tk.NORMAL)
    
    # ========== MESSAGE BOX ==========
    
    def show_message(self, title, msg, type="info"):
        """Thread-safe message box"""
        result_queue = queue.Queue()
        
        def _show():
            if type == "info":
                result = messagebox.showinfo(title, msg)
            elif type == "error":
                result = messagebox.showerror(title, msg)
            elif type == "question":
                result = messagebox.askyesno(title, msg)
            else:
                result = False
            result_queue.put(result)
        
        self.safe_call(_show)
        
        try:
            return result_queue.get(timeout=10)
        except:
            return False