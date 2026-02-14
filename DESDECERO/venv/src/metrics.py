"""
================================================================================
METRICS.PY - CÁLCULO DE MÉTRICAS (VERSIÓN MEJORADA)
================================================================================

MEJORAS:
1. Calibración automática de EAR en los primeros 3 segundos
2. Detección inteligente de BOSTEZO vs HABLA
3. Suavizado de métricas para evitar fluctuaciones
================================================================================
"""

import numpy as np
import cv2
from collections import deque
import time

import config


class MetricsCalculator:
    """
    Calcula métricas de atención con calibración automática.
    """
    
    def __init__(self):
        # Buffers temporales
        self.buffer_ear = deque(maxlen=config.BUFFER_SIZE)
        self.buffer_parpadeos = deque(maxlen=config.BUFFER_SIZE)
        self.buffer_gaze = deque(maxlen=config.BUFFER_SIZE)
        self.buffer_timestamps = deque(maxlen=config.BUFFER_SIZE)
        
        # Detección de parpadeos
        self.frames_bajo_umbral = 0
        self.total_parpadeos = 0
        
        # CALIBRACIÓN DE EAR
        self.calibracion_completa = False
        self.ear_calibracion = []
        self.ear_base = 0.30  # Valor por defecto
        self.ear_umbral_concentrado = config.EAR_CONCENTRADO
        self.ear_umbral_bajo = config.EAR_BAJO_MIN
        self.ear_umbral_severo = config.EAR_SEVERO
        
        # DETECCIÓN DE BOSTEZO VS HABLA
        self.mar_buffer = deque(maxlen=60)  # 2 segundos
        self.mar_alto_inicio = None  # Timestamp cuando MAR empezó alto
        self.total_bostezos = 0
        
        # Calibración de mirada
        self.gaze_centro = None
        self.frames_calibracion_gaze = []
        
        # Suavizado
        self.buffer_yaw = deque(maxlen=7)
        self.buffer_pitch = deque(maxlen=7)
        self.buffer_ear_suave = deque(maxlen=5)
    
    def calcular_distancia(self, p1, p2):
        """Distancia euclidiana."""
        return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)
    
    def calcular_ear(self, landmarks, indices_ojo):
        """
        Eye Aspect Ratio (Soukupová & Čech, 2016).
        """
        try:
            p1 = landmarks[indices_ojo[0]][:2]
            p2 = landmarks[indices_ojo[1]][:2]
            p3 = landmarks[indices_ojo[2]][:2]
            p4 = landmarks[indices_ojo[3]][:2]
            p5 = landmarks[indices_ojo[4]][:2]
            p6 = landmarks[indices_ojo[5]][:2]
            
            vertical_1 = self.calcular_distancia(p2, p6)
            vertical_2 = self.calcular_distancia(p3, p5)
            horizontal = self.calcular_distancia(p1, p4)
            
            if horizontal < 1e-6:
                return 0.30
            
            return (vertical_1 + vertical_2) / (2.0 * horizontal)
        except:
            return 0.30
    
    def calibrar_ear(self, ear):
        """
        Calibra el EAR base del usuario en los primeros frames.
        """
        if self.calibracion_completa:
            return
        
        self.ear_calibracion.append(ear)
        
        if len(self.ear_calibracion) >= config.EAR_CALIBRACION_FRAMES:
            # Calcular EAR base (promedio de los valores más altos)
            valores_ordenados = sorted(self.ear_calibracion, reverse=True)
            top_valores = valores_ordenados[:int(len(valores_ordenados) * 0.7)]
            self.ear_base = np.mean(top_valores)
            
            # Calcular umbrales personalizados
            self.ear_umbral_concentrado = self.ear_base * config.EAR_CONCENTRADO_PCT
            self.ear_umbral_bajo = self.ear_base * config.EAR_BAJO_PCT
            self.ear_umbral_severo = self.ear_base * config.EAR_SEVERO_PCT
            
            self.calibracion_completa = True
            print(f"\n  ✓ Calibración EAR completa:")
            print(f"    EAR base: {self.ear_base:.3f}")
            print(f"    Umbral concentrado: > {self.ear_umbral_concentrado:.3f}")
            print(f"    Umbral bajo: {self.ear_umbral_severo:.3f} - {self.ear_umbral_concentrado:.3f}")
            print(f"    Umbral severo: < {self.ear_umbral_severo:.3f}\n")
    
    def calcular_mar(self, landmarks):
        """Mouth Aspect Ratio."""
        try:
            top = landmarks[config.BOCA_SUPERIOR][:2]
            bottom = landmarks[config.BOCA_INFERIOR][:2]
            left = landmarks[config.BOCA_IZQUIERDA][:2]
            right = landmarks[config.BOCA_DERECHA][:2]
            
            vertical = self.calcular_distancia(top, bottom)
            horizontal = self.calcular_distancia(left, right)
            
            if horizontal < 1e-6:
                return 0.30
            
            return vertical / horizontal
        except:
            return 0.30
    
    def detectar_bostezo(self, mar, timestamp):
        """
        Detecta bostezo vs habla.
        
        BOSTEZO: MAR > 0.75 durante > 1.5 segundos
        HABLA: MAR varía rápidamente, nunca se mantiene muy alto
        """
        self.mar_buffer.append((timestamp, mar))
        
        es_bostezo = False
        
        if mar > config.MAR_BOSTEZO_UMBRAL:
            if self.mar_alto_inicio is None:
                self.mar_alto_inicio = timestamp
            else:
                duracion = timestamp - self.mar_alto_inicio
                if duracion >= config.MAR_BOSTEZO_DURACION:
                    es_bostezo = True
                    self.total_bostezos += 1
                    self.mar_alto_inicio = None  # Reset
        else:
            self.mar_alto_inicio = None
        
        return es_bostezo
    
    def calcular_apertura_ocular(self, landmarks, indices_ojo):
        """Apertura normalizada del ojo."""
        try:
            puntos = [landmarks[i][:2] for i in indices_ojo]
            xs = [p[0] for p in puntos]
            ys = [p[1] for p in puntos]
            
            ancho = max(xs) - min(xs)
            alto = max(ys) - min(ys)
            
            if ancho < 1e-6:
                return 0.30
            
            return alto / ancho
        except:
            return 0.30
    
    def calcular_pose_cabeza(self, landmarks, ancho_imagen, alto_imagen):
        """Estima pose de cabeza con suavizado."""
        try:
            puntos_2d = np.array([
                landmarks[config.POSE_NARIZ][:2],
                landmarks[config.POSE_OJO_DER][:2],
                landmarks[config.POSE_OJO_IZQ][:2],
                landmarks[config.POSE_BOCA_DER][:2],
                landmarks[config.POSE_BOCA_IZQ][:2],
                landmarks[config.POSE_MENTON][:2]
            ], dtype=np.float64)
            
            puntos_3d = np.array([
                (0.0, 0.0, 0.0),
                (225.0, 170.0, -135.0),
                (-225.0, 170.0, -135.0),
                (150.0, -150.0, -125.0),
                (-150.0, -150.0, -125.0),
                (0.0, -330.0, -65.0)
            ], dtype=np.float64)
            
            focal = ancho_imagen
            centro = (ancho_imagen / 2, alto_imagen / 2)
            matriz_camara = np.array([
                [focal, 0, centro[0]],
                [0, focal, centro[1]],
                [0, 0, 1]
            ], dtype=np.float64)
            
            dist_coeffs = np.zeros((4, 1))
            
            exito, rot_vec, trans_vec = cv2.solvePnP(
                puntos_3d, puntos_2d, matriz_camara, dist_coeffs,
                flags=cv2.SOLVEPNP_ITERATIVE
            )
            
            if not exito:
                return 0.0, 0.0, 0.0
            
            rot_mat, _ = cv2.Rodrigues(rot_vec)
            pose_mat = cv2.hconcat([rot_mat, trans_vec])
            _, _, _, _, _, _, euler = cv2.decomposeProjectionMatrix(pose_mat)
            
            pitch = float(euler[0][0])
            yaw = float(euler[1][0])
            roll = float(euler[2][0])
            
            # Suavizado
            self.buffer_yaw.append(yaw)
            self.buffer_pitch.append(pitch)
            
            return np.mean(self.buffer_yaw), np.mean(self.buffer_pitch), roll
        except:
            return 0.0, 0.0, 0.0
    
    def calcular_posicion_mirada(self, landmarks, ancho, alto):
        """Posición de mirada usando iris."""
        try:
            if len(landmarks) > 473:
                iris_izq = landmarks[config.IRIS_IZQUIERDO_CENTRO][:2]
                iris_der = landmarks[config.IRIS_DERECHO_CENTRO][:2]
            else:
                iris_izq = landmarks[config.OJO_IZQUIERDO[0]][:2]
                iris_der = landmarks[config.OJO_DERECHO[0]][:2]
            
            gaze_x = (iris_izq[0] + iris_der[0]) / 2
            gaze_y = (iris_izq[1] + iris_der[1]) / 2
            
            return gaze_x / ancho if ancho > 0 else 0.5, gaze_y / alto if alto > 0 else 0.5
        except:
            return 0.5, 0.5
    
    def detectar_parpadeo(self, ear):
        """Detecta parpadeos usando EAR calibrado."""
        umbral = self.ear_umbral_bajo if self.calibracion_completa else config.EAR_BAJO_MIN
        
        es_parpadeo = False
        
        if ear < umbral:
            self.frames_bajo_umbral += 1
        else:
            if self.frames_bajo_umbral >= config.FRAMES_PARPADEO:
                es_parpadeo = True
                self.total_parpadeos += 1
            self.frames_bajo_umbral = 0
        
        return es_parpadeo
    
    def procesar_frame(self, landmarks, ancho, alto, timestamp=None):
        """
        Procesa un frame completo.
        """
        if timestamp is None:
            timestamp = time.time()
        
        # EAR
        ear_izq = self.calcular_ear(landmarks, config.OJO_IZQUIERDO)
        ear_der = self.calcular_ear(landmarks, config.OJO_DERECHO)
        ear = (ear_izq + ear_der) / 2
        
        # Suavizar EAR
        self.buffer_ear_suave.append(ear)
        ear_suave = np.mean(self.buffer_ear_suave)
        
        # Calibrar si no está completo
        self.calibrar_ear(ear)
        
        # MAR y detección de bostezo
        mar = self.calcular_mar(landmarks)
        es_bostezo = self.detectar_bostezo(mar, timestamp)
        
        # Apertura ocular
        apertura_izq = self.calcular_apertura_ocular(landmarks, config.OJO_IZQUIERDO)
        apertura_der = self.calcular_apertura_ocular(landmarks, config.OJO_DERECHO)
        apertura = (apertura_izq + apertura_der) / 2
        
        # Pose
        yaw, pitch, roll = self.calcular_pose_cabeza(landmarks, ancho, alto)
        
        # Mirada
        gaze_x, gaze_y = self.calcular_posicion_mirada(landmarks, ancho, alto)
        
        # Parpadeo
        es_parpadeo = self.detectar_parpadeo(ear_suave)
        
        # Buffers
        self.buffer_ear.append((timestamp, ear_suave))
        self.buffer_parpadeos.append((timestamp, es_parpadeo))
        self.buffer_gaze.append((timestamp, gaze_x, gaze_y))
        self.buffer_timestamps.append(timestamp)
        
        # Calibrar mirada
        if len(self.frames_calibracion_gaze) < 30:
            self.frames_calibracion_gaze.append((gaze_x, gaze_y))
            if len(self.frames_calibracion_gaze) == 30:
                self.gaze_centro = (
                    np.mean([p[0] for p in self.frames_calibracion_gaze]),
                    np.mean([p[1] for p in self.frames_calibracion_gaze])
                )
        
        # Métricas temporales
        metricas_temporales = self.calcular_metricas_temporales(timestamp)
        
        return {
            'timestamp': timestamp,
            'ear': ear_suave,
            'ear_raw': ear,
            'ear_base': self.ear_base,
            'calibrado': self.calibracion_completa,
            'mar': mar,
            'apertura': apertura,
            'yaw': yaw,
            'pitch': pitch,
            'roll': roll,
            'gaze_x': gaze_x,
            'gaze_y': gaze_y,
            'es_parpadeo': es_parpadeo,
            'es_bostezo': es_bostezo,
            'total_parpadeos': self.total_parpadeos,
            'total_bostezos': self.total_bostezos,
            **metricas_temporales
        }
    
    def calcular_metricas_temporales(self, timestamp):
        """PERCLOS, parpadeos/min, foco, dispersión."""
        ventana_inicio = timestamp - config.VENTANA_PERCLOS
        
        # PERCLOS con umbral calibrado
        umbral_cerrado = self.ear_umbral_bajo if self.calibracion_completa else config.EAR_BAJO_MIN
        ear_reciente = [(t, e) for t, e in self.buffer_ear if t > ventana_inicio]
        if ear_reciente:
            ojos_cerrados = sum(1 for _, e in ear_reciente if e < umbral_cerrado)
            perclos = ojos_cerrados / len(ear_reciente)
        else:
            perclos = 0.0
        
        # Parpadeos/min
        parpadeos_recientes = [(t, p) for t, p in self.buffer_parpadeos if t > ventana_inicio]
        parpadeos_min = sum(1 for _, p in parpadeos_recientes if p)
        
        tiempo_real = min(timestamp - self.buffer_timestamps[0] if self.buffer_timestamps else 0, 60)
        if 0 < tiempo_real < 60:
            parpadeos_min = (parpadeos_min / tiempo_real) * 60
        
        # Gaze focus
        gaze_reciente = [(t, x, y) for t, x, y in self.buffer_gaze if t > timestamp - 1]
        if gaze_reciente and self.gaze_centro:
            cx, cy = self.gaze_centro
            enfocados = sum(1 for _, x, y in gaze_reciente if abs(x - cx) < 0.18 and abs(y - cy) < 0.18)
            gaze_focus = enfocados / len(gaze_reciente)
        else:
            gaze_focus = 1.0
        
        # Dispersión
        if len(gaze_reciente) > 1:
            xs = [x for _, x, y in gaze_reciente]
            ys = [y for _, x, y in gaze_reciente]
            dispersion = (np.var(xs) + np.var(ys)) * 1000
        else:
            dispersion = 0.0
        
        return {
            'perclos': perclos,
            'parpadeos_min': parpadeos_min,
            'gaze_focus': gaze_focus,
            'gaze_dispersion': dispersion
        }