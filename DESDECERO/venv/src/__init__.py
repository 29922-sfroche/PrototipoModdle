"""
Sistema de Monitoreo de Atención
================================

Módulos:
- config: Configuración y umbrales científicos
- metrics: Cálculo de métricas de atención
- classifier: Clasificación de niveles de atención
- main: Aplicación principal

Referencias científicas:
- Soukupová & Čech (2016): Real-Time Eye Blink Detection using Facial Landmarks
- U.S. DOT (1998): PERCLOS Drowsiness Monitoring Standard
- Bentivoglio et al. (1997): Normal Blink Rate Analysis
- Yang et al. (2018): Head Pose Estimation for Attention Detection
- Krejtz et al. (2019): Gaze Behavior Analysis
- Abtahi et al. (2014): Yawn Detection via MAR
"""

from .config import Thresholds, ProcessingConfig, AttentionLevel, MediaPipeLandmarks
from .metrics import MetricsCalculator, FrameMetrics, TemporalMetrics
from .classifier import AttentionClassifier, AttentionScore

__version__ = '1.0.0'
__author__ = 'Attention Monitor System'

__all__ = [
    'Thresholds',
    'ProcessingConfig', 
    'AttentionLevel',
    'MediaPipeLandmarks',
    'MetricsCalculator',
    'FrameMetrics',
    'TemporalMetrics',
    'AttentionClassifier',
    'AttentionScore'
]