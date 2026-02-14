"""
Módulo de Recolección de Datos
==============================
Sistema completo para capturar y almacenar toda la información
de MediaPipe y métricas de atención para análisis posterior.

Formatos de salida:
- CSV: Para análisis en Excel/pandas
- JSON: Para estructura completa con landmarks
- SQLite: Para consultas y análisis avanzado
"""

import csv
import json
import sqlite3
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from collections import deque
import threading
import queue
import time

try:
    from .config import AttentionLevel, MediaPipeLandmarks
    from .metrics import FrameMetrics, TemporalMetrics
    from .classifier import AttentionScore
except ImportError:
    from config import AttentionLevel, MediaPipeLandmarks
    from metrics import FrameMetrics, TemporalMetrics
    from classifier import AttentionScore


@dataclass
class CompleteFrameData:
    """
    Estructura completa de datos por frame.
    Incluye toda la información capturada.
    """
    # Identificación
    frame_id: int
    timestamp: float
    datetime_str: str
    session_id: str
    
    # Clasificación de atención
    attention_score: float
    attention_level: str
    attention_confidence: float
    is_concentrated: bool
    
    # Métricas oculares
    ear_left: float
    ear_right: float
    ear_avg: float
    eye_opening_left: float
    eye_opening_right: float
    eye_opening_avg: float
    is_blink: bool
    blink_count_total: int
    
    # Métricas temporales
    perclos: float
    blinks_per_minute: float
    
    # Pose de cabeza
    head_yaw: float
    head_pitch: float
    head_roll: float
    
    # Mirada
    gaze_x: float
    gaze_y: float
    gaze_focus_ratio: float
    gaze_dispersion: float
    
    # Boca/Fatiga
    mar: float
    is_yawn: bool
    yawn_count_total: int
    
    # Scores individuales de métricas (0-1)
    score_ear: float
    score_perclos: float
    score_blink_rate: float
    score_head_yaw: float
    score_head_pitch: float
    score_gaze_focus: float
    score_gaze_dispersion: float
    score_eye_opening: float
    score_mar: float
    
    # Landmarks (opcional, puede ser muy grande)
    landmarks_json: Optional[str] = None


class DataCollector:
    """
    Recolector principal de datos.
    Maneja múltiples formatos de salida y escritura asíncrona.
    """
    
    def __init__(self, 
                 output_dir: str = "data_collection",
                 session_name: str = None,
                 save_csv: bool = True,
                 save_json: bool = True,
                 save_sqlite: bool = True,
                 save_landmarks: bool = False,
                 buffer_size: int = 100):
        """
        Args:
            output_dir: Directorio para guardar datos
            session_name: Nombre de la sesión (auto-generado si None)
            save_csv: Guardar en formato CSV
            save_json: Guardar en formato JSON
            save_sqlite: Guardar en SQLite
            save_landmarks: Incluir landmarks crudos (aumenta tamaño)
            buffer_size: Tamaño del buffer antes de escribir a disco
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Generar nombre de sesión
        if session_name is None:
            session_name = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_id = session_name
        
        # Configuración
        self.save_csv = save_csv
        self.save_json = save_json
        self.save_sqlite = save_sqlite
        self.save_landmarks = save_landmarks
        self.buffer_size = buffer_size
        
        # Estado
        self.frame_count = 0
        self.blink_count = 0
        self.yawn_count = 0
        self.session_start = time.time()
        self.is_running = False
        
        # Buffer de datos
        self.data_buffer: List[CompleteFrameData] = []
        
        # Cola para escritura asíncrona
        self.write_queue: queue.Queue = queue.Queue()
        self.writer_thread: Optional[threading.Thread] = None
        
        # Archivos de salida
        self.csv_file: Optional[Path] = None
        self.json_file: Optional[Path] = None
        self.db_file: Optional[Path] = None
        self.db_conn: Optional[sqlite3.Connection] = None
        
        # Estadísticas de sesión
        self.stats = {
            'total_frames': 0,
            'concentrated_frames': 0,
            'low_attention_frames': 0,
            'severe_frames': 0,
            'total_blinks': 0,
            'total_yawns': 0,
            'avg_score': 0.0,
            'min_score': 1.0,
            'max_score': 0.0,
            'score_sum': 0.0
        }
        
    def start(self) -> None:
        """Inicia la recolección de datos."""
        self.is_running = True
        self.session_start = time.time()
        
        # Crear archivos
        base_name = f"attention_data_{self.session_id}"
        
        if self.save_csv:
            self.csv_file = self.output_dir / f"{base_name}.csv"
            self._init_csv()
            
        if self.save_json:
            self.json_file = self.output_dir / f"{base_name}.json"
            
        if self.save_sqlite:
            self.db_file = self.output_dir / f"{base_name}.db"
            self._init_sqlite()
        
        # Iniciar thread de escritura
        self.writer_thread = threading.Thread(target=self._writer_loop, daemon=True)
        self.writer_thread.start()
        
        print(f"📊 Recolección de datos iniciada")
        print(f"   Sesión: {self.session_id}")
        print(f"   Directorio: {self.output_dir}")
        
    def _init_csv(self) -> None:
        """Inicializa el archivo CSV con headers."""
        headers = [
            'frame_id', 'timestamp', 'datetime', 'elapsed_seconds',
            'attention_score', 'attention_level', 'is_concentrated',
            'confidence',
            'ear_left', 'ear_right', 'ear_avg',
            'eye_opening_left', 'eye_opening_right', 'eye_opening_avg',
            'is_blink', 'blink_count_total', 'blinks_per_minute',
            'perclos',
            'head_yaw', 'head_pitch', 'head_roll',
            'gaze_x', 'gaze_y', 'gaze_focus_ratio', 'gaze_dispersion',
            'mar', 'is_yawn', 'yawn_count_total',
            'score_ear', 'score_perclos', 'score_blink_rate',
            'score_head_yaw', 'score_head_pitch',
            'score_gaze_focus', 'score_gaze_dispersion',
            'score_eye_opening', 'score_mar'
        ]
        
        with open(self.csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
    
    def _init_sqlite(self) -> None:
        """Inicializa la base de datos SQLite."""
        self.db_conn = sqlite3.connect(str(self.db_file), check_same_thread=False)
        cursor = self.db_conn.cursor()
        
        # Tabla principal de frames
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS frames (
                frame_id INTEGER PRIMARY KEY,
                timestamp REAL,
                datetime TEXT,
                elapsed_seconds REAL,
                session_id TEXT,
                
                -- Clasificación
                attention_score REAL,
                attention_level TEXT,
                is_concentrated INTEGER,
                confidence REAL,
                
                -- Métricas oculares
                ear_left REAL,
                ear_right REAL,
                ear_avg REAL,
                eye_opening_left REAL,
                eye_opening_right REAL,
                eye_opening_avg REAL,
                is_blink INTEGER,
                blink_count_total INTEGER,
                
                -- Métricas temporales
                perclos REAL,
                blinks_per_minute REAL,
                
                -- Pose de cabeza
                head_yaw REAL,
                head_pitch REAL,
                head_roll REAL,
                
                -- Mirada
                gaze_x REAL,
                gaze_y REAL,
                gaze_focus_ratio REAL,
                gaze_dispersion REAL,
                
                -- Boca
                mar REAL,
                is_yawn INTEGER,
                yawn_count_total INTEGER,
                
                -- Scores
                score_ear REAL,
                score_perclos REAL,
                score_blink_rate REAL,
                score_head_yaw REAL,
                score_head_pitch REAL,
                score_gaze_focus REAL,
                score_gaze_dispersion REAL,
                score_eye_opening REAL,
                score_mar REAL
            )
        ''')
        
        # Tabla de landmarks (opcional)
        if self.save_landmarks:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS landmarks (
                    frame_id INTEGER PRIMARY KEY,
                    landmarks_data TEXT,
                    FOREIGN KEY (frame_id) REFERENCES frames(frame_id)
                )
            ''')
        
        # Tabla de sesiones
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                start_time TEXT,
                end_time TEXT,
                duration_seconds REAL,
                total_frames INTEGER,
                avg_attention_score REAL,
                concentrated_percentage REAL,
                low_attention_percentage REAL,
                severe_percentage REAL,
                total_blinks INTEGER,
                total_yawns INTEGER
            )
        ''')
        
        # Índices para consultas rápidas
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_attention_level ON frames(attention_level)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON frames(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_session ON frames(session_id)')
        
        self.db_conn.commit()
    
    def collect(self,
                frame_metrics: FrameMetrics,
                temporal_metrics: TemporalMetrics,
                attention_score: AttentionScore,
                landmarks: np.ndarray = None) -> None:
        """
        Recolecta datos de un frame.
        
        Args:
            frame_metrics: Métricas del frame actual
            temporal_metrics: Métricas temporales
            attention_score: Clasificación de atención
            landmarks: Array de landmarks (opcional)
        """
        if not self.is_running:
            return
        
        self.frame_count += 1
        
        # Actualizar contadores
        if frame_metrics.is_blink:
            self.blink_count += 1
        if frame_metrics.is_yawn:
            self.yawn_count += 1
        
        # Determinar si está concentrado
        is_concentrated = attention_score.level == AttentionLevel.CONCENTRATED
        
        # Crear estructura de datos completa
        data = CompleteFrameData(
            # Identificación
            frame_id=self.frame_count,
            timestamp=frame_metrics.timestamp,
            datetime_str=datetime.now().isoformat(),
            session_id=self.session_id,
            
            # Clasificación
            attention_score=attention_score.overall_score,
            attention_level=attention_score.level.value,
            attention_confidence=attention_score.confidence,
            is_concentrated=is_concentrated,
            
            # Métricas oculares
            ear_left=frame_metrics.ear_left,
            ear_right=frame_metrics.ear_right,
            ear_avg=frame_metrics.ear_avg,
            eye_opening_left=frame_metrics.eye_opening_left,
            eye_opening_right=frame_metrics.eye_opening_right,
            eye_opening_avg=frame_metrics.eye_opening_avg,
            is_blink=frame_metrics.is_blink,
            blink_count_total=self.blink_count,
            
            # Temporales
            perclos=temporal_metrics.perclos,
            blinks_per_minute=temporal_metrics.blinks_per_minute,
            
            # Pose
            head_yaw=frame_metrics.head_yaw,
            head_pitch=frame_metrics.head_pitch,
            head_roll=frame_metrics.head_roll,
            
            # Mirada
            gaze_x=frame_metrics.gaze_x,
            gaze_y=frame_metrics.gaze_y,
            gaze_focus_ratio=temporal_metrics.gaze_focus_ratio,
            gaze_dispersion=temporal_metrics.gaze_dispersion,
            
            # Boca
            mar=frame_metrics.mar,
            is_yawn=frame_metrics.is_yawn,
            yawn_count_total=self.yawn_count,
            
            # Scores individuales
            score_ear=attention_score.metric_scores['ear'].normalized_score,
            score_perclos=attention_score.metric_scores['perclos'].normalized_score,
            score_blink_rate=attention_score.metric_scores['blink_rate'].normalized_score,
            score_head_yaw=attention_score.metric_scores['head_yaw'].normalized_score,
            score_head_pitch=attention_score.metric_scores['head_pitch'].normalized_score,
            score_gaze_focus=attention_score.metric_scores['gaze_focus'].normalized_score,
            score_gaze_dispersion=attention_score.metric_scores['gaze_dispersion'].normalized_score,
            score_eye_opening=attention_score.metric_scores['eye_opening'].normalized_score,
            score_mar=attention_score.metric_scores['mar'].normalized_score,
            
            # Landmarks
            landmarks_json=json.dumps(landmarks.tolist()) if landmarks is not None and self.save_landmarks else None
        )
        
        # Actualizar estadísticas
        self._update_stats(attention_score)
        
        # Agregar al buffer
        self.data_buffer.append(data)
        
        # Si el buffer está lleno, enviar a la cola de escritura
        if len(self.data_buffer) >= self.buffer_size:
            self.write_queue.put(self.data_buffer.copy())
            self.data_buffer.clear()
    
    def _update_stats(self, attention_score: AttentionScore) -> None:
        """Actualiza estadísticas de sesión."""
        self.stats['total_frames'] += 1
        self.stats['score_sum'] += attention_score.overall_score
        self.stats['avg_score'] = self.stats['score_sum'] / self.stats['total_frames']
        self.stats['min_score'] = min(self.stats['min_score'], attention_score.overall_score)
        self.stats['max_score'] = max(self.stats['max_score'], attention_score.overall_score)
        
        if attention_score.level == AttentionLevel.CONCENTRATED:
            self.stats['concentrated_frames'] += 1
        elif attention_score.level == AttentionLevel.LOW_ATTENTION:
            self.stats['low_attention_frames'] += 1
        else:
            self.stats['severe_frames'] += 1
        
        self.stats['total_blinks'] = self.blink_count
        self.stats['total_yawns'] = self.yawn_count
    
    def _writer_loop(self) -> None:
        """Loop de escritura asíncrona."""
        while self.is_running or not self.write_queue.empty():
            try:
                data_batch = self.write_queue.get(timeout=1.0)
                self._write_batch(data_batch)
            except queue.Empty:
                continue
    
    def _write_batch(self, data_batch: List[CompleteFrameData]) -> None:
        """Escribe un lote de datos a los archivos."""
        if self.save_csv:
            self._write_csv_batch(data_batch)
        
        if self.save_sqlite:
            self._write_sqlite_batch(data_batch)
    
    def _write_csv_batch(self, data_batch: List[CompleteFrameData]) -> None:
        """Escribe lote a CSV."""
        with open(self.csv_file, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            for data in data_batch:
                elapsed = data.timestamp - self.session_start
                row = [
                    data.frame_id, data.timestamp, data.datetime_str, elapsed,
                    data.attention_score, data.attention_level, int(data.is_concentrated),
                    data.attention_confidence,
                    data.ear_left, data.ear_right, data.ear_avg,
                    data.eye_opening_left, data.eye_opening_right, data.eye_opening_avg,
                    int(data.is_blink), data.blink_count_total, data.blinks_per_minute,
                    data.perclos,
                    data.head_yaw, data.head_pitch, data.head_roll,
                    data.gaze_x, data.gaze_y, data.gaze_focus_ratio, data.gaze_dispersion,
                    data.mar, int(data.is_yawn), data.yawn_count_total,
                    data.score_ear, data.score_perclos, data.score_blink_rate,
                    data.score_head_yaw, data.score_head_pitch,
                    data.score_gaze_focus, data.score_gaze_dispersion,
                    data.score_eye_opening, data.score_mar
                ]
                writer.writerow(row)
    
    def _write_sqlite_batch(self, data_batch: List[CompleteFrameData]) -> None:
        """Escribe lote a SQLite."""
        cursor = self.db_conn.cursor()
        
        for data in data_batch:
            elapsed = data.timestamp - self.session_start
            cursor.execute('''
                INSERT INTO frames VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?,
                    ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
            ''', (
                data.frame_id, data.timestamp, data.datetime_str, elapsed, data.session_id,
                data.attention_score, data.attention_level, int(data.is_concentrated), data.attention_confidence,
                data.ear_left, data.ear_right, data.ear_avg,
                data.eye_opening_left, data.eye_opening_right, data.eye_opening_avg,
                int(data.is_blink), data.blink_count_total,
                data.perclos, data.blinks_per_minute,
                data.head_yaw, data.head_pitch, data.head_roll,
                data.gaze_x, data.gaze_y, data.gaze_focus_ratio, data.gaze_dispersion,
                data.mar, int(data.is_yawn), data.yawn_count_total,
                data.score_ear, data.score_perclos, data.score_blink_rate,
                data.score_head_yaw, data.score_head_pitch,
                data.score_gaze_focus, data.score_gaze_dispersion,
                data.score_eye_opening, data.score_mar
            ))
            
            if self.save_landmarks and data.landmarks_json:
                cursor.execute(
                    'INSERT INTO landmarks VALUES (?, ?)',
                    (data.frame_id, data.landmarks_json)
                )
        
        self.db_conn.commit()
    
    def stop(self) -> Dict[str, Any]:
        """
        Detiene la recolección y guarda datos finales.
        
        Returns:
            Diccionario con resumen de sesión
        """
        self.is_running = False
        
        # Escribir datos restantes en buffer
        if self.data_buffer:
            self.write_queue.put(self.data_buffer.copy())
            self.data_buffer.clear()
        
        # Esperar a que termine el writer
        if self.writer_thread:
            self.writer_thread.join(timeout=5.0)
        
        # Calcular resumen
        duration = time.time() - self.session_start
        total = self.stats['total_frames']
        
        summary = {
            'session_id': self.session_id,
            'start_time': datetime.fromtimestamp(self.session_start).isoformat(),
            'end_time': datetime.now().isoformat(),
            'duration_seconds': duration,
            'duration_formatted': f"{int(duration // 60)}m {int(duration % 60)}s",
            'total_frames': total,
            'fps_average': total / duration if duration > 0 else 0,
            
            'attention': {
                'avg_score': self.stats['avg_score'],
                'min_score': self.stats['min_score'],
                'max_score': self.stats['max_score'],
                'concentrated_percentage': (self.stats['concentrated_frames'] / total * 100) if total > 0 else 0,
                'low_attention_percentage': (self.stats['low_attention_frames'] / total * 100) if total > 0 else 0,
                'severe_percentage': (self.stats['severe_frames'] / total * 100) if total > 0 else 0,
            },
            
            'events': {
                'total_blinks': self.stats['total_blinks'],
                'total_yawns': self.stats['total_yawns'],
                'blinks_per_minute_avg': (self.stats['total_blinks'] / duration * 60) if duration > 0 else 0,
            },
            
            'files': {
                'csv': str(self.csv_file) if self.csv_file else None,
                'json': str(self.json_file) if self.json_file else None,
                'sqlite': str(self.db_file) if self.db_file else None,
            }
        }
        
        # Guardar resumen en JSON
        if self.save_json:
            with open(self.json_file, 'w', encoding='utf-8') as f:
                json.dump(summary, f, indent=2, ensure_ascii=False)
        
        # Guardar sesión en SQLite
        if self.save_sqlite and self.db_conn:
            cursor = self.db_conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                self.session_id,
                summary['start_time'],
                summary['end_time'],
                duration,
                total,
                self.stats['avg_score'],
                summary['attention']['concentrated_percentage'],
                summary['attention']['low_attention_percentage'],
                summary['attention']['severe_percentage'],
                self.stats['total_blinks'],
                self.stats['total_yawns']
            ))
            self.db_conn.commit()
            self.db_conn.close()
        
        # Imprimir resumen
        print("\n" + "="*60)
        print("📊 RESUMEN DE RECOLECCIÓN DE DATOS")
        print("="*60)
        print(f"Sesión: {self.session_id}")
        print(f"Duración: {summary['duration_formatted']}")
        print(f"Frames totales: {total:,}")
        print(f"FPS promedio: {summary['fps_average']:.1f}")
        print("-"*60)
        print("ATENCIÓN:")
        print(f"  Score promedio: {self.stats['avg_score']*100:.1f}%")
        print(f"  Concentrado: {summary['attention']['concentrated_percentage']:.1f}%")
        print(f"  Baja atención: {summary['attention']['low_attention_percentage']:.1f}%")
        print(f"  Severo: {summary['attention']['severe_percentage']:.1f}%")
        print("-"*60)
        print("EVENTOS:")
        print(f"  Parpadeos: {self.stats['total_blinks']}")
        print(f"  Bostezos: {self.stats['total_yawns']}")
        print("-"*60)
        print("ARCHIVOS GENERADOS:")
        if self.csv_file:
            print(f"  CSV: {self.csv_file}")
        if self.json_file:
            print(f"  JSON: {self.json_file}")
        if self.db_file:
            print(f"  SQLite: {self.db_file}")
        print("="*60)
        
        return summary
    
    def get_realtime_stats(self) -> Dict[str, Any]:
        """Obtiene estadísticas en tiempo real."""
        total = self.stats['total_frames']
        elapsed = time.time() - self.session_start
        
        return {
            'frames': total,
            'elapsed': elapsed,
            'fps': total / elapsed if elapsed > 0 else 0,
            'avg_score': self.stats['avg_score'],
            'concentrated_pct': (self.stats['concentrated_frames'] / total * 100) if total > 0 else 0,
            'blinks': self.stats['total_blinks'],
            'yawns': self.stats['total_yawns']
        }


class LandmarkRecorder:
    """
    Grabador especializado de landmarks para análisis detallado.
    Guarda todos los 478 puntos de MediaPipe.
    """
    
    def __init__(self, output_dir: str = "landmarks_data", session_name: str = None):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        if session_name is None:
            session_name = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_id = session_name
        
        self.landmarks_file = self.output_dir / f"landmarks_{session_name}.npz"
        self.landmarks_buffer: List[np.ndarray] = []
        self.timestamps: List[float] = []
        self.attention_levels: List[str] = []
        
    def record(self, landmarks: np.ndarray, timestamp: float, attention_level: str) -> None:
        """Graba landmarks de un frame."""
        self.landmarks_buffer.append(landmarks.copy())
        self.timestamps.append(timestamp)
        self.attention_levels.append(attention_level)
    
    def save(self) -> str:
        """Guarda todos los landmarks en formato numpy comprimido."""
        if not self.landmarks_buffer:
            return None
        
        np.savez_compressed(
            self.landmarks_file,
            landmarks=np.array(self.landmarks_buffer),
            timestamps=np.array(self.timestamps),
            attention_levels=np.array(self.attention_levels),
            session_id=self.session_id
        )
        
        print(f"💾 Landmarks guardados: {self.landmarks_file}")
        print(f"   Frames: {len(self.landmarks_buffer)}")
        print(f"   Tamaño: {self.landmarks_file.stat().st_size / 1024 / 1024:.2f} MB")
        
        return str(self.landmarks_file)
    
    @staticmethod
    def load(filepath: str) -> Dict[str, np.ndarray]:
        """Carga landmarks desde archivo."""
        data = np.load(filepath, allow_pickle=True)
        return {
            'landmarks': data['landmarks'],
            'timestamps': data['timestamps'],
            'attention_levels': data['attention_levels'],
            'session_id': str(data['session_id'])
        }