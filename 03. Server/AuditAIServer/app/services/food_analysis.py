import cv2
import numpy as np
import json
import os
from sqlalchemy.orm import Session
from app.db.models import FoodCategory

class FoodColorAnalyzer:
    def __init__(self, config_filename="config_food.json"):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(current_dir, config_filename)
        self.config = self._load_config(config_path)
        
        self._analysis_methods = {
            "pickles": self._analyze_pickles,
            "tomato": self._analyze_tomato,
            "pepper": self._analyze_pepper,
            "onion": self._analyze_onion,
            "lettuce": self._analyze_lettuce,
            "bacon": self._analyze_bacon,
            "ketchup": self._analyze_ketchup,
            "mayo": self._analyze_mayo,
            "jalapeno": self._analyze_jalapeno,
        }
        
    def _load_config(self, path):
        if not os.path.exists(path):
            raise FileNotFoundError(f"Configuration file not found: {path}")
        with open(path, 'r') as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                raise ValueError(f"JSON decoding error: {path}")

    def _get_config_for(self, food_type):
        cfg = self.config.get(food_type)
        if not cfg:
            raise ValueError(f"Configuration not found for: {food_type}")
        return cfg

    def _calculate_final_percentage(self, mask, img_shape):

        food_pixels = cv2.countNonZero(mask)
        total_pixels = img_shape[0] * img_shape[1]
        if total_pixels == 0: return 0.0
        return round((food_pixels / total_pixels) * 100, 2)

    def _return_analysis(self, mask, img_shape, return_mask=False):
        percentage = self._calculate_final_percentage(mask, img_shape)
        if return_mask:
            return percentage, mask
        return percentage

    def _get_structuring_element(self, shape_type, size_list):
        return cv2.getStructuringElement(shape_type, tuple(size_list))
    
    def analyze_image_matrix(self, img_matrix: np.ndarray, food_type: str, db: Session) -> dict:
        """
        Analyze the image matrix to determine the food category status.
        1. Calculates the percentage using technical parameters (JSON).
        2. Retrieves the decision threshold from the Database (SQLite).
        3. Determines if it's an INCIDENT or NORMAL.
        """
        if img_matrix is None or img_matrix.size == 0:
            raise ValueError("The input image is empty or null.")

        food_type_key = food_type.lower().strip()
        analysis_method = self._analysis_methods.get(food_type_key)

        if not analysis_method:
            raise ValueError(f"Food category not supported: {food_type_key}")

        food_category_db = db.query(FoodCategory).filter(FoodCategory.name == food_type_key).first()
        
        if not food_category_db:
            raise ValueError(f"Food category '{food_type_key}' not found in the database.")

        db_min_threshold = food_category_db.min_threshold

        current_percentage = analysis_method(img_matrix)

        is_incident = current_percentage < db_min_threshold
        status_msg = "INCIDENT" if is_incident else "NORMAL"

        return {
            "percentage": current_percentage,
            "min_threshold": db_min_threshold,
            "is_incident": is_incident,
            "status": status_msg
        }

    def _analyze_pickles(self, img, return_mask=False):
        cfg = self._get_config_for("pickles")
        img_blur = cv2.GaussianBlur(img, (3, 3), 0)
        img_float = img_blur.astype(np.float32)
        b, g, r = cv2.split(img_float)
        exg = 2 * g - r - b
        exg_norm = cv2.normalize(exg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, mask_exg = cv2.threshold(exg_norm, cfg['exg_threshold'], 255, cv2.THRESH_BINARY)
        hsv = cv2.cvtColor(img_blur, cv2.COLOR_BGR2HSV)
        s_channel = hsv[:,:,1]
        _, mask_sat = cv2.threshold(s_channel, cfg['saturation_threshold'], 255, cv2.THRESH_BINARY)
        mask_combined = cv2.bitwise_and(mask_exg, mask_sat)
        kernel_small = self._get_structuring_element(cv2.MORPH_ELLIPSE, cfg['morph_kernel_size'])
        mask_closed = cv2.morphologyEx(mask_combined, cv2.MORPH_CLOSE, kernel_small, iterations=1)
        mask_final = cv2.erode(mask_closed, kernel_small, iterations=1)
        contours, _ = cv2.findContours(mask_final, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        mask_filtered = np.zeros_like(mask_final)
        for cnt in contours:
            if cv2.contourArea(cnt) > cfg['min_contour_area']:
                cv2.drawContours(mask_filtered, [cnt], -1, 255, -1)
        return self._return_analysis(mask_filtered, img.shape, return_mask)

    def _analyze_tomato(self, img, return_mask=False):
        cfg = self._get_config_for("tomato")
        img_blur = cv2.GaussianBlur(img, (3, 3), 0)
        b, g, r = cv2.split(img_blur)
        diff_rg = cv2.subtract(r, g)
        norm_diff = cv2.normalize(diff_rg, None, 0, 255, cv2.NORM_MINMAX)
        _, mask_spectral = cv2.threshold(norm_diff, cfg['spectral_threshold'], 255, cv2.THRESH_BINARY)
        hsv = cv2.cvtColor(img_blur, cv2.COLOR_BGR2HSV)
        s_channel = hsv[:,:,1]
        _, mask_sat = cv2.threshold(s_channel, cfg['saturation_threshold'], 255, cv2.THRESH_BINARY)
        mask_combined = cv2.bitwise_and(mask_spectral, mask_sat)
        kernel = self._get_structuring_element(cv2.MORPH_ELLIPSE, cfg['morph_kernel_size'])
        mask_final = cv2.morphologyEx(mask_combined, cv2.MORPH_OPEN, kernel, iterations=1)
        contours, _ = cv2.findContours(mask_final, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        mask_filtered = np.zeros_like(mask_final)
        for cnt in contours:
            if cv2.contourArea(cnt) > cfg['min_contour_area']:
                cv2.drawContours(mask_filtered, [cnt], -1, 255, -1)
        return self._return_analysis(mask_filtered, img.shape, return_mask)

    def _analyze_pepper(self, img, return_mask=False):
        cfg = self._get_config_for("pepper")
        img_blur = cv2.GaussianBlur(img, (5, 5), 0)
        lab = cv2.cvtColor(img_blur, cv2.COLOR_BGR2LAB)
        _, _, b_channel = cv2.split(lab)
        _, mask = cv2.threshold(b_channel, cfg['b_channel_threshold'], 255, cv2.THRESH_BINARY)
        kernel_close = np.ones(tuple(cfg['close_kernel_size']), np.uint8)
        mask_closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_close, iterations=2)
        kernel_erode = np.ones(tuple(cfg['erode_kernel_size']), np.uint8)
        mask_final = cv2.erode(mask_closed, kernel_erode, iterations=1)
        contours, _ = cv2.findContours(mask_final, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        mask_filtered = np.zeros_like(mask_final)
        for cnt in contours:
            if cv2.contourArea(cnt) > cfg['min_contour_area']:
                cv2.drawContours(mask_filtered, [cnt], -1, 255, -1)
        return self._return_analysis(mask_filtered, img.shape, return_mask)

    def _analyze_onion(self, img, return_mask=False):
        img_dimmed = cv2.convertScaleAbs(img, alpha=0.8, beta=0)
        gray = cv2.cvtColor(img_dimmed, cv2.COLOR_BGR2GRAY)
        gray_smooth = cv2.GaussianBlur(gray, (5, 5), 0)
        max_intensity = np.percentile(gray_smooth, 98)
        lower_bound = max(0, int(max_intensity - 28))
        upper_bound = 255
        mask_raw = cv2.inRange(gray, lower_bound, upper_bound)
        kernel = np.ones((3, 3), np.uint8)
        mask_filtered = cv2.morphologyEx(mask_raw, cv2.MORPH_OPEN, kernel, iterations=1)
        return self._return_analysis(mask_filtered, img.shape, return_mask)

    def _analyze_lettuce(self, img, return_mask=False):
        cfg = self._get_config_for("lettuce")
        img_float = img.astype(np.float32)
        b, g, r = cv2.split(img_float)
        exg = 2 * g - r - b
        exg_norm = cv2.normalize(exg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        _, mask = cv2.threshold(exg_norm, cfg['exg_threshold'], 255, cv2.THRESH_BINARY)
        kernel_clean = np.ones((3, 3), np.uint8)
        mask_clean = cv2.erode(mask, kernel_clean, iterations=1)
        mask_final = cv2.dilate(mask_clean, kernel_clean, iterations=1)
        contours, _ = cv2.findContours(mask_final, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        mask_filtered = np.zeros_like(mask_final)
        for cnt in contours:
            if cv2.contourArea(cnt) > cfg['min_contour_area']:
                cv2.drawContours(mask_filtered, [cnt], -1, 255, -1)
        return self._return_analysis(mask_filtered, img.shape, return_mask)

    def _analyze_bacon(self, img, return_mask=False):
        cfg = self._get_config_for("bacon")
        b, g, r = cv2.split(img)
        diff_rg = cv2.subtract(r, g)
        norm_diff = cv2.normalize(diff_rg, None, 0, 255, cv2.NORM_MINMAX)
        _, mask = cv2.threshold(norm_diff, cfg['diff_threshold'], 255, cv2.THRESH_BINARY)
        
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        lower_hsv = np.array(cfg['dark_hsv_lower'])
        upper_hsv = np.array(cfg['dark_hsv_upper'])
        mask_dark = cv2.inRange(hsv, lower_hsv, upper_hsv)
        mask = cv2.bitwise_or(mask, mask_dark)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        mask_filtered = np.zeros_like(mask)
        
        for cnt in contours:
            if cv2.contourArea(cnt) > cfg['min_contour_area']:
                cv2.drawContours(mask_filtered, [cnt], -1, 255, -1)
        return self._return_analysis(mask_filtered, img.shape, return_mask)
    
    def _analyze_ketchup(self, img, return_mask=False):
        cfg = self._get_config_for("ketchup")
        
        img_blur = cv2.medianBlur(img, cfg['median_blur_size'])
        b, g, r = cv2.split(img_blur.astype(np.float32))
        diff_rg = r - g

        _, mask = cv2.threshold(diff_rg, cfg['spectral_threshold'], 255, cv2.THRESH_BINARY)
        mask = mask.astype(np.uint8)
        
        return self._return_analysis(mask, img.shape, return_mask)
    def _analyze_mayo(self, img, return_mask=False):
        cfg = self._get_config_for("mayo")
        img_blur = cv2.GaussianBlur(img, tuple(cfg['gaussian_blur_size']), 0)
        lab = cv2.cvtColor(img_blur, cv2.COLOR_BGR2Lab)
        pixel_values = lab.reshape((-1, 3)).astype(np.float32)
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
        _, labels, centers = cv2.kmeans(
            pixel_values, 
            cfg['k_clusters'], 
            None, 
            criteria, 
            10, 
            cv2.KMEANS_RANDOM_CENTERS
        )
        
        idx_mayo = np.argmax(centers[:, 0])

        labels = labels.reshape(lab.shape[:2])
        mask = np.zeros_like(labels, dtype=np.uint8)
        mask[labels == idx_mayo] = 255
        
        return self._return_analysis(mask, img.shape, return_mask)
    
    def _analyze_jalapeno(self, img, return_mask=False):
        cfg = self._get_config_for("jalapeno")

        img_blur = cv2.GaussianBlur(img, (5, 5), 0)
        
        b_channel, g_channel, r_channel = cv2.split(img_blur)
        hsv = cv2.cvtColor(img_blur, cv2.COLOR_BGR2HSV)
        _, s, v = cv2.split(hsv)
        img_float = img_blur.astype(np.float32)
        b_f, g_f, r_f = cv2.split(img_float)
        exg = 2 * g_f - r_f - b_f
        exg_norm = cv2.normalize(exg, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        
        _, m1_exg = cv2.threshold(exg_norm, cfg['exg_threshold'], 255, cv2.THRESH_BINARY)
        _, m1_sat = cv2.threshold(s, cfg['sat_threshold_main'], 255, cv2.THRESH_BINARY)
        mask_main = cv2.bitwise_and(m1_exg, m1_sat)

        _, m2_val = cv2.threshold(v, cfg['val_threshold_shine'], 255, cv2.THRESH_BINARY)
        _, m2_sat_lax = cv2.threshold(s, cfg['sat_threshold_shine'], 255, cv2.THRESH_BINARY)
        
        lower_hue = np.array(cfg['hue_range_lower'])
        upper_hue = np.array(cfg['hue_range_upper'])
        m2_hue = cv2.inRange(hsv, lower_hue, upper_hue)

        mask_not_blue = cv2.compare(g_channel, b_channel, cv2.CMP_GT)
        mask_not_red = cv2.compare(g_channel, r_channel, cv2.CMP_GT)

        mask_shine = cv2.bitwise_and(m2_val, m2_sat_lax)
        mask_shine = cv2.bitwise_and(mask_shine, m2_hue)
        mask_shine = cv2.bitwise_and(mask_shine, mask_not_blue)
        mask_shine = cv2.bitwise_and(mask_shine, mask_not_red)

        mask_combined = cv2.bitwise_or(mask_main, mask_shine)

        kernel_open = self._get_structuring_element(cv2.MORPH_ELLIPSE, cfg['morph_open_size'])
        mask_clean = cv2.morphologyEx(mask_combined, cv2.MORPH_OPEN, kernel_open)
        
        kernel_close = self._get_structuring_element(cv2.MORPH_ELLIPSE, cfg['morph_close_size'])
        mask_solid = cv2.morphologyEx(mask_clean, cv2.MORPH_CLOSE, kernel_close)

        contours, _ = cv2.findContours(mask_solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        mask_filtered = np.zeros_like(mask_solid)
        
        for cnt in contours:
            if cv2.contourArea(cnt) > cfg['min_contour_area']:
                cv2.drawContours(mask_filtered, [cnt], -1, 255, -1)

        return self._return_analysis(mask_filtered, img.shape, return_mask)
    
    def analyze_full_station(self, img_matrix: np.ndarray, detections: list, db: Session) -> list:
        """
        Processes all 9 trays in a single call.
        1. Crops each tray based on YOLO coordinates.
        2. Performs color analysis.
        3. Validates against DB thresholds.
        """
        if img_matrix is None or not detections:
            return []

        categories = db.query(FoodCategory).all()
        threshold_map = {c.name.lower(): c.min_threshold for c in categories}
        category_id_map = {c.name.lower(): c.id for c in categories}

        results = []

        for det in detections:
            ingredient = det["ingredient"].lower().strip()
            coords = det["coords"]
            crop = img_matrix[coords["ymin"]:coords["ymax"], coords["xmin"]:coords["xmax"]]
            
            analysis_func = self._analysis_methods.get(ingredient)
            if not analysis_func or crop.size == 0:
                continue

            current_percentage = analysis_func(crop)
            min_threshold = threshold_map.get(ingredient, 60.0)
            is_incident = current_percentage < min_threshold
            
            results.append({
                "category_id": category_id_map.get(ingredient),
                "ingredient": ingredient,
                "ai_percentage": current_percentage,
                "min_threshold": min_threshold,
                "ai_status": "FAIL" if is_incident else "PASS",
                "confidence_yolo": det["confidence"],
                "coords": coords
            })

        return results
