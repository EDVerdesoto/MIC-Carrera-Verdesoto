MESSAGES = {
    # --- CATEGORY A: AUDITORIES AND INSPECTIONS ---
    "A001": {
        "code": "A001",
        "detail": "Debe realizar al menos un cambio en los estados de las bandejas para guardar la corrección."
    },
    "A002": {
        "code": "A002",
        "detail": "La inspección solicitada no existe en el sistema."
    },
    "A003": {
        "code": "A003",
        "detail": "No se encontró un horario configurado para esta estación y tipo de auditoría."
    },
    "A004": {
        "code": "A004",
        "detail": "No tienes permiso para ver esta auditoría."
    },
    "A005": {
        "code": "A005",
        "detail": "No tienes permiso para editar o corregir esta auditoría."
    },
    "A006": {
        "code": "A006",
        "detail": "La inspección solicitada no existe o no tiene imagen asociada"
    },
    "A007": {
        "code": "A007",
        "detail": "El motor no pudo extraer el frame del video (posible URL caído o video corrupto)"
    },

    # --- CATEGORY U: USERS AND SECURITY ---
    "A008": {
        "code": "A008",
        "detail": "Ya existe una auditoria procesada para esta estacion, tipo, fecha y hora."
    },
    "A009": {
        "code": "A009",
        "detail": "No se puede procesar una auditoria para una fecha u hora futura."
    },
    "A010": {
        "code": "A010",
        "detail": "El dia seleccionado ya tiene muestras. La ejecucion de dia completo esta bloqueada; solo se permiten reintentos por hora con estado ERROR o NO_VIDEO."
    },
    "A011": {
        "code": "A011",
        "detail": "La ejecucion manual por hora solo se permite para reintentar una muestra existente con estado ERROR o NO_VIDEO."
    },

    "U001": {
        "code": "U001",
        "detail": "Acceso denegado: Se requieren permisos de administrador."
    },
    "U002": {
        "code": "U002",
        "detail": "Usuario no encontrado."
    },
    "U003": {
        "code": "U003",
        "detail": "No se encontró la asignación de estación especificada."
    },
    "U004": {
        "code": "U004",
        "detail": "Error en la creación del usuario. Verifique los datos enviados."
    },
    "U005": {
        "code": "U005",
        "detail": "Credenciales inválidas. Por favor, verifica tu correo y contraseña."
    },

    # --- CATEGORY P: PROCESSING AND AI (YOLO / COLOR) ---
    "P001": {
        "code": "P001",
        "detail": "El modelo de IA no está cargado correctamente en el servidor."
    },
    "P002": {
        "code": "P002",
        "detail": "Error de detección: Se detectaron {count} de 9 bandejas. Verifique la cámara."
    },
    "P003": {
        "code": "P003",
        "detail": "La imagen capturada es inválida o está vacía para el análisis."
    },
    "P004": {
        "code": "P004",
        "detail": "La categoría '{category}' no está configurada o no existe en la BD."
    },

    # --- CATEGORY V: VIDEO AND STREAMING (GRITSEE) ---
    "V001": {
        "code": "V001",
        "detail": "No se encontró el URL del video para los parámetros proporcionados."
    },
    "V002": {
        "code": "V002",
        "detail": "Fallo al conectar con el flujo de video (Stream capture failed)."
    },

    # --- CATEGORY C: CATALOGS AND CONFIGURATION ---
    "C001": {
        "code": "C001",
        "detail": "Configuración de estación no encontrada."
    },

    # --- CATEGORY S: SUCCESS ---
    "S000": {
        "code": "S000", 
        "detail": "Operación completada con éxito."
        },
    "S001": {
        "code": "S001", 
        "detail": "Auditoría corregida exitosamente."
    },
    "S002": {
        "code": "S002", 
        "detail": "Asignación eliminada correctamente."
    },
    "S003": {
        "code": "S003", 
        "detail": "Usuario eliminado permanentemente."
    },
    "S004": {
        "code": "S004", 
        "detail": "Procesamiento de auditoría completado exitosamente."
    },
    "S005": {
        "code": "S005", 
        "detail": "Rol de usuario actualizado correctamente."
    }
    
}
