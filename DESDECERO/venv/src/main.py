"""
================================================================================
MAIN.PY - MONITOR DE ATENCIÓN (VERSIÓN CORREGIDA)
================================================================================

CORRECCIONES:
1. Muestra claramente cuando miras fuera de la pantalla
2. Indicador visual de dirección de mirada
3. Pitch/Yaw más estrictos
================================================================================
"""

import cv2
import mediapipe as mp
import numpy as np
import time
import csv
import argparse
from datetime import datetime

import config
from metrics import MetricsCalculator
from classifier import AttentionClassifier


class AttentionMonitor:
    
    def __init__(self, camera=0):
        self.camera = camera
        
        self.mp_face = mp.solutions.face_mesh
        self.face_mesh = self.mp_face.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        self.calculador = MetricsCalculator()
        self.clasificador = AttentionClassifier()
        
        self.timestamp_sesion = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.archivo_csv = f"atencion_{self.timestamp_sesion}.csv"
        self.archivo_txt = f"atencion_{self.timestamp_sesion}.txt"
        
        self.stats = {
            'total_frames': 0,
            'frames_concentrado': 0,
            'frames_baja_atencion': 0,
            'frames_no_concentrado': 0,
            'total_parpadeos': 0,
            'total_bostezos': 0,
            'suma_scores': 0.0
        }
        
        self._iniciar_csv()
    
    def _iniciar_csv(self):
        with open(self.archivo_csv, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Frame', 'Timestamp', 'Hora', 'Segundos',
                'Estado', 'Concentrado', 'Score', 'Mirando_Fuera',
                'EAR', 'EAR_Base', 'Calibrado',
                'PERCLOS_%', 'Parpadeos_min',
                'Yaw', 'Pitch',
                'Gaze_Focus_%', 'Gaze_Dispersion',
                'Apertura_Ocular', 'MAR',
                'Parpadeo', 'Bostezo'
            ])
    
    def _guardar_fila_csv(self, frame_num, timestamp, segundos, resultado, metricas):
        with open(self.archivo_csv, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                frame_num,
                f"{timestamp:.3f}",
                datetime.now().strftime("%H:%M:%S"),
                f"{segundos:.2f}",
                resultado['estado'],
                'SI' if resultado['concentrado'] else 'NO',
                f"{resultado['score']:.1f}",
                'SI' if resultado.get('mirando_fuera', False) else 'NO',
                f"{metricas['ear']:.4f}",
                f"{metricas['ear_base']:.4f}",
                'SI' if metricas['calibrado'] else 'NO',
                f"{metricas['perclos']*100:.2f}",
                f"{metricas['parpadeos_min']:.1f}",
                f"{metricas['yaw']:.2f}",
                f"{metricas['pitch']:.2f}",
                f"{metricas['gaze_focus']*100:.1f}",
                f"{metricas['gaze_dispersion']:.2f}",
                f"{metricas['apertura']:.4f}",
                f"{metricas['mar']:.4f}",
                'SI' if metricas['es_parpadeo'] else 'NO',
                'SI' if metricas['es_bostezo'] else 'NO'
            ])
    
    def _guardar_resumen_txt(self, duracion):
        total = self.stats['total_frames']
        if total == 0:
            return
        
        pct_concentrado = (self.stats['frames_concentrado'] / total) * 100
        pct_baja = (self.stats['frames_baja_atencion'] / total) * 100
        pct_no = (self.stats['frames_no_concentrado'] / total) * 100
        score_promedio = self.stats['suma_scores'] / total
        
        with open(self.archivo_txt, 'w', encoding='utf-8') as f:
            f.write("=" * 70 + "\n")
            f.write("           REPORTE DE SESIÓN DE MONITOREO DE ATENCIÓN\n")
            f.write("=" * 70 + "\n\n")
            
            f.write(f"Fecha/Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Duración: {duracion/60:.1f} minutos ({duracion:.0f} segundos)\n")
            f.write(f"Frames analizados: {total:,}\n\n")
            
            f.write("-" * 50 + "\n")
            f.write("RESULTADO DE CONCENTRACIÓN\n")
            f.write("-" * 50 + "\n\n")
            
            f.write(f"  ✓ CONCENTRADO:       {pct_concentrado:6.1f}%\n")
            f.write(f"  ~ BAJA ATENCIÓN:     {pct_baja:6.1f}%\n")
            f.write(f"  ✗ NO CONCENTRADO:    {pct_no:6.1f}%\n\n")
            
            f.write(f"  Score promedio: {score_promedio:.1f}/100\n\n")
            
            f.write("-" * 50 + "\n")
            f.write("CONCLUSIÓN\n")
            f.write("-" * 50 + "\n\n")
            
            if pct_concentrado >= 70:
                f.write("  ★★★ EXCELENTE\n")
            elif pct_concentrado >= 50:
                f.write("  ★★☆ REGULAR\n")
            else:
                f.write("  ★☆☆ NECESITA MEJORA\n")
            
            f.write("\n" + "=" * 70 + "\n")
    
    def _dibujar_direccion_mirada(self, frame, yaw, pitch):
        """Dibuja un indicador visual de hacia dónde está mirando."""
        h, w = frame.shape[:2]
        
        # Centro del indicador
        cx, cy = w - 60, h - 130
        radio = 35
        
        # Fondo del indicador
        cv2.circle(frame, (cx, cy), radio + 5, (30, 30, 30), -1)
        cv2.circle(frame, (cx, cy), radio, (60, 60, 60), -1)
        
        # Zona "OK" (centro)
        cv2.circle(frame, (cx, cy), 10, (0, 100, 0), -1)
        
        # Calcular posición del punto de mirada
        # Limitar el movimiento al círculo
        max_offset = radio - 5
        
        # Yaw mueve horizontalmente, Pitch mueve verticalmente
        offset_x = int(np.clip(yaw / 30 * max_offset, -max_offset, max_offset))
        offset_y = int(np.clip(-pitch / 25 * max_offset, -max_offset, max_offset))
        
        punto_x = cx + offset_x
        punto_y = cy + offset_y
        
        # Color según si está en zona OK
        distancia = np.sqrt(offset_x**2 + offset_y**2)
        if distancia < 12:
            color_punto = (0, 255, 0)  # Verde - OK
        elif distancia < 20:
            color_punto = (0, 200, 255)  # Naranja - Medio
        else:
            color_punto = (0, 0, 255)  # Rojo - Fuera
        
        # Dibujar punto de mirada
        cv2.circle(frame, (punto_x, punto_y), 8, color_punto, -1)
        cv2.circle(frame, (punto_x, punto_y), 8, (255, 255, 255), 2)
        
        # Etiqueta
        cv2.putText(frame, "MIRADA", (cx - 25, cy + radio + 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (150, 150, 150), 1)
    
    def _dibujar_interfaz(self, frame,  resultado, metricas):
        h, w = frame.shape[:2]
        
        colores = {
            'CONCENTRADO': (0, 255, 0),
            'BAJA_ATENCION': (0, 200, 255),
            'NO_CONCENTRADO': (0, 0, 255)
        }
        color = colores.get(resultado['estado'], (255, 255, 255))
        
        # Panel superior
        cv2.rectangle(frame, (0, 0), (w, 95), (30, 30, 30), -1)
        
        # Score grande
        cv2.putText(frame, f"{resultado['score']:.0f}%", (20, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 2.0, color, 3)
        
        # Estado
        estado_texto = resultado['estado'].replace('_', ' ')
        cv2.putText(frame, estado_texto, (170, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
        
        # Indicador SI/NO
        if resultado['concentrado']:
            cv2.putText(frame, "SI CONCENTRADO", (170, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        else:
            # Mostrar razón si está mirando fuera
            if resultado.get('mirando_fuera', False):
                cv2.putText(frame, "MIRANDO FUERA", (170, 70),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            else:
                cv2.putText(frame, "NO CONCENTRADO", (170, 70),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
        
        # Calibración
        if not metricas['calibrado']:
            progreso = len(self.calculador.ear_calibracion) / config.EAR_CALIBRACION_FRAMES
            cv2.rectangle(frame, (w//2 - 100, 30), (w//2 + 100, 50), (60, 60, 60), -1)
            cv2.rectangle(frame, (w//2 - 100, 30), (w//2 - 100 + int(200 * progreso), 50), (0, 255, 255), -1)
            cv2.putText(frame, "CALIBRANDO - MIRA A LA CAMARA", (w//2 - 115, 70),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        
        # Barra de progreso
        barra_ancho = int((w - 40) * (resultado['score'] / 100))
        cv2.rectangle(frame, (20, 82), (w - 20, 90), (60, 60, 60), -1)
        cv2.rectangle(frame, (20, 82), (20 + barra_ancho, 90), color, -1)
        
        # Panel de métricas
        panel_x = w - 200
        panel_y = 105
        cv2.rectangle(frame, (panel_x - 10, panel_y - 5), (w - 5, panel_y + 200), (30, 30, 30), -1)
        
        metricas_mostrar = [
            ('EAR', f"{metricas['ear']:.3f}", resultado['detalles']['ear']['estado']),
            ('PERCLOS', f"{metricas['perclos']*100:.1f}%", resultado['detalles']['perclos']['estado']),
            ('Parpadeos', f"{metricas['parpadeos_min']:.0f}/min", resultado['detalles']['parpadeos']['estado']),
            ('Yaw', f"{metricas['yaw']:.1f}°", resultado['detalles']['yaw']['estado']),
            ('Pitch', f"{metricas['pitch']:.1f}°", resultado['detalles']['pitch']['estado']),
            ('Foco', f"{metricas['gaze_focus']*100:.0f}%", resultado['detalles']['gaze_focus']['estado']),
            ('Apertura', f"{metricas['apertura']:.3f}", resultado['detalles']['eye_opening']['estado']),
            ('MAR', f"{metricas['mar']:.3f}", resultado['detalles']['mar']['estado']),
        ]
        
        for i, (nombre, valor, estado) in enumerate(metricas_mostrar):
            y = panel_y + i * 24
            if estado == 'SEVERO':
                color_m = (0, 0, 255)
            elif estado == 'BAJO':
                color_m = (0, 200, 255)
            else:
                color_m = (0, 255, 0)
            
            cv2.putText(frame, f"{nombre}:", (panel_x, y + 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (180, 180, 180), 1)
            cv2.putText(frame, valor, (panel_x + 80, y + 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, color_m, 1)
        
        # Dibujar indicador de dirección de mirada
        self._dibujar_direccion_mirada(frame, metricas['yaw'], metricas['pitch'])
        
        # Stats
        cv2.rectangle(frame, (5, h - 65), (180, h - 5), (30, 30, 30), -1)
        cv2.putText(frame, f"Frames: {self.stats['total_frames']}", (10, h - 48),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (200, 200, 200), 1)
        pct_conc = (self.stats['frames_concentrado'] / max(1, self.stats['total_frames'])) * 100
        cv2.putText(frame, f"Concentrado: {pct_conc:.1f}%", (10, h - 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 0), 1)
        cv2.putText(frame, f"Parpadeos: {self.stats['total_parpadeos']}", 
                    (10, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (200, 200, 200), 1)
        
        # Timestamp
        cv2.putText(frame, datetime.now().strftime("%H:%M:%S"), (w - 75, h - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (150, 150, 150), 1)
        
        # Alerta grande si no está concentrado
        if not resultado['concentrado'] and metricas['calibrado']:
            if resultado.get('mirando_fuera', False):
                mensaje = "MIRA A LA PANTALLA!"
            else:
                mensaje = "! NO CONCENTRADO !"
            
            cv2.rectangle(frame, (w//2 - 140, h - 100), (w//2 + 140, h - 65), (0, 0, 0), -1)
            cv2.rectangle(frame, (w//2 - 140, h - 100), (w//2 + 140, h - 65), color, 2)
            cv2.putText(frame, mensaje, (w//2 - 120, h - 75),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, color, 2)
    
    def ejecutar(self):
        print("\n" + "=" * 60)
        print("     MONITOR DE ATENCIÓN - VERSIÓN CORREGIDA")
        print("=" * 60)
        print(f"\n  Cámara: {self.camera}")
        print(f"\n  INSTRUCCIONES:")
        print(f"    1. Mira a la cámara durante 3 segundos para calibrar")
        print(f"    2. Si miras arriba/abajo/lados = NO CONCENTRADO")
        print(f"    3. El círculo de MIRADA muestra hacia dónde ves")
        print(f"    4. Presiona 'q' para salir")
        print(f"\n  Archivos:")
        print(f"    📊 {self.archivo_csv}")
        print(f"    📄 {self.archivo_txt}")
        print("=" * 60 + "\n")
        
        cap = cv2.VideoCapture(self.camera)
        if not cap.isOpened():
            print(f"❌ Error: No se puede abrir la cámara {self.camera}")
            return
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        print("✅ Cámara iniciada. MIRA A LA CÁMARA para calibrar...\n")
        
        inicio = time.time()
        frame_num = 0
        
        try:
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                frame = cv2.flip(frame, 1)
                h, w = frame.shape[:2]
                timestamp = time.time()
                segundos = timestamp - inicio
                
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                resultados = self.face_mesh.process(rgb)
                
                if resultados.multi_face_landmarks:
                    landmarks = resultados.multi_face_landmarks[0].landmark
                    puntos = [(lm.x * w, lm.y * h, lm.z * w) for lm in landmarks]
                    
                    metricas = self.calculador.procesar_frame(puntos, w, h, timestamp)
                    resultado = self.clasificador.clasificar(metricas)
                    
                    frame_num += 1
                    self.stats['total_frames'] = frame_num
                    self.stats['suma_scores'] += resultado['score']
                    self.stats['total_parpadeos'] = metricas['total_parpadeos']
                    self.stats['total_bostezos'] = metricas.get('total_bostezos', 0)
                    
                    if resultado['estado'] == 'CONCENTRADO':
                        self.stats['frames_concentrado'] += 1
                    elif resultado['estado'] == 'BAJA_ATENCION':
                        self.stats['frames_baja_atencion'] += 1
                    else:
                        self.stats['frames_no_concentrado'] += 1
                    
                    self._guardar_fila_csv(frame_num, timestamp, segundos, resultado, metricas)
                    self._dibujar_interfaz(frame, resultado, metricas)
                else:
                    cv2.rectangle(frame, (0, 0), (w, 50), (0, 0, 100), -1)
                    cv2.putText(frame, "No se detecta rostro", (20, 35),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
                
                cv2.imshow("Monitor de Atencion - Q para salir", frame)
                
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
        
        finally:
            duracion = time.time() - inicio
            cap.release()
            cv2.destroyAllWindows()
            self.face_mesh.close()
            
            self._guardar_resumen_txt(duracion)
            
            print("\n" + "=" * 60)
            print("               SESIÓN FINALIZADA")
            print("=" * 60)
            print(f"\n  Duración: {duracion/60:.1f} minutos")
            print(f"  Frames: {self.stats['total_frames']:,}")
            
            if self.stats['total_frames'] > 0:
                pct_c = (self.stats['frames_concentrado'] / self.stats['total_frames']) * 100
                pct_b = (self.stats['frames_baja_atencion'] / self.stats['total_frames']) * 100
                pct_n = (self.stats['frames_no_concentrado'] / self.stats['total_frames']) * 100
                
                print(f"\n  Resultados:")
                print(f"    ✓ Concentrado:     {pct_c:.1f}%")
                print(f"    ~ Baja atención:   {pct_b:.1f}%")
                print(f"    ✗ No concentrado:  {pct_n:.1f}%")
            
            print(f"\n  Archivos guardados:")
            print(f"    📊 {self.archivo_csv}")
            print(f"    📄 {self.archivo_txt}")
            print("\n" + "=" * 60 + "\n")


def main():
    parser = argparse.ArgumentParser(description='Monitor de Atención')
    parser.add_argument('--camera', type=int, default=0)
    args = parser.parse_args()
    
    monitor = AttentionMonitor(camera=args.camera)
    monitor.ejecutar()


if __name__ == '__main__':
    main()