from ultralytics import YOLO
from pathlib import Path
import cv2
import numpy as np
import os

from app.core.messages import MESSAGES

class YOLOService:
    def __init__(self):
        self.model_path = os.path.abspath(os.path.join(
            os.path.dirname(__file__), 
            "..", "..", "..", "..", "06. YOLO", "runs", "auditai_20260509_184456", "weights", "best.pt"
        ))
        self.model_version = Path(self.model_path).parent.parent.name
        try:
            self.model = YOLO(self.model_path)
            print(f"YOLO model loaded: {self.model_path}")
        except Exception as e:
            self.model = None
    def get_model_version(self):
        return self.model_version

    def detect_trays(self, img_matrix, conf_threshold: float = 0.25):
        if self.model is None:
            return MESSAGES["P001"], 500
        
        results = self.model(img_matrix, conf=conf_threshold, verbose=False)
        
        result = results[0]
        boxes = result.boxes
        best_detections = {}
        for box in boxes:
            cls_id = int(box.cls[0])
            conf_val = float(box.conf[0])
            
            if cls_id not in best_detections or conf_val > best_detections[cls_id]['confidence']:
                xyxy = box.xyxy[0].tolist()
                best_detections[cls_id] = {
                    "tray_id": cls_id,
                    "ingredient": self.model.names[cls_id],
                    "confidence": round(conf_val, 2),
                    "coords": {
                        "xmin": int(xyxy[0]), "ymin": int(xyxy[1]), 
                        "xmax": int(xyxy[2]), "ymax": int(xyxy[3])
                    }
                }

        final_list = list(best_detections.values())
        final_list.sort(key=lambda x: x['tray_id'])
        total = len(final_list)

        if total != 9:
            error_data = MESSAGES["P002"].copy()
            error_data["detail"] = error_data["detail"].format(count=total)
            error_data["detected_count"] = total
            error_data["detections"] = final_list
            return error_data, 400

        return {
            "status": MESSAGES["S000"]["code"],
            "detected_count": total,
            "detections": final_list
        }, 200

yolo_service = YOLOService()
