# Informe Técnico: Algoritmo de Segmentación Cromática Adaptativa para Jalapeños

**Fecha:** 26 de Noviembre, 2025  
**Contexto:** Visión por Computador / Control de Calidad Alimentaria  
**Objeto de Estudio:** Cuantificación de cobertura de jalapeños picados en bandejas de acero inoxidable.

---

## 1. Resumen Ejecutivo
La detección de jalapeños presenta un desafío opuesto al de las carnes rojas: el objeto de interés posee una alta varianza intra-clase (mezcla de piel verde oscura, pulpa verde clara, semillas blancas y brillos húmedos). Además, la bandeja metálica tiende a reflejar tonos amarillentos/verdosos debido a la suciedad y la iluminación, generando falsos positivos.

La solución definitiva implementa una estrategia de **Doble Máscara (Dual-Mask Strategy)**:
1.  Detección del cuerpo vegetal mediante índices de vegetación (ExG).
2.  Recuperación de zonas de "brillo especular" mediante discriminación de canales (Filtro Anti-Azul) para distinguir reflejos orgánicos de reflejos metálicos.

---
### Resultados Visuales

<div align="center">
  <img src="results/jalapeno_results.png" width="700" alt="Gráfica de Resultados de Jalapeños">
  <p><em>Figura 1: Segmentación final combinando detección de clorofila y rescate de brillos húmedos.</em></p>
</div>

## 2. Metodología

A diferencia de un umbral simple, el algoritmo opera mediante la fusión lógica de dos "expertos" o máscaras independientes:

### 2.1. Máscara Primaria: Índice de Exceso de Verde (ExG)
Esta etapa captura la "carne" principal del jalapeño (zonas de verde sólido y oliva). Se utiliza el índice espectral ExG, estándar en agricultura de precisión para separar vegetación de suelo/fondo.

$$ExG = 2 \cdot G - R - B$$

* **Criterio Cromático:** Se normaliza el resultado y se aplica un umbral ($T > 105$).
* **Criterio de Saturación:** Se exige una saturación mínima ($S > 40$) para descartar la bandeja grisácea.

### 2.2. Máscara Secundaria: Rescate de Brillos (Specular Highlight Recovery)
**El Desafío:** Las zonas húmedas del jalapeño reflejan la luz, saturando el sensor. Esto provoca que el píxel se vea blanco (alta luminosidad, baja saturación), siendo ignorado por la máscara primaria y confundido con el metal.

**La Solución (Filtro Anti-Azul):**
Para diferenciar un "Brillo de Jalapeño" de un "Brillo de Metal", analizamos la composición RGB del reflejo:
* **Metal (Acromático):** Refleja la luz blanca de la fuente ($R \approx G \approx B$). El canal Azul es alto.
* **Jalapeño (Orgánico):** Incluso en el brillo máximo, el pigmento amarillo/verde absorbe la longitud de onda azul. ($R \text{ y } G \text{ altos}, B \text{ bajo}$).

Se implementa una regla de decisión lógica estricta:

$$Pixel_{Jalapeño} \iff (Valor > 150) \land (G > B) \land (G > R)$$

Esta regla permite aceptar píxeles brillantes (baja saturación) **si y solo si** el canal Verde domina sobre el Azul, garantizando que no sea metal.

### 2.3. Fusión y Reconstrucción Morfológica
Se combinan ambas detecciones mediante una operación de unión lógica:

$$M_{Final} = M_{ExG} \cup M_{Brillos}$$

Dado que el jalapeño es un producto picado con semillas (que generan "huecos" internos), se aplica una operación de **Cierre Morfológico (Closing)** con un kernel elíptico ($15 \times 15$ px). A diferencia del tocino (donde se evitaba alterar el borde), aquí es necesario para:
1.  Conectar los brillos recuperados con el cuerpo principal.
2.  Solidificar la textura heterogénea del producto picado.

---

## 3. Conclusión Técnica

La implementación del **Filtro Anti-Azul ($G > B$)** demostró ser el factor crítico para aumentar la sensibilidad en las zonas húmedas sin sacrificar la especificidad contra la bandeja metálica. Mientras que el análisis de textura (Laplaciano) generaba falsos negativos en la pulpa lisa, este enfoque espectral híbrido robustece la detección frente a las variaciones de iluminación propias de un entorno industrial.