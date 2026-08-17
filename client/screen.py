"""
Screen Capture - Using PIL with Toplevel (Thread-Safe)
"""

import socket
import pickle
import struct
import threading
import time
from PIL import ImageGrab
import io
import tkinter as tk
from PIL import Image, ImageTk

class ScreenStreamer:
    def __init__(self):
        self.is_streaming = False
        self.is_viewing = False
        self.conn = None
        self.view_window = None
        self.view_label = None
        self.image_cache = []
        self.root = None  # Will be set by GUI
    
    def set_main_root(self, root):
        """Set main Tk root from GUI"""
        self.root = root
    
    def start_streaming(self, port=5001):
        self.is_streaming = True
        threading.Thread(target=self._stream_loop, args=(port,), daemon=True).start()
        print("📤 Streaming started")
    
    def stop_streaming(self):
        self.is_streaming = False
        if self.conn:
            try:
                self.conn.close()
            except:
                pass
        print("⏹ Streaming stopped")
    
    def _stream_loop(self, port):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('0.0.0.0', port))
        server.listen(5)
        server.settimeout(1.0)
        
        print(f"📤 Screen streaming on port {port}")
        
        while self.is_streaming:
            try:
                self.conn, addr = server.accept()
                print(f"👤 Viewer connected: {addr}")
                self._send_screen(self.conn)
            except socket.timeout:
                continue
            except Exception as e:
                print(f"❌ Stream error: {e}")
                break
        
        server.close()
    
    def _send_screen(self, conn):
        try:
            while self.is_streaming:
                try:
                    img = ImageGrab.grab()
                    
                    if img.mode != 'RGB':
                        img = img.convert('RGB')
                    
                    img_byte_arr = io.BytesIO()
                    img.save(img_byte_arr, format='JPEG', quality=60, optimize=True)
                    data = img_byte_arr.getvalue()
                    
                    if len(data) == 0:
                        continue
                    
                    conn.sendall(struct.pack("Q", len(data)) + data)
                    time.sleep(0.05)
                    
                except Exception as e:
                    print(f"❌ Capture error: {e}")
                    time.sleep(0.1)
                    continue
                
        except (BrokenPipeError, ConnectionResetError):
            print("👤 Viewer disconnected")
        except Exception as e:
            print(f"❌ Send error: {e}")
        finally:
            try:
                conn.close()
            except:
                pass
    
    # ========== VIEW SCREEN - MAIN THREAD VERSION ==========
    
    def view_screen(self, target_ip, port=5001):
        """Start viewing - creates window in main thread"""
        if self.root is None:
            print("❌ Main root not set!")
            return False
        
        self.is_viewing = True
        self.target_ip = target_ip
        self.view_port = port
        
        # Create window in main thread
        self.root.after(0, self._create_view_window)
        
        # Start receiving in background thread
        threading.Thread(target=self._receive_loop, daemon=True).start()
        
        return True
    
    def _create_view_window(self):
        """Create Toplevel window in main thread"""
        if self.view_window is not None:
            try:
                self.view_window.destroy()
            except:
                pass
        
        self.view_window = tk.Toplevel(self.root)
        self.view_window.title(f"Remote Screen - {self.target_ip}")
        self.view_window.geometry("1024x768")
        self.view_window.configure(bg='black')
        
        # Label to display image
        self.view_label = tk.Label(self.view_window, bg='black')
        self.view_label.pack(fill=tk.BOTH, expand=True)
        
        # Key binding
        def on_key(event):
            if event.char == 'q':
                self.is_viewing = False
                self.view_window.destroy()
                self.view_window = None
        
        self.view_window.bind('<Key>', on_key)
        self.view_window.focus_set()
        
        # Handle window close
        def on_close():
            self.is_viewing = False
            self.view_window.destroy()
            self.view_window = None
        
        self.view_window.protocol("WM_DELETE_WINDOW", on_close)
        
        print("📺 View window created")
    
    def _receive_loop(self):
        """Background thread - receives frames"""
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(10)
            sock.connect((self.target_ip, self.view_port))
            print(f"📺 Connected to {self.target_ip}")
            
            data = b""
            payload_size = struct.calcsize("Q")
            frame_count = 0
            
            while self.is_viewing:
                try:
                    # Read message size
                    while len(data) < payload_size:
                        packet = sock.recv(4096)
                        if not packet:
                            raise Exception("Disconnected")
                        data += packet
                    
                    packed_size = data[:payload_size]
                    data = data[payload_size:]
                    msg_size = struct.unpack("Q", packed_size)[0]
                    
                    # Read frame data
                    while len(data) < msg_size:
                        packet = sock.recv(4096)
                        if not packet:
                            raise Exception("Disconnected")
                        data += packet
                    
                    frame_data = data[:msg_size]
                    data = data[msg_size:]
                    
                    # Update display in main thread
                    if self.root:
                        self.root.after(0, self._update_frame, frame_data)
                    
                    frame_count += 1
                    if frame_count % 10 == 0:
                        print(f"📺 Received {frame_count} frames")
                    
                except socket.timeout:
                    continue
                except Exception as e:
                    print(f"❌ Receive error: {e}")
                    break
            
        except socket.timeout:
            print("❌ Connection timeout")
        except ConnectionRefusedError:
            print("❌ Connection refused - Is target sharing?")
        except Exception as e:
            print(f"❌ View error: {e}")
        finally:
            self.is_viewing = False
            if sock:
                try:
                    sock.close()
                except:
                    pass
            if self.view_window:
                self.root.after(0, self.view_window.destroy)
                self.view_window = None
    
    def _update_frame(self, frame_data):
        """Update frame in main thread"""
        try:
            if self.view_label is None or self.view_window is None:
                return
            
            img = Image.open(io.BytesIO(frame_data))
            
            # Get window size
            try:
                width = self.view_window.winfo_width()
                height = self.view_window.winfo_height()
            except:
                width = 800
                height = 600
            
            if width < 10:
                width = 800
            if height < 10:
                height = 600
            
            # Resize to fit
            img.thumbnail((width-20, height-20), Image.Resampling.LANCZOS)
            
            # Create PhotoImage
            photo = ImageTk.PhotoImage(img)
            
            # Store in cache (prevents garbage collection)
            self.image_cache.append(photo)
            if len(self.image_cache) > 5:
                self.image_cache.pop(0)
            
            # Update label
            self.view_label.config(image=photo)
            self.view_label.image = photo
            
        except Exception as e:
            print(f"Display error: {e}")
    
    def stop_viewing(self):
        """Stop viewing"""
        self.is_viewing = False
        if self.view_window:
            try:
                self.view_window.destroy()
            except:
                pass
            self.view_window = None
        print("⏹ Viewing stopped")