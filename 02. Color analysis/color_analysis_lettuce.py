import cv2
import numpy as np
import os
import matplotlib.pyplot as plt

def analyze_lettuce_exg_red_focus(folder_path):
    if not os.path.exists(folder_path):
        print("Error: Carpeta no encontrada.")
        return

    files = sorted([f for f in os.listdir(folder_path) if f.endswith('.png')])
    results_data = []

    print(f"{'ARCHIVO':<25} | {'% FINAL':<10}")
    print("-" * 40)

    for filename in files:
        path = os.path.join(folder_path, filename)
        img = cv2.imread(path)
        if img is None: continue
        
        # Trabajamos con floats para evitar desbordamientos en la resta
        img_float = img.astype(np.float32)
        
        # Separamos canales
        b, g, r = cv2.split(img_float)

        # --- CÁLCULO CIENTÍFICO: EXCESS GREEN INDEX (ExG) ---
        # (SEÑAL INTACTA, tal como la pediste)
        exg = 2 * g - r - b

        # Normalizamos el resultado a 0-255 para hacerlo imagen (MINMAX)
        # Esto hace que el valor más alto de CADA foto sea 255 (Rojo Puro)
        exg_norm = cv2.normalize(exg, None, 0, 255, cv2.NORM_MINMAX)
        exg_norm = exg_norm.astype(np.uint8)

        # --- UMBRALIZACIÓN (AQUÍ ESTÁ EL CAMBIO) ---
        # Antes estaba en 40 (tomaba azul/verde).
        # Lo subimos a 190 para que solo tome la zona ROJA/NARANJA del mapa de calor.
        _, mask = cv2.threshold(exg_norm, 150, 255, cv2.THRESH_BINARY)

        # --- LIMPIEZA DE RUIDO ---
        kernel_clean = np.ones((3,3), np.uint8)
        mask_clean = cv2.erode(mask, kernel_clean, iterations=1)
        
        # DILATE suave
        mask_final = cv2.dilate(mask_clean, kernel_clean, iterations=1)

        # Filtro de área final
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
        # Dibujamos en verde neón
        cv2.drawContours(img_visual, contours_vis, -1, (0, 255, 0), 2)
        
        # Visualizamos el mapa ExG en falso color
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

    # Importamos ConnectionPatch para trazar líneas y flechas entre diferentes imágenes
    from matplotlib.patches import ConnectionPatch

    # 1. Agrupar la data por categorías objetivo
    categories = ['full', 'medium', 'low', 'empty']
    
    # NUEVO: Diccionario para mapear los nombres al español en el gráfico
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

    # 2. Configurar la cuadrícula
    max_items_per_category = max(len(items) for items in grouped_data.values())
    cols = max_items_per_category * 2 
    rows = len(categories) 
    
    # AJUSTE: Reducimos el ancho de 16 a 13 para abrazar mejor las imágenes verticales y centrar el contenido
    fig, axes = plt.subplots(nrows=rows, ncols=cols, figsize=(13, 11))
    
    # AJUSTE: Subimos el título a y=0.98 para despegarlo de la cuadrícula
    plt.suptitle("Lechuga", fontsize=24, fontweight='bold', y=0.96)

    # 3. Iterar sobre la matriz para dibujar imágenes y flechas
    for r_idx, cat in enumerate(categories):
        items = grouped_data[cat]
        
        for c_idx in range(max_items_per_category):
            col_heat = c_idx * 2
            col_img = c_idx * 2 + 1
            
            ax_heat = axes[r_idx, col_heat]
            ax_img = axes[r_idx, col_img]
            
            ax_heat.axis('off')
            ax_img.axis('off')
            
            if c_idx < len(items):
                data = items[c_idx]
                
                # --- IZQUIERDA: Mapa ExG ---
                ax_heat.imshow(data['heatmap'])
                
                # --- DERECHA: Imagen Original ---
                ax_img.imshow(data['image'])
                ax_img.set_title(f"{data['percent']:.1f}%", fontsize=12, fontweight='bold', color='#2ca02c')

                # --- ENCABEZADOS DE COLUMNA ---
                if r_idx == 0:
                    # AJUSTE: Bajamos un poco el texto (y=1.15) para que no quede flotando tan arriba
                    ax_heat.text(0.5, 1.35, "Mapa ExG", transform=ax_heat.transAxes, 
                                 fontsize=13, fontweight='bold', ha='center', va='bottom')
                    ax_img.text(0.5, 1.35, "Estimación %", transform=ax_img.transAxes, 
                                fontsize=13, fontweight='bold', ha='center', va='bottom')

                # --- FLECHA CONECTORA ---
                con_arrow = ConnectionPatch(xyA=(1.0, 0.5), xyB=(0.0, 0.5), 
                                            coordsA="axes fraction", coordsB="axes fraction",
                                            axesA=ax_heat, axesB=ax_img, 
                                            arrowstyle="-|>", color="black", lw=1.5)
                fig.add_artist(con_arrow)

                # Etiqueta del nivel (NUEVO: Usando el diccionario en español)
                if c_idx == 0:
                    etiqueta = names_spanish[cat]
                    ax_heat.text(-0.4, 0.5, etiqueta, transform=ax_heat.transAxes, 
                                 fontsize=16, fontweight='bold', va='center', ha='right', 
                                 rotation=90, color='#1f77b4')

    # 4. --- LÍNEAS CONTINUAS DE LA CUADRÍCULA ---
    
    # Líneas Horizontales 
    for r in range(rows - 1):
        ax_left = axes[r, 0]          
        ax_right = axes[r, cols - 1]  
        
        con_h = ConnectionPatch(xyA=(0.0, -0.20), xyB=(1.0, -0.20),
                                coordsA="axes fraction", coordsB="axes fraction",
                                axesA=ax_left, axesB=ax_right, 
                                color="gray", lw=1, linestyle="solid")
        fig.add_artist(con_h)

    # Líneas Verticales 
    for c in range(1, max_items_per_category):
        ax_top = axes[0, c*2 - 1]     
        ax_bot = axes[rows - 1, c*2 - 1] 
        
        # AJUSTE: Desplazamos la línea vertical a x=1.35 para que pase por el espacio en blanco sin cortar el texto
        con_v = ConnectionPatch(xyA=(2, 1.30), xyB=(2, -0.20), 
                                coordsA="axes fraction", coordsB="axes fraction",
                                axesA=ax_top, axesB=ax_bot, 
                                color="gray", lw=1, linestyle="solid")
        fig.add_artist(con_v)

    # 5. Ajustes finales
    # AJUSTE: Reducimos 'top' a 0.82 para dar más aire al título, y aumentamos 'wspace' a 0.4 para separar las columnas
    plt.subplots_adjust(left=0.08, right=0.96, top=0.82, bottom=0.05, hspace=0.6, wspace=0.4)
    
    plt.show()
if __name__ == "__main__":
    folder = r"color_analysis\lettuce" 
    analyze_lettuce_exg_red_focus(folder)