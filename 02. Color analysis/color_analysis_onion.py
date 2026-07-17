import cv2
import numpy as np
import os
import matplotlib.pyplot as plt
from matplotlib.patches import ConnectionPatch

def analyze_onion_narrow_band(folder_path):
    if not os.path.exists(folder_path):
        print("Error: Carpeta no encontrada.")
        return

    files = sorted([f for f in os.listdir(folder_path) if f.endswith('.png')])
    results_data = []
    
    # Estandarizamos tamaño[cite: 4]
    TARGET_SIZE = (200, 370)

    print(f"{'ARCHIVO':<30} | {'% FINAL':<10}")
    print("-" * 45)

    for filename in files:
        path = os.path.join(folder_path, filename)
        img = cv2.imread(path)
        if img is None: continue
        
        # Redimensionado previo[cite: 4]
        img = cv2.resize(img, TARGET_SIZE)
        
        # 1. ATENUACIÓN[cite: 4]
        img_dimmed = cv2.convertScaleAbs(img, alpha=0.8, beta=0)
        gray = cv2.cvtColor(img_dimmed, cv2.COLOR_BGR2GRAY)

        # 2. CÁLCULO DE REFERENCIA DINÁMICA
        # Suavizamos levemente para evitar que un solo píxel ruidoso dicte la referencia
        gray_smooth = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Usamos el percentil 98 en lugar del máximo absoluto (max) para ignorar destellos de luz irreales
        max_intensity = np.percentile(gray_smooth, 98)
        
        # Construimos el rango dinámico. Si el ancho original era de 25 niveles (170-145), 
        # restamos una cantidad similar a la intensidad máxima encontrada.
        lower_bound = max(0, int(max_intensity - 28))
        upper_bound = 255 # Dejamos el tope abierto para capturar todo el pico

        # 3. FILTRO DINÁMICO
        mask_raw = cv2.inRange(gray, lower_bound, upper_bound)
        
        # 4. LIMPIEZA MORFOLÓGICA
        # Como el umbral ahora es dinámico, aplicamos una limpieza para eliminar ruido de fondo
        kernel = np.ones((3,3), np.uint8)
        mask_final = cv2.morphologyEx(mask_raw, cv2.MORPH_OPEN, kernel, iterations=1)

        # CÁLCULO[cite: 4]
        percent = (cv2.countNonZero(mask_final) / (img.shape[0] * img.shape[1])) * 100

        # VISUALIZACIÓN[cite: 4]
        img_visual = img.copy()
        contours_full, _ = cv2.findContours(mask_final, cv2.RETR_TREE, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(img_visual, contours_full, -1, (0, 255, 0), 2)
        
        heatmap_view = cv2.applyColorMap(gray, cv2.COLORMAP_JET)

        state_name = filename.replace('.png', '')
        results_data.append({
            'name': state_name, 
            'percent': percent, 
            'image': cv2.cvtColor(img_visual, cv2.COLOR_BGR2RGB), 
            'heatmap': cv2.cvtColor(heatmap_view, cv2.COLOR_BGR2RGB)
        })
        
        print(f"{state_name:<30} | {percent:6.2f}%")

    # --- GRAFICAR ESTANDARIZADO ---[cite: 4]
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
    plt.suptitle("Cebolla", fontsize=24, fontweight='bold', y=0.96)

    for r_idx, cat in enumerate(categories):
        for c_idx in range(max_items):
            ax_heat, ax_img = axes[r_idx, c_idx * 2], axes[r_idx, c_idx * 2 + 1]
            ax_heat.axis('off'); ax_img.axis('off')
            ax_heat.set_xlim(0, TARGET_SIZE[0]); ax_heat.set_ylim(TARGET_SIZE[1], 0); ax_heat.set_aspect('equal')
            ax_img.set_xlim(0, TARGET_SIZE[0]); ax_img.set_ylim(TARGET_SIZE[1], 0); ax_img.set_aspect('equal')
            
            if r_idx == 0:
                ax_heat.text(0.5, 1.35, "Atenuación Lin.    ", transform=ax_heat.transAxes, fontsize=13, fontweight='bold', ha='center')
                ax_img.text(0.5, 1.35, "Estimación %", transform=ax_img.transAxes, fontsize=13, fontweight='bold', ha='center')
            
            if c_idx == 0:
                ax_heat.text(-0.6, 0.5, names_spanish[cat], transform=ax_heat.transAxes, fontsize=16, fontweight='bold', va='center', ha='center', rotation=90, color='#1f77b4')

            if c_idx < len(grouped_data[cat]):
                data = grouped_data[cat][c_idx]
                ax_heat.imshow(data['heatmap'])
                ax_img.imshow(data['image'])
                ax_img.set_title(f"{data['percent']:.1f}%", fontsize=12, fontweight='bold', color='#2ca02c')
                con = ConnectionPatch(xyA=(1.0, 0.5), xyB=(0.0, 0.5), coordsA="axes fraction", coordsB="axes fraction", axesA=ax_heat, axesB=ax_img, arrowstyle="-|>", color="black", lw=1.5)
                fig.add_artist(con)

    # Líneas divisorias[cite: 4]
    for r in range(len(categories) - 1):
        fig.add_artist(ConnectionPatch(xyA=(0.0, -0.20), xyB=(1.0, -0.20), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[r, 0], axesB=axes[r, max_items * 2 - 1], color="gray", lw=1))
    for c in range(1, max_items):
        fig.add_artist(ConnectionPatch(xyA=(2, 1.30), xyB=(2, -0.20), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[0, c * 2 - 1], axesB=axes[len(categories) - 1, c * 2 - 1], color="gray", lw=1))

    plt.subplots_adjust(left=0.08, right=0.96, top=0.82, bottom=0.05, hspace=0.6, wspace=0.4)
    plt.show()

if __name__ == "__main__":
    folder = r"color_analysis\onion" 
    analyze_onion_narrow_band(folder)