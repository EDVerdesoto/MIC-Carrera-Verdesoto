from fastapi import APIRouter, UploadFile, File, Query, Depends, HTTPException
import base64
import numpy as np
import cv2
from typing import Annotated
from sqlalchemy.orm import Session
from app.db.session import get_db
from fastapi.responses import JSONResponse
from fastapi.responses import HTMLResponse
from app.core.messages import MESSAGES

from app.db.models import Station
from app.services.video_service import video_service
from app.services.yolo_service import yolo_service
from app.services.food_analysis import FoodColorAnalyzer
from app.schemas.test_schemas import VideoCaptureRequest

router = APIRouter()
analyzer = FoodColorAnalyzer("config_food.json")

@router.post(
    "/video-capture", 
    summary="Test Gritsee Stream Capture",
    responses={
        404: {"description": f"{MESSAGES['C001']['detail']} / {MESSAGES['V001']['detail']}"},
        500: {"description": MESSAGES["V002"]["detail"]}
    }
)
async def test_video_capture(
    data: VideoCaptureRequest,
    db: Annotated[Session, Depends(get_db)]
):
    station_config = db.query(Station).filter(Station.name == "New Hope - Assembly").first()
    if not station_config:
        raise HTTPException(status_code=404, detail=MESSAGES["C001"])
    
    url = video_service.get_video_url_from_api(station_config, data.date, data.hour)
    if not url:
        raise HTTPException(status_code=404, detail=MESSAGES["V001"])
    
    burst = video_service.capture_burst_frames(url, burst_size=1)
    if not burst:
        raise HTTPException(status_code=500, detail=MESSAGES["V002"])
    frame, second = burst[0]
    _, buffer = cv2.imencode('.jpg', frame)
    img_b64 = base64.b64encode(buffer).decode('utf-8')

    return {
        "status": "success",
        "video_url": url,
        "timestamp": second,
        "image_preview": f"data:image/jpeg;base64,{img_b64}"
    }
    
@router.post("/yolo-detection", summary="Test YOLO v8 Model")
async def test_yolo_detection(
    file: Annotated[UploadFile, File()]
):
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    result, _ = yolo_service.detect_trays(img)
    
    return result

@router.post("/color-analysis", summary="Test Batch Color Analysis")
async def test_color_analysis(
    file: Annotated[UploadFile, File()],
    db: Annotated[Session, Depends(get_db)]
):
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    yolo_res, status = yolo_service.detect_trays(img)
    
    if status != 200: 
        return JSONResponse(status_code=status, content=yolo_res)
        
    return analyzer.analyze_full_station(img, yolo_res["detections"], db)

from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from typing import Annotated
import cv2
import base64

# Asegúrate de mantener tus importaciones actuales (get_db, Station, video_service, etc.)

@router.get(
    "/video-burst-view", 
    summary="Ver Ráfaga de Imágenes en Fila",
    response_class=HTMLResponse
)
async def view_video_burst_html(
    date: str = Query(..., description="Fecha YYYY-MM-DD"),
    hour: int = Query(..., description="Hora"),
    burst_size: int = Query(5, description="Cantidad de imágenes para la ráfaga"),
    db: Session = Depends(get_db)
):
    # 1. Buscamos la configuración de la estación
    station_config = db.query(Station).filter(Station.name == "New Hope - Assembly").first()
    if not station_config:
        return HTMLResponse(content="<h1>Error: Estación no encontrada</h1>", status_code=404)
    
    # 2. Obtenemos la URL del video en Gritsee
    url = video_service.get_video_url_from_api(station_config, date, hour)
    if not url:
        return HTMLResponse(content="<h1>Error: Video no encontrado</h1>", status_code=404)
    
    # 3. Capturamos la ráfaga
    burst = video_service.capture_burst_frames(url, burst_size=burst_size)
    if not burst:
        return HTMLResponse(content="<h1>Error: No se pudo capturar el video</h1>", status_code=500)
    
    # 4. Construimos el diseño HTML y CSS para que se vean en fila
    html_content = f"""
    <html>
        <head>
            <title>Ráfaga de Imágenes</title>
            <style>
                body {{ font-family: Arial, sans-serif; padding: 20px; background-color: #f4f4f9; }}
                .gallery-container {{
                    display: flex;
                    flex-direction: row;
                    overflow-x: auto;
                    gap: 15px;
                    padding-bottom: 20px;
                }}
                .image-card {{
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    background: white;
                    border: 1px solid #ddd;
                    padding: 10px;
                    border-radius: 8px;
                    box-shadow: 0 4px 6px rgba(0,0,0,0.1);
                    min-width: 320px;
                }}
                img {{
                    max-width: 320px;
                    border-radius: 4px;
                }}
                .timestamp {{
                    margin-top: 12px;
                    font-size: 14px;
                    font-weight: bold;
                    color: #333;
                }}
            </style>
        </head>
        <body>
            <h2>Resultados de la Ráfaga</h2>
            <p><strong>Fecha:</strong> {date} | <strong>Hora:</strong> {hour}</p>
            <div class="gallery-container">
    """

    # 5. Iteramos sobre los frames devueltos por el video_service para crear las etiquetas <img>
    for frame, second in burst:
        _, buffer = cv2.imencode('.jpg', frame)
        img_b64 = base64.b64encode(buffer).decode('utf-8')
        
        html_content += f"""
                <div class="image-card">
                    <img src="data:image/jpeg;base64,{img_b64}" alt="Frame {second}s">
                    <div class="timestamp">Segundo: {second}s</div>
                </div>
        """

    html_content += """
            </div>
        </body>
    </html>
    """
    
    return HTMLResponse(content=html_content)