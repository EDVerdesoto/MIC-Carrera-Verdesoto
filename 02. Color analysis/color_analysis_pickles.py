import cv2
import numpy as np
import os
import matplotlib.pyplot as plt

def analyze_pickles_refined(folder_path):
    if not os.path.exists(folder_path):
        print("Error: Carpeta no encontrada.")
        return

    files = sorted([f for f in os.listdir(folder_path) if f.endswith('.png')])
    results_data = []
    
    # Definimos el tamaño objetivo para estandarizar todas las imágenes
    TARGET_SIZE = (200, 200)

    print(f"{'ARCHIVO':<25} | {'% FINAL':<10}")
    print("-" * 40)

    for filename in files:
        path = os.path.join(folder_path, filename)
        img = cv2.imread(path)
        if img  is None: continue
        
        # Redimensionamos la imagen de entrada inmediatamente
        img = cv2.resize(img, TARGET_SIZE)
        
        # 1. PRE-PROCESAMIENTO
        img_blur = cv2.GaussianBlur(img, (3, 3), 0)
        
        # A) MÁSCARA ExG
        img_float = img_blur.astype(np.float32)
        b, g, r = cv2.split(img_float)
        exg = 2 * g - r - b
        exg_norm = cv2.normalize(exg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        
        _, mask_exg = cv2.threshold(exg_norm, 130, 255, cv2.THRESH_BINARY)

        # B) MÁSCARA DE SATURACIÓN
        hsv = cv2.cvtColor(img_blur, cv2.COLOR_BGR2HSV)
        s_channel = hsv[:,:,1]
        _, mask_sat = cv2.threshold(s_channel, 40, 255, cv2.THRESH_BINARY)

        mask_combined = cv2.bitwise_and(mask_exg, mask_sat)

        # 4. MORFOLOGÍA
        kernel_small = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3,3))
        mask_closed = cv2.morphologyEx(mask_combined, cv2.MORPH_CLOSE, kernel_small, iterations=1)
        mask_final = cv2.erode(mask_closed, kernel_small, iterations=1)

        # Filtro de área
        contours, _ = cv2.findContours(mask_final, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        mask_filtered = np.zeros_like(mask_final)
        
        for cnt in contours:
            if cv2.contourArea(cnt) > 30: 
                cv2.drawContours(mask_filtered, [cnt], -1, 255, -1)

        # CÁLCULO
        food_pixels = cv2.countNonZero(mask_filtered)
        total_pixels = img.shape[0] * img.shape[1]
        percent = (food_pixels / total_pixels) * 100

        # VISUALIZACIÓN
        img_visual = img.copy()
        contours_vis, _ = cv2.findContours(mask_filtered, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(img_visual, contours_vis, -1, (0, 255, 0), 2)
        
        # Mapa de Calor
        heatmap_view = cv2.applyColorMap(exg_norm, cv2.COLORMAP_JET)

        state_name = filename.replace('.png', '')
        results_data.append({
            'name': state_name, 
            'percent': percent, 
            'image': cv2.cvtColor(img_visual, cv2.COLOR_BGR2RGB), 
            'heatmap': cv2.cvtColor(heatmap_view, cv2.COLOR_BGR2RGB)
        })
        
        print(f"{state_name:<25} | {percent:6.2f}%")

    # GRAFICAR
    if not results_data: return

    from matplotlib.patches import ConnectionPatch

    categories = ['full', 'medium', 'low', 'empty']
    names_spanish = {
        'full': 'LLENO',
        'medium': 'MEDIO',
        'low': 'BAJO',
        'empty': 'VACÍO'
    }
    
    grouped_data = {cat: [] for cat in categories}
    
    for data in results_data:
        name_lower = data['name'].lower()
        for cat in categories:
            if cat in name_lower:
                grouped_data[cat].append(data)
                break

    max_items_per_category = max(len(items) for items in grouped_data.values())
    cols = max_items_per_category * 2 
    rows = len(categories) 
    
    fig, axes = plt.subplots(nrows=rows, ncols=cols, figsize=(13, 11))
    plt.suptitle("Pepinillos", fontsize=24, fontweight='bold', y=0.96)

    for r_idx, cat in enumerate(categories):
        items = grouped_data[cat]
        for c_idx in range(max_items_per_category):
            col_heat = c_idx * 2
            col_img = c_idx * 2 + 1
            
            ax_heat = axes[r_idx, col_heat]
            ax_img = axes[r_idx, col_img]
            
            ax_heat.axis('off')
            ax_img.axis('off')
            
            # Forzamos aspect ratio constante basado en TARGET_SIZE
            ax_heat.set_xlim(0, TARGET_SIZE[0])
            ax_heat.set_ylim(TARGET_SIZE[1], 0)
            ax_heat.set_aspect('equal')
            ax_img.set_xlim(0, TARGET_SIZE[0])
            ax_img.set_ylim(TARGET_SIZE[1], 0)
            ax_img.set_aspect('equal')
            
            if r_idx == 0:
                ax_heat.text(0.5, 1.35, "Mapa ExG", transform=ax_heat.transAxes, 
                             fontsize=13, fontweight='bold', ha='center', va='bottom')
                ax_img.text(0.5, 1.35, "Estimación %", transform=ax_img.transAxes, 
                            fontsize=13, fontweight='bold', ha='center', va='bottom')

            if c_idx == 0:
                ax_heat.text(-0.4, 0.5, names_spanish[cat], transform=ax_heat.transAxes, 
                             fontsize=16, fontweight='bold', va='center', ha='right', 
                             rotation=90, color='#1f77b4')

            if c_idx < len(items):
                data = items[c_idx]
                ax_heat.imshow(data['heatmap'])
                ax_img.imshow(data['image'])
                ax_img.set_title(f"{data['percent']:.1f}%", fontsize=12, fontweight='bold', color='#2ca02c')

                con_arrow = ConnectionPatch(xyA=(1.0, 0.5), xyB=(0.0, 0.5), 
                                            coordsA="axes fraction", coordsB="axes fraction",
                                            axesA=ax_heat, axesB=ax_img, 
                                            arrowstyle="-|>", color="black", lw=1.5)
                fig.add_artist(con_arrow)

    for r in range(rows - 1):
        ax_left = axes[r, 0]          
        ax_right = axes[r, cols - 1]  
        con_h = ConnectionPatch(xyA=(0.0, -0.20), xyB=(1.0, -0.20),
                                coordsA="axes fraction", coordsB="axes fraction",
                                axesA=ax_left, axesB=ax_right, 
                                color="gray", lw=1, linestyle="solid")
        fig.add_artist(con_h)

    for c in range(1, max_items_per_category):
        ax_top = axes[0, c*2 - 1]     
        ax_bot = axes[rows - 1, c*2 - 1] 
        con_v = ConnectionPatch(xyA=(2, 1.30), xyB=(2, -0.20), 
                                coordsA="axes fraction", coordsB="axes fraction",
                                axesA=ax_top, axesB=ax_bot, 
                                color="gray", lw=1, linestyle="solid")
        fig.add_artist(con_v)

    plt.subplots_adjust(left=0.08, right=0.96, top=0.82, bottom=0.05, hspace=0.6, wspace=0.4)
    plt.show()

if __name__ == "__main__":
    folder =  r"color_analysis\pickles" 
    analyze_pickles_refined(folder)
