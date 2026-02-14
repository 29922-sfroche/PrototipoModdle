# Sistema Profesional de Monitoreo de Atención

Sistema de medición de atención en tiempo real usando MediaPipe Face Mesh con umbrales científicamente validados.

## 🎯 Características

- **Detección de 478 landmarks faciales** incluyendo iris
- **9 métricas de atención** con umbrales basados en literatura científica
- **Clasificación en 3 niveles**: Concentrado, Baja Atención, Desconcentración Severa
- **Dashboard en tiempo real** con visualización de métricas
- **Logging automático** de sesiones para análisis posterior
- **Calibración automática** de mirada

## 📊 Métricas Implementadas

| Métrica | Descripción | Referencia |
|---------|-------------|------------|
| EAR (Eye Aspect Ratio) | Apertura de ojos | Soukupová & Čech (2016) |
| PERCLOS | % tiempo ojos cerrados | U.S. DOT (1998) |
| Parpadeos/min | Frecuencia de parpadeo | Bentivoglio et al. (1997) |
| Head Yaw | Rotación horizontal | Yang et al. (2018) |
| Head Pitch | Inclinación vertical | Yang et al. (2018) |
| Gaze Focus | Fijación de mirada | Krejtz et al. (2019) |
| Gaze Dispersion | Variabilidad de mirada | Syed et al. (2021) |
| Eye Opening | Apertura normalizada | Syed et al. (2021) |
| MAR (Mouth Aspect Ratio) | Detección de bostezos | Abtahi et al. (2014) |

## 🔬 Umbrales Científicos

### EAR (Eye Aspect Ratio)
```
Concentrado:     EAR > 0.27
Baja Atención:   0.21 - 0.26
Severo:          < 0.20
```

### PERCLOS (% tiempo ojos cerrados)
```
Concentrado:     < 15%
Baja Atención:   15-30%
Severo:          > 30%
```

### Parpadeos por Minuto
```
Concentrado:     8-15 bpm
Baja Atención:   16-25 bpm
Severo:          > 25 bpm
```

### Head Pose (Yaw/Pitch)
```
Yaw:  < 10° (concentrado), 10-20° (bajo), > 20° (severo)
Pitch: < 10° (concentrado), 10-15° (bajo), > 15° (severo)
```

### Gaze Metrics
```
Focus:      > 70% (concentrado), 50-70% (bajo), < 50% (severo)
Dispersión: < 15px² (concentrado), 15-30px² (bajo), > 30px² (severo)
```

### MAR (Mouth Aspect Ratio)
```
Normal:          < 0.60
Baja Atención:   0.60 - 0.75
Bostezo:         > 0.75
```

## 🚀 Instalación

```bash
# Clonar/copiar el proyecto
cd attention_monitor

# Instalar dependencias
pip install mediapipe opencv-python numpy scipy

# Ejecutar
python src/main.py
```

## 💻 Uso

### Ejecución Básica
```bash
python src/main.py
```

### Con Parámetros
```bash
python src/main.py --camera 0 --width 1280 --height 720
```

### Opciones Disponibles
```
--camera              Índice de cámara (default: 0)
--width               Ancho del frame (default: 640)
--height              Alto del frame (default: 480)
--detection-confidence  Confianza detección (default: 0.7)
--tracking-confidence   Confianza tracking (default: 0.7)
```

## ⌨️ Controles

| Tecla | Acción |
|-------|--------|
| `q` | Salir del programa |
| `d` | Alternar modo debug (visualiza landmarks) |
| `r` | Reset de calibración de mirada |
| `s` | Guardar snapshot de sesión |

## 📁 Estructura del Proyecto

```
attention_monitor/
├── src/
│   ├── __init__.py      # Paquete principal
│   ├── config.py        # Umbrales y configuración
│   ├── metrics.py       # Cálculo de métricas
│   ├── classifier.py    # Clasificación de atención
│   └── main.py          # Aplicación principal
├── README.md
└── requirements.txt
```

## 📈 Arquitectura del Sistema

```
┌─────────────────────────────────────────────────────────────────┐
│                         PIPELINE                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌──────────┐    ┌───────────────┐    ┌──────────────────────┐  │
│  │  Cámara  │ -> │ MediaPipe     │ -> │ MetricsCalculator    │  │
│  │  (BGR)   │    │ Face Mesh     │    │ (478 landmarks)      │  │
│  └──────────┘    │ (refine=True) │    └──────────────────────┘  │
│                  └───────────────┘              │                │
│                                                 │                │
│                                                 ▼                │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                 Métricas por Frame                        │   │
│  │  • EAR (ojos)        • Gaze position                      │   │
│  │  • MAR (boca)        • Head pose (yaw, pitch, roll)       │   │
│  │  • Eye opening       • Blink detection                    │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                │                                 │
│                                ▼                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              Métricas Temporales                          │   │
│  │  • PERCLOS (60s)     • Gaze dispersion (30 frames)        │   │
│  │  • Blink rate        • Gaze focus ratio                   │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                │                                 │
│                                ▼                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              AttentionClassifier                          │   │
│  │  • Normalización de métricas (0-1)                        │   │
│  │  • Score ponderado compuesto                              │   │
│  │  • Clasificación: CONCENTRATED / LOW / SEVERE             │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                │                                 │
│                                ▼                                 │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              Dashboard + Logging                          │   │
│  │  • Visualización en tiempo real                           │   │
│  │  • Historial de scores                                    │   │
│  │  • Export JSON de sesión                                  │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## 🔧 Personalización

### Modificar Umbrales
Editar `src/config.py`:

```python
@dataclass(frozen=True)
class Thresholds:
    EAR_CONCENTRATED: float = 0.27  # Ajustar aquí
    EAR_LOW_ATTENTION: float = 0.21
    # ...
```

### Modificar Pesos
Ajustar la importancia de cada métrica:

```python
ATTENTION_WEIGHTS: Dict[str, float] = {
    'ear': 0.15,        # Peso para EAR
    'perclos': 0.20,    # Peso para PERCLOS
    # ...
}
```

## 📚 Referencias Científicas

1. **Soukupová, T., & Čech, J. (2016)**. Real-Time Eye Blink Detection using Facial Landmarks. *21st Computer Vision Winter Workshop*.

2. **U.S. Department of Transportation (1998)**. PERCLOS: A Valid Psychophysiological Measure of Alertness. *Federal Highway Administration*.

3. **Bentivoglio, A. R., et al. (1997)**. Analysis of blink rate patterns in normal subjects. *Movement Disorders*.

4. **Yang, M., et al. (2018)**. Head Pose Estimation Based on Facial Feature Points. *IEEE Access*.

5. **Krejtz, K., et al. (2019)**. Eye Tracking in Human-Computer Interaction and Usability Research. *Universal Access in the Information Society*.

6. **Syed, S., et al. (2021)**. Driver Drowsiness Detection Using Eye-Based Features. *IEEE Transactions*.

7. **Abtahi, S., et al. (2014)**. YawDD: A Yawning Detection Dataset. *ACM Multimedia*.

## 📄 Licencia

MIT License

## 🤝 Contribuciones

Las contribuciones son bienvenidas. Por favor, abre un issue para discutir cambios mayores.