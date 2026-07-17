import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import ImageGrab, Image, ImageDraw
import keyboard
import os
import json
from datetime import datetime
import time
import ctypes
import pystray
import threading
import sys

# --- SYSTEM DPI AWARENESS ---
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

USER32 = ctypes.windll.user32
SCREEN_WIDTH = USER32.GetSystemMetrics(0)
SCREEN_HEIGHT = USER32.GetSystemMetrics(1)

# --- CONFIGURATION DEFAULTS ---
CONFIG_FILENAME = "config_quickcapture.json"
DEFAULT_SETTINGS = {
    "save_path": os.path.join(os.path.expanduser("~"), "Pictures", "Captures"),
    "width": 400,
    "height": 400,
    "start_hotkey": "ctrl+alt+s",
    "cancel_hotkey": "space"
}

def sanitize_key_name(key_name: str) -> str:
    """Standardizes key names to prevent library mapping errors."""
    mapping = {
        "−": "-",
        "plus": "+",
        "minus": "-",
        "space": "space",
        "control": "ctrl",
        "alt graphique": "alt gr"
    }
    key_name = key_name.lower()
    for original, replacement in mapping.items():
        key_name = key_name.replace(original, replacement)
    return key_name.strip()

def load_settings() -> dict:
    """Loads configuration from JSON file or returns defaults."""
    settings = DEFAULT_SETTINGS.copy()
    if os.path.exists(CONFIG_FILENAME):
        try:
            with open(CONFIG_FILENAME, "r", encoding="utf-8") as file:
                settings.update(json.load(file))
        except Exception:
            pass
    return settings

def save_settings(new_settings: dict):
    """Persists configuration to the JSON file."""
    try:
        with open(CONFIG_FILENAME, "w", encoding="utf-8") as file:
            json.dump(new_settings, file, indent=4)
    except Exception as e:
        print(f"Failed to save settings: {e}")

# Global State
current_settings = load_settings()
is_capture_active = False

# --- UI FEEDBACK (TOASTS) ---
def show_toast(message: str, background_color: str):
    """Displays a non-blocking floating notification."""
    def create_notification():
        toast = tk.Tk()
        toast.overrideredirect(True)
        toast.attributes("-topmost", True, "-alpha", 0.9)
        toast.configure(bg=background_color)
        
        width, height = 280, 50
        x_pos = SCREEN_WIDTH - width - 20
        y_pos = 40
        toast.geometry(f"{width}x{height}+{x_pos}+{y_pos}")
        
        label = tk.Label(toast, text=message, fg="white", bg=background_color, 
                         font=("Segoe UI", 10, "bold"))
        label.pack(fill="both", expand=True)
        
        toast.after(2000, toast.destroy)
        toast.mainloop()

    threading.Thread(target=create_notification, daemon=True).start()

# --- CAPTURE OVERLAY COMPONENT ---
class CaptureOverlay:
    def __init__(self):
        self.width = current_settings["width"]
        self.height = current_settings["height"]
        self.is_fixed = False
        self.bounding_box = (0, 0, 0, 0)
        
        self.root = tk.Tk()
        self.root.attributes('-alpha', 0.30, '-fullscreen', True, "-topmost", True)
        self.root.config(cursor="none") 
        
        self.canvas = tk.Canvas(self.root, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        # UI Elements: Main Rectangle and Close Button
        self.rect_id = self.canvas.create_rectangle(0, 0, 0, 0, outline='cyan', width=4)
        self.close_btn_id = self.canvas.create_rectangle(0, 0, 0, 0, fill="#e74c3c", outline="white", width=2)
        self.close_txt_id = self.canvas.create_text(0, 0, text="✕", fill="white", font=("Arial", 11, "bold"))

        self._setup_key_interception()
        
        # Initial draw at mouse position
        x, y = self.root.winfo_pointerx(), self.root.winfo_pointery()
        self._update_ui_position(x, y)

        self.canvas.bind("<Motion>", lambda e: self._on_mouse_move(e.x, e.y))
        self.canvas.bind("<Button-1>", self._on_click)

    def _setup_key_interception(self):
        """Hijacks specific keys to allow resizing and control."""
        keyboard.add_hotkey('up', lambda: self._resize(0, 20), suppress=True)
        keyboard.add_hotkey('down', lambda: self._resize(0, -20), suppress=True)
        keyboard.add_hotkey('right', lambda: self._resize(20, 0), suppress=True)
        keyboard.add_hotkey('left', lambda: self._resize(-20, 0), suppress=True)
        keyboard.add_hotkey('space', self.abort_capture, suppress=True)
        keyboard.add_hotkey('enter', self.execute_save, suppress=True)
        keyboard.add_hotkey('esc', self.abort_capture, suppress=True)

    def _resize(self, delta_w, delta_h):
        if not self.is_fixed:
            self.width = max(50, self.width + delta_w)
            self.height = max(50, self.height + delta_h)
            x, y = self.root.winfo_pointerx(), self.root.winfo_pointery()
            self.root.after(0, lambda: self._update_ui_position(x, y))

    def _on_mouse_move(self, x, y):
        if not self.is_fixed:
            self._update_ui_position(x, y)

    def _update_ui_position(self, x, y):
        x1, y1 = x - (self.width // 2), y - (self.height // 2)
        x2, y2 = x1 + self.width, y1 + self.height
        
        self.canvas.coords(self.rect_id, x1, y1, x2, y2)
        self.canvas.coords(self.close_btn_id, x2-22, y1, x2, y1+22)
        self.canvas.coords(self.close_txt_id, x2-11, y1+11)
        self.bounding_box = (x1, y1, x2, y2)

    def _on_click(self, event):
        # Check if click is on close button
        try:
            bx1, by1, bx2, by2 = self.canvas.coords(self.close_btn_id)
            if bx1 <= event.x <= bx2 and by1 <= event.y <= by2:
                self.abort_capture()
                return
        except Exception: pass
        
        if not self.is_fixed:
            self.is_fixed = True
            self.canvas.itemconfig(self.rect_id, outline="#ff4757", width=5)
            self.root.config(cursor="arrow")

    def execute_save(self):
        self.root.after(0, self._perform_screen_grab)

    def _perform_screen_grab(self):
        self.root.withdraw()
        self.root.update()
        time.sleep(0.12)
        try:
            image = ImageGrab.grab(bbox=self.bounding_box, all_screens=True)
            if not os.path.exists(current_settings["save_path"]):
                os.makedirs(current_settings["save_path"])
            
            timestamp = datetime.now().strftime('%y%m%d_%H%M%S')
            filename = f"capture_{timestamp}.png"
            full_path = os.path.join(current_settings["save_path"], filename)
            
            image.save(full_path)
            
            # Persist the used dimensions
            current_settings["width"], current_settings["height"] = self.width, self.height
            save_settings(current_settings)
            
            show_toast(f"✔ Saved", "#2ecc71")
        except Exception:
            show_toast("⊗Save Error", "#e74c3c")
        self.close_window()

    def abort_capture(self):
        show_toast("⚠ Capture Cancelled", "#e67e22")
        self.close_window()

    def close_window(self):
        keyboard.unhook_all_hotkeys()
        self.root.after(0, self._cleanup_and_exit)

    def _cleanup_and_exit(self):
        global is_capture_active
        self.root.quit()
        self.root.destroy()
        is_capture_active = False
        keyboard.add_hotkey(current_settings["start_hotkey"], start_capture_process)

# --- SETTINGS GUI ---
def open_settings_window():
    def build_gui():
        window = tk.Tk()
        window.title("QuickCapture Settings")
        window.geometry("400x320")
        window.configure(bg="white")
        window.attributes("-topmost", True)
        
        tk.Label(window, text="QuickCapture Storage", font=("Segoe UI", 12, "bold"), bg="white").pack(pady=20)
        tk.Label(window, text="Destination Path:", bg="white", fg="#888").pack()
        
        path_label = tk.Label(window, text=current_settings["save_path"], bg="white", 
                             fg="#007bff", wraplength=350, font=("Segoe UI", 9))
        path_label.pack(pady=15)
        
        def pick_directory():
            new_path = filedialog.askdirectory(parent=window)
            if new_path:
                current_settings["save_path"] = new_path.replace("/", "\\")
                path_label.config(text=current_settings["save_path"])
        
        tk.Button(window, text="📁 Browse Folder", command=pick_directory, relief="flat", bg="#f0f0f0", padx=10).pack()
        
        def save_and_close():
            save_settings(current_settings)
            window.destroy()
            
        tk.Button(window, text="APPLY", command=save_and_close, bg="#333", fg="white", 
                  width=20, height=2, relief="flat").pack(pady=30)
        window.mainloop()

    threading.Thread(target=build_gui, daemon=True).start()

# --- MAIN CONTROL LOGIC ---
def start_capture_process():
    global is_capture_active
    if not is_capture_active:
        is_capture_active = True
        keyboard.unhook_all_hotkeys()
        threading.Thread(target=lambda: CaptureOverlay().root.mainloop(), daemon=True).start()

def shutdown_application(icon, item):
    keyboard.unhook_all()
    icon.stop()
    os._exit(0)

if __name__ == "__main__":
    # Register global activation hotkey
    keyboard.add_hotkey(current_settings["start_hotkey"], start_capture_process)
    
    # Generate simple tray icon
    icon_image = Image.new('RGB', (64, 64), (255, 255, 255))
    draw_tool = ImageDraw.Draw(icon_image)
    draw_tool.rectangle((12, 12, 52, 52), outline="#333", width=8)
    
    # Initialize System Tray
    tray_menu = pystray.Menu(
        pystray.MenuItem("New Capture (CTRL+ALT+S)", start_capture_process),
        pystray.MenuItem("Settings", open_settings_window),
        pystray.MenuItem("Exit", shutdown_application)
    )
    
    tray_icon = pystray.Icon("QuickCapture", icon=icon_image, title="QuickCapture Tool", menu=tray_menu)
    tray_icon.run()