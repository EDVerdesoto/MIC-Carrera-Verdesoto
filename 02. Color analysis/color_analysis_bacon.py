import cv2
import numpy as np
import os
import matplotlib.pyplot as plt
from matplotlib.patches import ConnectionPatch

def analyze_bacon_raw_edges(folder_path):
    if not os.path.exists(folder_path):
        print("Error: Carpeta no encontrada.")
        return

    files = sorted([f for f in os.listdir(folder_path) if f.endswith('.png')])
    results_data = []
    
    # Estandarizamos tamaño[cite: 3]
    TARGET_SIZE = (200, 300)

    print(f"{'ARCHIVO':<25} | {'% OCUPACIÓN':<15}")
    print("-" * 45)

    for filename in files:
        path = os.path.join(folder_path, filename)
        img = cv2.imread(path)
        if img is None: continue

        # Redimensionado previo[cite: 3]
        img = cv2.resize(img, TARGET_SIZE)

        # 1. SEPARAR Y RESTAR
        b, g, r = cv2.split(img)
        diff_rg = cv2.subtract(r, g)

        # 2. AMPLIFICACIÓN
        norm_diff = cv2.normalize(diff_rg, None, 0, 255, cv2.NORM_MINMAX)
        _, mask = cv2.threshold(norm_diff, 135, 255, cv2.THRESH_BINARY)

        # 3. RECUPERAR LO QUEMADO
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        mask_dark = cv2.inRange(hsv, np.array([0, 20, 0]), np.array([180, 255, 60]))
        mask = cv2.bitwise_or(mask, mask_dark)

        # FILTRO DE ÁREA
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        mask_final = np.zeros_like(mask)
        for cnt in contours:
            if cv2.contourArea(cnt) > 400: 
                cv2.drawContours(mask_final, [cnt], -1, 255, -1)
        
        percent = (cv2.countNonZero(mask_final) / (img.shape[0] * img.shape[1])) * 100

        # VISUALIZAR
        img_visual = img.copy()
        contours_vis, _ = cv2.findContours(mask_final, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(img_visual, contours_vis, -1, (0, 255, 0), 2)
        
        heatmap = cv2.applyColorMap(norm_diff.astype(np.uint8), cv2.COLORMAP_JET)

        # Nombre y formato
        state_name = filename.split('.')[0]
        if len(filename.split('.')) > 1:
             state_name = filename.split('.')[1].replace('_', ' ').title().strip()

        results_data.append({
            'name': state_name, 
            'percent': percent, 
            'image': cv2.cvtColor(img_visual, cv2.COLOR_BGR2RGB), 
            'heatmap': cv2.cvtColor(heatmap, cv2.COLOR_BGR2RGB)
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

    max_items = max(len(items) for items in grouped_data.values())
    fig, axes = plt.subplots(nrows=len(categories), ncols=max_items * 2, figsize=(13, 11))
    plt.suptitle("Tocino", fontsize=24, fontweight='bold', y=0.96)

    for r_idx, cat in enumerate(categories):
        for c_idx in range(max_items):
            ax_heat, ax_img = axes[r_idx, c_idx * 2], axes[r_idx, c_idx * 2 + 1]
            ax_heat.axis('off'); ax_img.axis('off')
            ax_heat.set_xlim(0, TARGET_SIZE[0]); ax_heat.set_ylim(TARGET_SIZE[1], 0); ax_heat.set_aspect('equal')
            ax_img.set_xlim(0, TARGET_SIZE[0]); ax_img.set_ylim(TARGET_SIZE[1], 0); ax_img.set_aspect('equal')
            
            if r_idx == 0:
                ax_heat.text(0.5, 1.35, "Sustracción de Canales", transform=ax_heat.transAxes, fontsize=13, fontweight='bold', ha='center')
                ax_img.text(0.5, 1.35, "Estimación %", transform=ax_img.transAxes, fontsize=13, fontweight='bold', ha='center')
            
            if c_idx == 0:
                ax_heat.text(-1, 0.5, names_spanish[cat], transform=ax_heat.transAxes, fontsize=16, fontweight='bold', va='center', ha='center', rotation=90, color='#1f77b4')

            if c_idx < len(grouped_data[cat]):
                data = grouped_data[cat][c_idx]
                ax_heat.imshow(data['heatmap'])
                ax_img.imshow(data['image'])
                ax_img.set_title(f"{data['percent']:.1f}%", fontsize=12, fontweight='bold', color='#2ca02c')
                con = ConnectionPatch(xyA=(1.0, 0.5), xyB=(0.0, 0.5), coordsA="axes fraction", coordsB="axes fraction", axesA=ax_heat, axesB=ax_img, arrowstyle="-|>", color="black", lw=1.5)
                fig.add_artist(con)

    # Líneas divisorias
    for r in range(len(categories) - 1):
        fig.add_artist(ConnectionPatch(xyA=(0.0, -0.20), xyB=(1.0, -0.20), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[r, 0], axesB=axes[r, max_items * 2 - 1], color="gray", lw=1))
    for c in range(1, max_items):
        fig.add_artist(ConnectionPatch(xyA=(2, 1.30), xyB=(2, -0.20), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[0, c * 2 - 1], axesB=axes[len(categories) - 1, c * 2 - 1], color="gray", lw=1))

    plt.subplots_adjust(left=0.08, right=0.96, top=0.82, bottom=0.05, hspace=0.6, wspace=0.4)
    plt.show()


if __name__ == "__main__":
    folder = r"color_analysis\bacon" 
    analyze_bacon_raw_edges(folder)