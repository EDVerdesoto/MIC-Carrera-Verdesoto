import base64
import os
import cv2
import requests
import secrets
import numpy as np
from datetime import datetime
from pycognito import Cognito
from dotenv import load_dotenv


class VideoService:
    def __init__(self):
        load_dotenv()
        self.client_id = os.getenv("GRITSEE_CLIENT_ID")
        self.user_pool_id = os.getenv("GRITSEE_USER_POOL_ID")
        self.username = os.getenv("GRITSEE_USER")
        self.password = os.getenv("GRITSEE_PASS")
        self.region = os.getenv("GRITSEE_REGION", "us-east-1")
        self.api_url = os.getenv("GRITSEE_API_URL")
        self._token = None
        self._recent_seconds_by_video = {}
        
    def _get_headers(self):
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "x-apollo-operation-name": "ListOrders"
        }

    def _authenticate_cognito(self):
        try:
            u = Cognito(
                user_pool_id=self.user_pool_id,
                client_id=self.client_id,
                username=self.username,
                user_pool_region=self.region
            )
            u.authenticate(password=self.password)
            self._token = u.id_token
            return True
        except Exception as e:
            print(f"Authentication error: {e}")
            return False

    def get_video_url_from_api(self, station_config, fecha: str, hora: int):
        if not self._token and not self._authenticate_cognito(): return None
            
        fecha_dt = datetime.strptime(fecha, "%Y-%m-%d")
        search_query = fecha_dt.strftime("%m/%d")

        offset = 0
        limit_pages = 5
        best_match = None
        min_diff = float('inf')

        while offset < (limit_pages * 20):
            payload = {
                "operationName": "ListOrders",
                "variables": {
                    "locationId": station_config.gritsee_location_id, 
                    "searchQuery": search_query, 
                    "offset": offset
                },
                "query": """
                query ListOrders($locationId: ID!, $searchQuery: String, $offset: Int) {
                  location(id: $locationId) {
                    orders(query: {filter: {searchQuery: $searchQuery}, pagination: {offset: $offset}}) {
                      stationVideos {
                        stationName
                        videoUrl
                      }
                    }
                  }
                }"""
            }

            try:
                response = requests.post(self.api_url, json=payload, headers=self._get_headers())
                data = response.json()
                orders = data.get('data', {}).get('location', {}).get('orders', [])

                if not orders: 
                    break

                for order in orders:
                    for video in order.get('stationVideos', []):
                        if video.get('stationName') == station_config.gritsee_station_name:
                            url = video.get('videoUrl', '')
                            
                            try:
                                time_part = url.split(f"{fecha}.")[1].split('.')[0]
                                h_vid, m_vid = map(int, time_part.split('-')[:2])
                                
                                total_min_target = hora * 60
                                total_min_video = (h_vid * 60) + m_vid
                                diff = total_min_target - total_min_video

                                if -5 <= diff <= 15 and abs(diff) < min_diff:
                                    min_diff = abs(diff)
                                    best_match = url
                            except (IndexError, ValueError, AttributeError):
                                continue
                
                if best_match: break
                
                offset += 20

            except Exception as e:
                print(f"Error in page {offset}: {e}")
                break

        return best_match

    def _pick_random_second(self, duration_sec: float, avoid_seconds=None, edge_margin: int = 0, min_gap: int = 90):
        min_second = edge_margin
        max_second = max(min_second, int(duration_sec) - edge_margin)
        avoid_seconds = avoid_seconds or []

        if max_second <= min_second:
            return min_second

        candidate_count = max_second - min_second + 1
        for _ in range(min(25, candidate_count)):
            candidate = min_second + secrets.randbelow(candidate_count)
            if all(abs(candidate - tried) >= min_gap for tried in avoid_seconds):
                return candidate

        available = [
            second for second in range(min_second, max_second + 1)
            if all(abs(second - tried) >= min_gap for tried in avoid_seconds)
        ]
        if available:
            return available[secrets.randbelow(len(available))]

        return min_second + secrets.randbelow(candidate_count)

    def _remember_seconds(self, video_url: str, seconds):
        recent = self._recent_seconds_by_video.setdefault(video_url, [])
        recent.extend(seconds)
        self._recent_seconds_by_video[video_url] = recent[-200:]

    def _env_int(self, name: str, default: int):
        try:
            return int(os.getenv(name, str(default)))
        except ValueError:
            print(f"DEBUG: Invalid {name}, using {default}.")
            return default

    def capture_burst_frames(self, video_url: str, burst_size: int = 5, avoid_seconds=None):
        cap = cv2.VideoCapture(video_url)
        if not cap.isOpened(): return []
        
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if total_frames <= 100:
            cap.release()
            return []

        duration_sec = total_frames / fps
        edge_margin = self._env_int("AUDIT_RANDOM_EDGE_MARGIN_SECONDS", 0)
        min_gap = self._env_int("AUDIT_RANDOM_MIN_GAP_SECONDS", 90)
        recent_seconds = self._recent_seconds_by_video.get(video_url, [])
        avoided = list(avoid_seconds or []) + recent_seconds
        burst_results = []
        max_attempts = max(burst_size * 6, 12)

        for _ in range(max_attempts):
            if len(burst_results) >= burst_size:
                break

            random_sec = self._pick_random_second(
                duration_sec,
                avoid_seconds=avoided,
                edge_margin=edge_margin,
                min_gap=min_gap,
            )
            avoided.append(random_sec)
            cap.set(cv2.CAP_PROP_POS_MSEC, random_sec * 1000)

            success, frame = cap.read()
            if success:
                if np.mean(frame) < 5:
                    print(f"DEBUG: Frame {random_sec}s ignored (dark frame)")
                    continue

                burst_results.append((frame, round(random_sec, 2)))

        self._remember_seconds(video_url, [second for _, second in burst_results])
                
        cap.release()
        return burst_results

    def get_frame_as_bytes(self, video_url: str, second: float):
        if not video_url or video_url == "N/A":
            return None
        
        clean_url = video_url.split('#')[0]
        cap = cv2.VideoCapture(clean_url)
        cap.set(cv2.CAP_PROP_POS_MSEC, second * 1000)
        success, frame = cap.read()
        cap.release()

        if success:
            _, buffer = cv2.imencode('.jpg', frame)
            return buffer.tobytes()
        return None

video_service = VideoService()
