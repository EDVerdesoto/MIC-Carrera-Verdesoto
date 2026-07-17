import cv2
import numpy as np
import os
import matplotlib.pyplot as plt
from matplotlib.patches import ConnectionPatch

def analizar_mayonesa_con_heatmap(folder_path):
    if not os.path.exists(folder_path):
        print(f"Error: No se encontró la carpeta {folder_path}")
        return

    files = sorted([f for f in os.listdir(folder_path) if f.endswith(('.png', '.jpg'))])
    results_data = []
    
    # Estandarizamos tamaño a 300x200 (ancho, alto)[cite: 3]
    TARGET_SIZE = (300, 200)

    print(f"{'ARCHIVO':<25} | {'LLENADO %':<12} | {'ESTADO':<15}")
    print("-" * 60)

    for filename in files:
        img = cv2.imread(os.path.join(folder_path, filename))
        if img is None: continue
        
        # Redimensionado obligatorio para evitar errores de tamaño[cite: 3, 10]
        img = cv2.resize(img, TARGET_SIZE)
        
        # 1. PRE-PROCESAMIENTO
        img_blur = cv2.GaussianBlur(img, (7, 7), 0)
        lab = cv2.cvtColor(img_blur, cv2.COLOR_BGR2Lab)
        
        # 2. K-MEANS
        pixel_values = lab.reshape((-1, 3)).astype(np.float32)
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
        _, labels, centers = cv2.kmeans(pixel_values, 3, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
        
        idx_mayo = np.argmax(centers[:, 0])
        distancias = np.linalg.norm(lab - centers[idx_mayo], axis=2)
        
        # 3. MAPA DE CALOR
        dist_norm = cv2.normalize(distancias, None, 0, 255, cv2.NORM_MINMAX)
        heatmap_gray = 255 - dist_norm.astype(np.uint8)
        
        # 4. SEGMENTACIÓN
        mask_sauce = np.zeros(TARGET_SIZE[::-1], dtype=np.uint8) # Forzamos tamaño de la máscara[cite: 10]
        mask_sauce[labels.reshape(TARGET_SIZE[::-1]) == idx_mayo] = 255
        
        gray = cv2.cvtColor(img_blur, cv2.COLOR_BGR2GRAY)
        _, mask_tray = cv2.threshold(gray, 40, 255, cv2.THRESH_BINARY)
        # Aseguramos que la máscara de la bandeja coincida[cite: 3, 10]
        mask_tray = cv2.resize(mask_tray, TARGET_SIZE)
        
        mask_sauce = cv2.bitwise_and(mask_sauce, mask_tray)
        
        # CÁLCULO
        percent = (cv2.countNonZero(mask_sauce) / cv2.countNonZero(mask_tray) * 100) if cv2.countNonZero(mask_tray) > 0 else 0

        # VISUALIZACIÓN
        vis = img.copy()
        for mask_tmp, col in [(mask_tray, (255, 0, 0)), (mask_sauce, (0, 255, 0))]:
            cnts, _ = cv2.findContours(mask_tmp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            cv2.drawContours(vis, cnts, -1, col, 2)
        
        results_data.append({
            'name': filename,
            'original': cv2.cvtColor(vis, cv2.COLOR_BGR2RGB),
            'heatmap': cv2.cvtColor(cv2.applyColorMap(heatmap_gray, cv2.COLORMAP_JET), cv2.COLOR_BGR2RGB),
            'perc': percent
        })

    # --- GRAFICAR ESTANDARIZADO ---
    categories = ['full','low']
    names_spanish = {'full': 'LLENO','low': 'BAJO'}
    grouped_data = {cat: [] for cat in categories}
    for data in results_data:
        for cat in categories:
            if cat in data['name'].lower():
                grouped_data[cat].append(data); break

    max_items = max(len(items) for items in grouped_data.values()) if any(grouped_data.values()) else 1
    fig, axes = plt.subplots(nrows=len(categories), ncols=max_items * 2, figsize=(13, 11))
    plt.suptitle("Mayonesa", fontsize=24, fontweight='bold', y=0.96)

    for r_idx, cat in enumerate(categories):
        for c_idx in range(max_items):
            ax_heat, ax_img = axes[r_idx, c_idx * 2], axes[r_idx, c_idx * 2 + 1]
            ax_heat.axis('off'); ax_img.axis('off')
            ax_heat.set_xlim(0, TARGET_SIZE[0]); ax_heat.set_ylim(TARGET_SIZE[1], 0); ax_heat.set_aspect('equal')
            ax_img.set_xlim(0, TARGET_SIZE[0]); ax_img.set_ylim(TARGET_SIZE[1], 0); ax_img.set_aspect('equal')
            
            if r_idx == 0:
                ax_heat.text(0.5, 1.35, "índice Espectral", transform=ax_heat.transAxes, fontsize=13, fontweight='bold', ha='center')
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

    for r in range(len(categories) - 1):
        fig.add_artist(ConnectionPatch(xyA=(0.0, -0.15), xyB=(1.0, -0.15), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[r, 0], axesB=axes[r, max_items * 2 - 1], color="gray", lw=1))
    for c in range(1, max_items):
        fig.add_artist(ConnectionPatch(xyA=(1.05, 1.30), xyB=(1.05, -0.20), coordsA="axes fraction", coordsB="axes fraction", axesA=axes[0, c * 2 - 1], axesB=axes[len(categories) - 1, c * 2 - 1], color="gray", lw=1))

    plt.subplots_adjust(left=0.08, right=0.96, top=0.82, bottom=0.4, hspace=0.1, wspace=0.3)
    plt.show()

if __name__ == "__main__":
    path = r"color_analysis\mayo"    
    analizar_mayonesa_con_heatmap(path)
