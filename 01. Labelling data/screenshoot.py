import keyboard
from PIL import ImageGrab, Image
import os
from datetime import datetime
import tkinter as tk
import time
import json
import ctypes
import random

# ==========================================
#  FIX DE ESCALADO (DPI AWARE)
# ==========================================
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    try: ctypes.windll.user32.SetProcessDPIAware()
    except: pass

# ==========================================
#  CONFIGURACION Y CONSTANTES
# ==========================================

IMG_FOLDER = "capturas_yolo"
LABEL_FOLDER = "coordenadas_yolo"
TRAYS_CONFIG_FILE = "labelling_config.json"
COORD_CONFIG_FILE = "coordinates_config.json"

FIXED_LEFT = 1010
FIXED_TOP = 244
MAX_SHAKE = 31
SCREEN_BOX_SIZE = 400

MANUAL_TRAYS = [
    [17, 96, 54, 158], [60, 95, 100, 159], [104, 91, 135, 158], 
    [139, 90, 173, 123], [138, 126, 171, 158], [176, 89, 211, 112], 
    [175, 113, 209, 134], [174, 134, 206, 158], [254, 90, 311, 160]
]

OUTPUT_SIZE = 640

CLASS_MAP = {
    0: "tomato",
    1: "lettuce",
    2: "onion",
    3: "pickles",
    4: "pepper",
    5: "bacon",
    6: "ketchup",
    7: "mayo",
    8: "jalapeno"
}

HOTKEY_CLEAN = "1"
HOTKEY_OBSTRUCTED = "2"
HOTKEY_ADJUST = "alt+2"
HOTKEY_UNDO = "5"
HOTKEY_EXIT = "alt+esc"
MOVE_STEP = 2

overlay_window = None
overlay_canvas = None
is_adjust_mode = False
wasd_hooks = []

count_clean = 0
count_obstructed = 0
last_capture_info = None

hud_window = None
hud_label = None

# --- VARIABLES PARA MODO OBSTRUCCION ---
tray_states = [True] * 9
is_obstructed_setup = False
guide_window = None
obstruct_hooks = []

def load_main_config():
    global FIXED_LEFT, FIXED_TOP, MAX_SHAKE, SCREEN_BOX_SIZE
    if os.path.exists(COORD_CONFIG_FILE):
        try:
            with open(COORD_CONFIG_FILE, 'r') as f:
                data = json.load(f)
                FIXED_LEFT = data.get("FIXED_LEFT", FIXED_LEFT)
                FIXED_TOP = data.get("FIXED_TOP", FIXED_TOP)
                MAX_SHAKE = data.get("MAX_SHAKE", MAX_SHAKE)
                SCREEN_BOX_SIZE = data.get("SCREEN_BOX_SIZE", SCREEN_BOX_SIZE)
            print(f"-> Configuracion cargada: {COORD_CONFIG_FILE}")
        except Exception as e:
            print(f"Error leyendo {COORD_CONFIG_FILE}: {e}")
    else:
        print("-> Usando configuracion por defecto (No se encontro JSON)")

def save_main_config():
    data = {
        "FIXED_LEFT": FIXED_LEFT,
        "FIXED_TOP": FIXED_TOP,
        "MAX_SHAKE": MAX_SHAKE,
        "SCREEN_BOX_SIZE": SCREEN_BOX_SIZE
    }
    try:
        with open(COORD_CONFIG_FILE, 'w') as f:
            json.dump(data, f, indent=4)
        print(f"-> Configuracion guardada en {COORD_CONFIG_FILE}")
    except Exception as e:
        print(f"Error guardando config: {e}")

def get_trays_data():
    if os.path.exists(TRAYS_CONFIG_FILE):
        try:
            with open(TRAYS_CONFIG_FILE, 'r') as f:
                return json.load(f), True
        except: pass
    return MANUAL_TRAYS, False

def count_existing_images():
    global count_clean, count_obstructed
    count_clean = 0
    count_obstructed = 0
    if not os.path.exists(IMG_FOLDER): return
    for fname in os.listdir(IMG_FOLDER):
        if not fname.lower().endswith(('.png', '.jpg', '.jpeg')): continue
        if '_obstr_' in fname: count_obstructed += 1
        elif '_clean_' in fname: count_clean += 1
        else: count_clean += 1
    print(f"-> Imagenes existentes: {count_clean} clean, {count_obstructed} obstructed")

def setup_overlay(window):
    global overlay_canvas
    window.overrideredirect(True)
    window.wm_attributes("-topmost", True)
    window.wm_attributes("-alpha", 0.5)
    window.geometry(f"{SCREEN_BOX_SIZE}x{SCREEN_BOX_SIZE}+{FIXED_LEFT}+{FIXED_TOP}")
    
    overlay_canvas = tk.Canvas(window, width=SCREEN_BOX_SIZE, height=SCREEN_BOX_SIZE, 
                               bg="cyan", highlightthickness=3, highlightbackground="cyan")
    overlay_canvas.pack(fill="both", expand=True)
    
    safe = MAX_SHAKE
    overlay_canvas.create_rectangle(safe, safe, SCREEN_BOX_SIZE-safe, SCREEN_BOX_SIZE-safe, 
                                    outline="yellow", dash=(4,4), tags="safe_zone")
    draw_green_boxes(0, 0)
    window.withdraw()

def setup_hud(parent):
    global hud_window, hud_label
    hud_window = tk.Toplevel(parent)
    hud_window.overrideredirect(True)
    hud_window.wm_attributes("-topmost", True)
    hud_window.wm_attributes("-alpha", 0.85)
    hud_window.config(bg="#1a1a2e")
    hud_x = FIXED_LEFT
    hud_y = max(0, FIXED_TOP - 75)
    hud_window.geometry(f"320x65+{hud_x}+{hud_y}")
    
    hud_label = tk.Label(hud_window, text="", font=("Consolas", 10), fg="#00FF00", 
                         bg="#1a1a2e", justify="left", anchor="w")
    hud_label.pack(fill="both", expand=True, padx=6, pady=4)
    update_hud()

def update_hud():
    if hud_label is None: return
    total = count_clean + count_obstructed
    pct_clean = (count_clean / total) * 100 if total > 0 else 0
    pct_obstr = (count_obstructed / total) * 100 if total > 0 else 0
    
    bar_len = 20
    filled = int(bar_len * pct_clean / 100) if total > 0 else 0
    bar = '#' * filled + '-' * (bar_len - filled)
    
    if total < 10: status = "[...]"
    elif 5 <= pct_obstr <= 20: status = "[OK]"
    else: status = "[WARN]"
    
    text = (
        f"CLEAN: {count_clean:>4} ({pct_clean:4.1f}%)  |  TOTAL: {total}\n"
        f"OBSTR: {count_obstructed:>4} ({pct_obstr:4.1f}%)  |  {status} Ratio\n"
        f"[{bar}]"
    )
    hud_label.config(text=text)
    hud_window.geometry(f"320x65+{FIXED_LEFT}+{max(0, FIXED_TOP - 75)}")

def draw_green_boxes(offset_x, offset_y):
    overlay_canvas.delete("all_boxes")
    trays, from_json = get_trays_data()
    scale_factor = 1.0 if from_json else (SCREEN_BOX_SIZE / 320.0)

    for i, entry in enumerate(trays):
        x1, y1, x2, y2 = entry[0], entry[1], entry[2], entry[3]
        sx1, sy1 = int(x1 * scale_factor), int(y1 * scale_factor)
        sx2, sy2 = int(x2 * scale_factor), int(y2 * scale_factor)
        
        draw_x1 = sx1 - offset_x
        draw_y1 = sy1 - offset_y
        draw_x2 = sx2 - offset_x
        draw_y2 = sy2 - offset_y
        
        is_active = tray_states[i] if i < len(tray_states) else True
        color = "#00FF00" if is_active else "#FF0000"
        dash = () if is_active else (4, 4)
        
        overlay_canvas.create_rectangle(draw_x1, draw_y1, draw_x2, draw_y2, 
                                        outline=color, width=2, dash=dash, tags="all_boxes")

def refresh_position(x, y):
    if overlay_window:
        overlay_window.geometry(f"{SCREEN_BOX_SIZE}x{SCREEN_BOX_SIZE}+{x}+{y}")

def move_center(dx, dy):
    global FIXED_LEFT, FIXED_TOP
    FIXED_LEFT += dx
    FIXED_TOP += dy
    refresh_position(FIXED_LEFT, FIXED_TOP)

def hook_wasd():
    wasd_hooks.append(keyboard.add_hotkey('w', lambda: move_center(0, -MOVE_STEP), suppress=True))
    wasd_hooks.append(keyboard.add_hotkey('s', lambda: move_center(0, MOVE_STEP), suppress=True))
    wasd_hooks.append(keyboard.add_hotkey('a', lambda: move_center(-MOVE_STEP, 0), suppress=True))
    wasd_hooks.append(keyboard.add_hotkey('d', lambda: move_center(MOVE_STEP, 0), suppress=True))

def unhook_wasd():
    global wasd_hooks
    for h in wasd_hooks:
        try: keyboard.remove_hotkey(h)
        except: pass
    wasd_hooks = []

def toggle_adjust_mode():
    global is_adjust_mode
    if is_obstructed_setup: return 
    is_adjust_mode = not is_adjust_mode
    if is_adjust_mode:
        print("--- MODO AJUSTE (WASD) ---")
        refresh_position(FIXED_LEFT, FIXED_TOP)
        draw_green_boxes(0, 0)
        overlay_window.deiconify()
        overlay_canvas.config(bg="yellow", highlightbackground="yellow")
        hook_wasd()
    else:
        print("--- CENTRO FIJADO Y GUARDADO ---")
        save_main_config()
        overlay_window.withdraw()
        unhook_wasd()

def generate_yolo_txt(filename_base, trays, from_json, shift_x, shift_y):
    path = os.path.join(LABEL_FOLDER, filename_base + ".txt")
    base_w, base_h = float(SCREEN_BOX_SIZE), float(SCREEN_BOX_SIZE)
    scale_factor = 1.0 if from_json else (SCREEN_BOX_SIZE / 320.0)
    
    with open(path, 'w') as f:
        for i, entry in enumerate(trays):
            if i < len(tray_states) and not tray_states[i]:
                continue

            if len(entry) >= 5:
                x1, y1, x2, y2, class_id = entry[0], entry[1], entry[2], entry[3], entry[4]
            else:
                x1, y1, x2, y2 = entry[0], entry[1], entry[2], entry[3]
                class_id = 0
            
            sx1, sy1 = x1 * scale_factor, y1 * scale_factor
            sx2, sy2 = x2 * scale_factor, y2 * scale_factor
            
            final_x1 = max(0, sx1 - shift_x)
            final_y1 = max(0, sy1 - shift_y)
            final_x2 = min(base_w, sx2 - shift_x)
            final_y2 = min(base_h, sy2 - shift_y)
            
            if final_x2 <= final_x1 or final_y2 <= final_y1: continue 

            w, h = final_x2 - final_x1, final_y2 - final_y1
            cx, cy = final_x1 + (w / 2), final_y1 + (h / 2)
            f.write(f"{class_id} {cx/base_w:.6f} {cy/base_h:.6f} {w/base_w:.6f} {h/base_h:.6f}\n")

def print_counter_status():
    total = count_clean + count_obstructed
    pct_clean = (count_clean / total) * 100 if total > 0 else 0
    pct_obstr = (count_obstructed / total) * 100 if total > 0 else 0
    
    bar_len = 30
    filled = int(bar_len * pct_clean / 100) if total > 0 else 0
    bar = '#' * filled + '-' * (bar_len - filled)
    
    print("\n  +-------------------------------------------+")
    print(f"  |  CLEAN: {count_clean:>4}  ({pct_clean:5.1f}%)                  |")
    print(f"  |  OBSTR: {count_obstructed:>4}  ({pct_obstr:5.1f}%)  | Total: {total:<4} |")
    print(f"  |  [{bar}]  |")
    print("  +-------------------------------------------+")
    
    if total >= 10 and pct_obstr > 20:
        print(f"  [WARN] Muchas obstruidas ({pct_obstr:.0f}%). Rec: 10-15%.")
    elif total >= 10 and pct_obstr < 5:
        print(f"  [WARN] Pocas obstruidas ({pct_obstr:.0f}%). Rec: 10-15%.")

def show_guide():
    global guide_window
    if guide_window is None:
        guide_window = tk.Toplevel(overlay_window)
        guide_window.overrideredirect(True)
        guide_window.wm_attributes("-topmost", True)
        guide_window.wm_attributes("-alpha", 0.9)
        guide_window.config(bg="#1a1a2e")
        
        lbl = tk.Label(guide_window, text="MODO OBSTRUCCION\n(Activar/Desactivar):", 
                       font=("Consolas", 10, "bold"), fg="#ff3333", bg="#1a1a2e")
        lbl.pack(pady=5)
        
        guide_text = (
            "[Q] Tomate\n"
            "[W] Lechuga\n"
            "[E] Cebolla\n"
            "[R] Pickles\n"
            "[T] Pepper\n"
            "[Y] Bacon\n"
            "[U] Ketchup\n"
            "[I] Mayo\n"
            "[O] Jalapeno\n\n"
            "[ENTER] Guardar\n"
            "[ESC] Cancelar"
        )
        tk.Label(guide_window, text=guide_text, font=("Consolas", 10), fg="white", bg="#1a1a2e", justify="left").pack(padx=10, pady=5)
    
    sw = overlay_window.winfo_screenwidth()
    gx = FIXED_LEFT + SCREEN_BOX_SIZE + 15
    if gx + 200 > sw:  
        gx = max(0, FIXED_LEFT - 215)
    gy = FIXED_TOP
    guide_window.geometry(f"190x270+{gx}+{gy}")
    guide_window.deiconify()

def hide_guide():
    if guide_window:
        guide_window.withdraw()

def toggle_tray(idx):
    global tray_states
    if is_obstructed_setup and idx < len(tray_states):
        tray_states[idx] = not tray_states[idx]
        draw_green_boxes(0, 0)

def enter_obstructed_mode():
    global is_obstructed_setup, tray_states, obstruct_hooks
    if is_adjust_mode or is_obstructed_setup: return
    
    is_obstructed_setup = True
    tray_states = [True] * 9  
    
    show_guide()
    draw_green_boxes(0, 0)
    overlay_canvas.config(bg="red", highlightbackground="red")
    overlay_window.deiconify()
    print(">>> MODO OBSTRUCCION INICIADO. Apaga las bandejas y presiona ENTER.")

    keys = ['q', 'w', 'e', 'r', 't', 'y', 'u', 'i', 'o']
    for idx, key in enumerate(keys):
        obstruct_hooks.append(keyboard.add_hotkey(key, lambda i=idx: toggle_tray(i), suppress=True))
        
    obstruct_hooks.append(keyboard.add_hotkey('enter', confirm_obstructed_capture, suppress=True))
    obstruct_hooks.append(keyboard.add_hotkey('esc', cancel_obstructed_mode, suppress=True))

def remove_obstruct_hooks():
    global obstruct_hooks
    for h in obstruct_hooks:
        try: keyboard.remove_hotkey(h)
        except: pass
    obstruct_hooks = []

def cancel_obstructed_mode():
    global is_obstructed_setup, tray_states
    is_obstructed_setup = False
    tray_states = [True] * 9
    hide_guide()
    overlay_window.withdraw()
    remove_obstruct_hooks()
    print(">>> Captura obstruida terminada / cancelada.")

def confirm_obstructed_capture():
    if not is_obstructed_setup: return
    take_capture("obstructed")
    cancel_obstructed_mode()

def delete_last_capture():
    global last_capture_info, count_clean, count_obstructed
    if last_capture_info is None:
        print("[INFO] No hay capturas recientes para borrar en esta sesion.")
        return
    
    img_path, txt_path, mode = last_capture_info
    deleted = False
    
    if os.path.exists(img_path):
        os.remove(img_path)
        deleted = True
    if os.path.exists(txt_path):
        os.remove(txt_path)
        deleted = True
        
    if deleted:
        print(f"[UNDO] Se borro la ultima captura: {os.path.basename(img_path)}")
        if mode == "clean":
            count_clean = max(0, count_clean - 1)
        else:
            count_obstructed = max(0, count_obstructed - 1)
        print_counter_status()
        update_hud()
    else:
        print("[INFO] Los archivos de la ultima captura ya no existen.")
        
    last_capture_info = None

def take_capture(mode="clean"):
    global count_clean, count_obstructed, tray_states
    if is_adjust_mode: return 
    
    if mode == "clean":
        tray_states = [True] * 9

    try:
        os.makedirs(IMG_FOLDER, exist_ok=True)
        os.makedirs(LABEL_FOLDER, exist_ok=True)
        
        # Eliminamos por completo la vibración/shake
        shift_x = 0
        shift_y = 0
        
        temp_left = FIXED_LEFT + shift_x
        temp_top = FIXED_TOP + shift_y
        
        refresh_position(temp_left, temp_top)
        draw_green_boxes(shift_x, shift_y)
        
        fb_color = "cyan" if mode == "clean" else "red"
        overlay_canvas.config(bg=fb_color, highlightbackground=fb_color)
        overlay_window.deiconify()
        overlay_window.update()
        time.sleep(0.15) 
        
        overlay_window.withdraw()
        time.sleep(0.1)
        
        bbox = (temp_left, temp_top, temp_left + SCREEN_BOX_SIZE, temp_top + SCREEN_BOX_SIZE)
        img = ImageGrab.grab(bbox=bbox, all_screens=True)
        img_resized = img.resize((OUTPUT_SIZE, OUTPUT_SIZE), Image.Resampling.LANCZOS)

        tag = "clean" if mode == "clean" else "obstr"
        timestamp = datetime.now().strftime("%d%m%y%H%M%S")
        filename_base = f"img_{timestamp}_{tag}_s{shift_x}_{shift_y}"
        
        img_path = os.path.join(IMG_FOLDER, filename_base + ".png")
        txt_path = os.path.join(LABEL_FOLDER, filename_base + ".txt")
        
        img_resized.save(img_path)
        
        trays, from_json = get_trays_data()
        generate_yolo_txt(filename_base, trays, from_json, shift_x, shift_y)
        
        global last_capture_info
        last_capture_info = (img_path, txt_path, mode)
        
        if mode == "clean":
            count_clean += 1
            print(f"[OK] Guardado: CLEAN -> {filename_base}")
        else:
            count_obstructed += 1
            print(f"[OBSTR] Guardado: OBSTRUCTED (Bandejas omitidas en txt) -> {filename_base}")
        
        print_counter_status()
        update_hud()

    except Exception as e:
        print(f"Error: {e}")
        overlay_window.withdraw()

def exit_program():
    save_main_config()
    unhook_wasd()
    remove_obstruct_hooks()
    keyboard.unhook_all()
    if hud_window:
        try: hud_window.destroy()
        except: pass
    if guide_window:
        try: guide_window.destroy()
        except: pass
    if overlay_window: overlay_window.destroy()

def main():
    global overlay_window
    load_main_config()
    
    print("--- CAPTURA YOLO ---")
    print(f"  [{HOTKEY_CLEAN}]  CAPTURA CLEAN    (9 bandejas validas)")
    print(f"  [{HOTKEY_OBSTRUCTED}]  MODO OBSTRUCCION (Apagar bandejas + ENTER)")
    print(f"  [{HOTKEY_ADJUST}]  AJUSTAR CENTRO   (WASD para mover)")
    print(f"  [{HOTKEY_UNDO}]  DESHACER         (Borrar ultima imagen y coord)")
    print(f"  [{HOTKEY_EXIT}]  SALIR")
    print("\n>>> Esperando input... <<<")
    
    count_existing_images()
    print_counter_status()
    
    try:
        overlay_window = tk.Tk()
        setup_overlay(overlay_window)
        setup_hud(overlay_window)

        keyboard.add_hotkey(HOTKEY_CLEAN, lambda: take_capture("clean"), suppress=True)
        keyboard.add_hotkey(HOTKEY_OBSTRUCTED, enter_obstructed_mode, suppress=True)
        keyboard.add_hotkey(HOTKEY_ADJUST, toggle_adjust_mode, suppress=True)
        keyboard.add_hotkey(HOTKEY_UNDO, delete_last_capture, suppress=True)
        keyboard.add_hotkey(HOTKEY_EXIT, exit_program, suppress=True)

        overlay_window.mainloop()

    except KeyboardInterrupt: pass
    finally:
        save_main_config()
        keyboard.unhook_all()
        if overlay_window:
            try: overlay_window.destroy()
            except: pass

if __name__ == "__main__":
    main()