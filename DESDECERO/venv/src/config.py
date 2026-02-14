"""
================================================================================
CONFIG.PY - UMBRALES CORREGIDOS PARA DETECCIÓN DE MIRADA
================================================================================

CORRECCIONES:
1. Pitch/Yaw más estrictos - si miras arriba/lado, NO estás concentrado
2. Gaze Focus ahora usa pitch/yaw también (no solo iris)
3. Pesos rebalanceados - la dirección de mirada es MUY importante
================================================================================
"""

# ==============================================================================
# CALIBRACIÓN DE EAR
# ==============================================================================
EAR_CALIBRACION_FRAMES = 90
EAR_CONCENTRADO_PCT = 0.85
EAR_BAJO_PCT = 0.70
EAR_SEVERO_PCT = 0.60

EAR_CONCENTRADO = 0.24
EAR_BAJO_MIN = 0.19
EAR_SEVERO = 0.16

# ==============================================================================
# PERCLOS
# ==============================================================================
PERCLOS_CONCENTRADO = 0.20
PERCLOS_BAJO_MIN = 0.20
PERCLOS_BAJO_MAX = 0.40
PERCLOS_SEVERO = 0.40

# ==============================================================================
# PARPADEOS
# ==============================================================================
BLINK_CONCENTRADO_MIN = 5
BLINK_CONCENTRADO_MAX = 22
BLINK_BAJO_MIN = 23
BLINK_BAJO_MAX = 32
BLINK_SEVERO = 32

# ==============================================================================
# HEAD POSE - AHORA MÁS ESTRICTOS
# Si miras más de 12° hacia arriba/abajo/lados = BAJA ATENCIÓN
# Si miras más de 20° = NO CONCENTRADO
# ==============================================================================
YAW_CONCENTRADO = 12.0       # < 12° = OK (antes 18°)
YAW_BAJO_MIN = 12.0
YAW_BAJO_MAX = 22.0          # 12-22° = Baja atención
YAW_SEVERO = 22.0            # > 22° = No concentrado

PITCH_CONCENTRADO = 12.0     # < 12° = OK (antes 18°)
PITCH_BAJO_MIN = 12.0
PITCH_BAJO_MAX = 20.0        # 12-20° = Baja atención (antes 28°)
PITCH_SEVERO = 20.0          # > 20° = No concentrado

# ==============================================================================
# GAZE - El foco ahora considera la pose de cabeza
# ==============================================================================
GAZE_FOCUS_CONCENTRADO = 0.55
GAZE_FOCUS_BAJO_MIN = 0.35
GAZE_FOCUS_BAJO_MAX = 0.55
GAZE_FOCUS_SEVERO = 0.35

GAZE_DISPERSION_CONCENTRADO = 30.0
GAZE_DISPERSION_BAJO_MIN = 30.0
GAZE_DISPERSION_BAJO_MAX = 60.0
GAZE_DISPERSION_SEVERO = 60.0

# ==============================================================================
# APERTURA OCULAR
# ==============================================================================
EYE_OPENING_CONCENTRADO = 0.26
EYE_OPENING_BAJO_MIN = 0.20
EYE_OPENING_BAJO_MAX = 0.26
EYE_OPENING_SEVERO = 0.20

# ==============================================================================
# MAR - BOSTEZO
# ==============================================================================
MAR_NORMAL = 0.55
MAR_BOSTEZO_UMBRAL = 0.75
MAR_BOSTEZO_DURACION = 1.5

MAR_CONCENTRADO = 0.70
MAR_BAJO_MIN = 0.70
MAR_BAJO_MAX = 0.75
MAR_SEVERO = 0.75

# ==============================================================================
# LANDMARKS
# ==============================================================================
OJO_IZQUIERDO = [362, 385, 387, 263, 373, 380]
OJO_DERECHO = [33, 160, 158, 133, 153, 144]
IRIS_IZQUIERDO_CENTRO = 468
IRIS_DERECHO_CENTRO = 473
BOCA_SUPERIOR = 13
BOCA_INFERIOR = 14
BOCA_IZQUIERDA = 78
BOCA_DERECHA = 308
POSE_NARIZ = 1
POSE_MENTON = 199
POSE_OJO_IZQ = 263
POSE_OJO_DER = 33
POSE_BOCA_IZQ = 291
POSE_BOCA_DER = 61

# ==============================================================================
# PROCESAMIENTO
# ==============================================================================
VENTANA_PERCLOS = 60.0
VENTANA_PARPADEOS = 60.0
VENTANA_GAZE = 30
FRAMES_PARPADEO = 2
FPS_OBJETIVO = 30
BUFFER_SIZE = 1800

# ==============================================================================
# PESOS - AHORA LA POSE ES MUY IMPORTANTE
# Si no miras a la pantalla, no estás concentrado
# ==============================================================================
PESOS = {
    'ear': 0.15,
    'perclos': 0.20,
    'parpadeos': 0.05,
    'yaw': 0.18,            # Subido de 0.10 a 0.18
    'pitch': 0.18,          # Subido de 0.10 a 0.18
    'gaze_focus': 0.10,
    'gaze_dispersion': 0.04,
    'eye_opening': 0.08,
    'mar': 0.02
}