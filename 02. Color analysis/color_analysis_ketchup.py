import cv2
import numpy as np
import os
import matplotlib.pyplot as plt
from matplotlib.patches import ConnectionPatch

def analizar_llenado_ketchup_con_heatmap(folder_path):
    if not os.path.exists(folder_path):
        print(f"Error: No se encontró la carpeta {folder_path}")
        return

    files = sorted([f for f in os.listdir(folder_path) if f.endswith(('.png', '.jpg'))])
    results_data = []
    
    # Estandarizamos tamaño
    TARGET_SIZE = (200, 100)

    for filename in files:
        img = cv2.imread(os.path.join(folder_path, filename))
        if img is None: continue
        
        # Redimensionado previo
        img = cv2.resize(img, TARGET_SIZE)
        
        # 1. PRE-PROCESAMIENTO
        img_blur = cv2.medianBlur(img, 7)
        
        # 2. SEGMENTACIÓN DE BANDEJA
        gray = cv2.cvtColor(img_blur, cv2.COLOR_BGR2GRAY)
        _, mask_tray = cv2.threshold(gray, 35, 255, cv2.THRESH_BINARY)
        mask_tray = cv2.morphologyEx(mask_tray, cv2.MORPH_CLOSE, np.ones((11,11), np.uint8))

        # 3. MAPA DE CALOR
        b, g, r = cv2.split(img_blur.astype(np.float32))
        diff_rg = np.clip(r - g, 0, 255)
        heatmap_gray = cv2.normalize(diff_rg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        heatmap_gray = cv2.bitwise_and(heatmap_gray, mask_tray)
        heatmap_color = cv2.applyColorMap(heatmap_gray, cv2.COLORMAP_JET)

        # 4. SEGMENTACIÓN DE SALSA
        _, mask_sauce = cv2.threshold(diff_rg.astype(np.uint8), 18, 255, cv2.THRESH_BINARY)
        mask_sauce = cv2.bitwise_and(mask_sauce, mask_tray)

        # 5. CÁLCULOS
        sauce_percent = (cv2.countNonZero(mask_sauce) / cv2.countNonZero(mask_tray) * 100) if cv2.countNonZero(mask_tray) > 0 else 0

        # VISUALIZACIÓN
        vis = img.copy()
        cnts_tray, _ = cv2.findContours(mask_tray, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cnts_sauce, _ = cv2.findContours(mask_sauce, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(vis, cnts_tray, -1, (255, 0, 0), 1)
        cv2.drawContours(vis, cnts_sauce, -1, (0, 255, 0), 2)
        
        results_data.append({
            'name': filename,
            'original': cv2.cvtColor(vis, cv2.COLOR_BGR2RGB),
            'heatmap': cv2.cvtColor(heatmap_color, cv2.COLOR_BGR2RGB),
            'perc': sauce_percent
        })

    # --- GRAFICAR ESTANDARIZADO ---
    categories = ['full', 'medium', 'low', 'empty']
    names_spanish = {'full': 'LLENO', 'medium': 'MEDIO', 'low': 'BAJO', 'empty': 'VACÍO'}
    grouped_data = {cat: [] for cat in categories}
    
    for data in results_data:
        name_lower = data['name'].lower()
        for cat in categories:
            if cat in name_lower:
                grouped_data[cat].append(data); break

    max_items = max(len(items) for items in grouped_data.values()) if any(grouped_data.values()) else 1
    fig, axes = plt.subplots(nrows=len(categories), ncols=max_items * 2, figsize=(13, 11))
    plt.suptitle("Kétchup", fontsize=24, fontweight='bold', y=0.96)

    for r_idx, cat in enumerate(categories):
        for c_idx in range(max_items):
            ax_heat, ax_img = axes[r_idx, c_idx * 2], axes[r_idx, c_idx * 2 + 1]
            ax_heat.axis('off'); ax_img.axis('off')
            ax_heat.set_xlim(0, TARGET_SIZE[0]); ax_heat.set_ylim(TARGET_SIZE[1], 0); ax_heat.set_aspect('equal')
            ax_img.set_xlim(0, TARGET_SIZE[0]); ax_img.set_ylim(TARGET_SIZE[1], 0); ax_img.set_aspect('equal')
            
            if r_idx == 0:
                ax_heat.text(0.5, 1.35, "Mapa ExG", transform=ax_heat.transAxes, fontsize=13, fontweight='bold', ha='center')
                ax_img.text(0.5, 1.35, "Estimación %", transform=ax_img.transAxes, fontsize=13, fontweight='bold', ha='center')
            
            if c_idx == 0:
                ax_heat.text(-0.2, 0.5, names_spanish[cat], transform=ax_heat.transAxes, fontsize=16, fontweight='bold', va='center', ha='center', rotation=90, color='#1f77b4')

            if c_idx < len(grouped_data[cat]):
                data = grouped_data[cat][c_idx]
                ax_heat.imshow(data['heatmap'])
                ax_img.imshow(data['original'])
                ax_img.set_title(f"{data['perc']:.1f}%", fontsize=12, fontweight='bold', color='#2ca02c')
                con = ConnectionPatch(xyA=(1.0, 0.5), xyB=(0.0, 0.5), coordsA="axes fraction", coordsB="axes fraction", axesA=ax_heat, axesB=ax_img, arrowstyle="-|>", color="black", lw=1.5)
                fig.add_artist(con)

    # Líneas divisorias
    for r in range(len(categories) - 1):
        fig.add_artist(ConnectionPatch(xyA=(0.0, -0.20), xyB=(1.0, -0.20), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[r, 0], axesB=axes[r, max_items * 2 - 1], color="gray", lw=1))
    for c in range(1, max_items):
        fig.add_artist(ConnectionPatch(xyA=(1.2, 1.30), xyB=(1.2, -0.20), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[0, c * 2 - 1], axesB=axes[len(categories) - 1, c * 2 - 1], color="gray", lw=1))

    plt.subplots_adjust(left=0.08, right=0.96, top=0.82, bottom=0.05, hspace=0.6, wspace=0.4)
    plt.show()

if __name__ == "__main__":
    path = r"color_analysis\ketchup" 
    analizar_llenado_ketchup_con_heatmap(path)
