"""
================================================================================
CLASSIFIER.PY - CLASIFICACIÓN CORREGIDA
================================================================================

CORRECCIONES:
1. Pitch/Yaw más estrictos - si miras arriba/lado = penalización fuerte
2. Nueva métrica "mirando_pantalla" que combina pitch + yaw
3. Si pitch O yaw están en SEVERO = NO CONCENTRADO directo
================================================================================
"""

import config


class AttentionClassifier:
    
    def __init__(self):
        self.pesos = config.PESOS
    
    def clasificar_ear(self, ear, calibrado=False, ear_base=0.30):
        if calibrado:
            umbral_conc = ear_base * config.EAR_CONCENTRADO_PCT
            umbral_bajo = ear_base * config.EAR_BAJO_PCT
            umbral_severo = ear_base * config.EAR_SEVERO_PCT
        else:
            umbral_conc = config.EAR_CONCENTRADO
            umbral_bajo = config.EAR_BAJO_MIN
            umbral_severo = config.EAR_SEVERO
        
        if ear > umbral_conc:
            return 'CONCENTRADO', 100, f"EAR {ear:.3f} OK ✓"
        elif ear >= umbral_bajo:
            rango = umbral_conc - umbral_bajo
            if rango > 0:
                posicion = (ear - umbral_bajo) / rango
                score = 55 + posicion * 35
            else:
                score = 70
            return 'BAJO', score, f"EAR {ear:.3f} medio"
        else:
            score = max(20, (ear / umbral_severo) * 50)
            return 'SEVERO', score, f"EAR {ear:.3f} bajo ✗"
    
    def clasificar_perclos(self, perclos):
        if perclos < config.PERCLOS_CONCENTRADO:
            return 'CONCENTRADO', 100, f"PERCLOS {perclos*100:.1f}% OK ✓"
        elif perclos <= config.PERCLOS_SEVERO:
            rango = config.PERCLOS_SEVERO - config.PERCLOS_CONCENTRADO
            posicion = (perclos - config.PERCLOS_CONCENTRADO) / rango
            score = 85 - posicion * 45
            return 'BAJO', score, f"PERCLOS {perclos*100:.1f}% medio"
        else:
            return 'SEVERO', 25, f"PERCLOS {perclos*100:.1f}% alto ✗"
    
    def clasificar_parpadeos(self, bpm):
        if config.BLINK_CONCENTRADO_MIN <= bpm <= config.BLINK_CONCENTRADO_MAX:
            return 'CONCENTRADO', 100, f"{bpm:.0f}/min OK ✓"
        elif bpm < config.BLINK_CONCENTRADO_MIN:
            score = max(50, (bpm / config.BLINK_CONCENTRADO_MIN) * 80)
            return 'BAJO', score, f"{bpm:.0f}/min bajo"
        elif bpm <= config.BLINK_SEVERO:
            rango = config.BLINK_SEVERO - config.BLINK_CONCENTRADO_MAX
            posicion = (bpm - config.BLINK_CONCENTRADO_MAX) / rango
            score = 80 - posicion * 35
            return 'BAJO', score, f"{bpm:.0f}/min alto"
        else:
            return 'SEVERO', 35, f"{bpm:.0f}/min muy alto ✗"
    
    def clasificar_yaw(self, yaw):
        """
        Rotación de cabeza izquierda/derecha.
        MÁS ESTRICTO: > 12° = problema, > 22° = severo
        """
        abs_yaw = abs(yaw)
        
        if abs_yaw < config.YAW_CONCENTRADO:
            return 'CONCENTRADO', 100, f"Yaw {yaw:.1f}° OK ✓"
        elif abs_yaw <= config.YAW_SEVERO:
            # Penalización progresiva
            rango = config.YAW_SEVERO - config.YAW_CONCENTRADO
            posicion = (abs_yaw - config.YAW_CONCENTRADO) / rango
            score = 75 - posicion * 45  # Baja de 75 a 30
            return 'BAJO', score, f"Yaw {yaw:.1f}° girado"
        else:
            # MUY girado - penalización fuerte
            exceso = abs_yaw - config.YAW_SEVERO
            score = max(10, 30 - exceso * 2)
            return 'SEVERO', score, f"Yaw {yaw:.1f}° MUY girado ✗"
    
    def clasificar_pitch(self, pitch):
        """
        Inclinación cabeza arriba/abajo.
        MÁS ESTRICTO: > 12° = problema, > 20° = severo
        """
        abs_pitch = abs(pitch)
        
        if abs_pitch < config.PITCH_CONCENTRADO:
            return 'CONCENTRADO', 100, f"Pitch {pitch:.1f}° OK ✓"
        elif abs_pitch <= config.PITCH_SEVERO:
            rango = config.PITCH_SEVERO - config.PITCH_CONCENTRADO
            posicion = (abs_pitch - config.PITCH_CONCENTRADO) / rango
            score = 75 - posicion * 45  # Baja de 75 a 30
            return 'BAJO', score, f"Pitch {pitch:.1f}° inclinado"
        else:
            # MUY inclinado - penalización fuerte
            exceso = abs_pitch - config.PITCH_SEVERO
            score = max(10, 30 - exceso * 2)
            return 'SEVERO', score, f"Pitch {pitch:.1f}° MUY inclinado ✗"
    
    def clasificar_gaze_focus(self, gaze_focus):
        if gaze_focus > config.GAZE_FOCUS_CONCENTRADO:
            return 'CONCENTRADO', 100, f"Foco {gaze_focus*100:.0f}% OK ✓"
        elif gaze_focus >= config.GAZE_FOCUS_SEVERO:
            rango = config.GAZE_FOCUS_CONCENTRADO - config.GAZE_FOCUS_SEVERO
            posicion = (gaze_focus - config.GAZE_FOCUS_SEVERO) / rango
            score = 45 + posicion * 40
            return 'BAJO', score, f"Foco {gaze_focus*100:.0f}% medio"
        else:
            return 'SEVERO', 30, f"Foco {gaze_focus*100:.0f}% bajo ✗"
    
    def clasificar_gaze_dispersion(self, dispersion):
        if dispersion < config.GAZE_DISPERSION_CONCENTRADO:
            return 'CONCENTRADO', 100, f"Disp {dispersion:.1f} OK ✓"
        elif dispersion <= config.GAZE_DISPERSION_SEVERO:
            rango = config.GAZE_DISPERSION_SEVERO - config.GAZE_DISPERSION_CONCENTRADO
            posicion = (dispersion - config.GAZE_DISPERSION_CONCENTRADO) / rango
            score = 85 - posicion * 40
            return 'BAJO', score, f"Disp {dispersion:.1f} media"
        else:
            return 'SEVERO', 30, f"Disp {dispersion:.1f} alta ✗"
    
    def clasificar_eye_opening(self, apertura):
        if apertura > config.EYE_OPENING_CONCENTRADO:
            return 'CONCENTRADO', 100, f"Apert {apertura:.3f} OK ✓"
        elif apertura >= config.EYE_OPENING_SEVERO:
            rango = config.EYE_OPENING_CONCENTRADO - config.EYE_OPENING_SEVERO
            posicion = (apertura - config.EYE_OPENING_SEVERO) / rango
            score = 55 + posicion * 30
            return 'BAJO', score, f"Apert {apertura:.3f} media"
        else:
            return 'SEVERO', 30, f"Apert {apertura:.3f} baja ✗"
    
    def clasificar_mar(self, mar, es_bostezo=False):
        if es_bostezo:
            return 'SEVERO', 30, f"MAR {mar:.3f} BOSTEZO ✗"
        elif mar > config.MAR_NORMAL:
            return 'CONCENTRADO', 90, f"MAR {mar:.3f} (hablando)"
        else:
            return 'CONCENTRADO', 100, f"MAR {mar:.3f} OK ✓"
    
    def clasificar(self, metricas):
        """
        Clasifica atención con énfasis en dirección de mirada.
        """
        detalles = {}
        
        # EAR
        calibrado = metricas.get('calibrado', False)
        ear_base = metricas.get('ear_base', 0.30)
        estado_ear, score_ear, desc_ear = self.clasificar_ear(
            metricas['ear'], calibrado, ear_base
        )
        detalles['ear'] = {'estado': estado_ear, 'score': score_ear, 'descripcion': desc_ear}
        
        # PERCLOS
        estado_perclos, score_perclos, desc_perclos = self.clasificar_perclos(metricas['perclos'])
        detalles['perclos'] = {'estado': estado_perclos, 'score': score_perclos, 'descripcion': desc_perclos}
        
        # Parpadeos
        estado_blink, score_blink, desc_blink = self.clasificar_parpadeos(metricas['parpadeos_min'])
        detalles['parpadeos'] = {'estado': estado_blink, 'score': score_blink, 'descripcion': desc_blink}
        
        # YAW - MUY IMPORTANTE
        estado_yaw, score_yaw, desc_yaw = self.clasificar_yaw(metricas['yaw'])
        detalles['yaw'] = {'estado': estado_yaw, 'score': score_yaw, 'descripcion': desc_yaw}
        
        # PITCH - MUY IMPORTANTE
        estado_pitch, score_pitch, desc_pitch = self.clasificar_pitch(metricas['pitch'])
        detalles['pitch'] = {'estado': estado_pitch, 'score': score_pitch, 'descripcion': desc_pitch}
        
        # Gaze focus
        estado_focus, score_focus, desc_focus = self.clasificar_gaze_focus(metricas['gaze_focus'])
        detalles['gaze_focus'] = {'estado': estado_focus, 'score': score_focus, 'descripcion': desc_focus}
        
        # Dispersión
        estado_disp, score_disp, desc_disp = self.clasificar_gaze_dispersion(metricas['gaze_dispersion'])
        detalles['gaze_dispersion'] = {'estado': estado_disp, 'score': score_disp, 'descripcion': desc_disp}
        
        # Apertura
        estado_apertura, score_apertura, desc_apertura = self.clasificar_eye_opening(metricas['apertura'])
        detalles['eye_opening'] = {'estado': estado_apertura, 'score': score_apertura, 'descripcion': desc_apertura}
        
        # MAR
        es_bostezo = metricas.get('es_bostezo', False)
        estado_mar, score_mar, desc_mar = self.clasificar_mar(metricas['mar'], es_bostezo)
        detalles['mar'] = {'estado': estado_mar, 'score': score_mar, 'descripcion': desc_mar}
        
        # Score ponderado
        score_total = (
            score_ear * self.pesos['ear'] +
            score_perclos * self.pesos['perclos'] +
            score_blink * self.pesos['parpadeos'] +
            score_yaw * self.pesos['yaw'] +
            score_pitch * self.pesos['pitch'] +
            score_focus * self.pesos['gaze_focus'] +
            score_disp * self.pesos['gaze_dispersion'] +
            score_apertura * self.pesos['eye_opening'] +
            score_mar * self.pesos['mar']
        )
        
        # Contar estados
        estados = [d['estado'] for d in detalles.values()]
        severos = estados.count('SEVERO')
        bajos = estados.count('BAJO')
        
        # ==============================================================
        # REGLA ESPECIAL: Si PITCH o YAW están SEVEROS = NO CONCENTRADO
        # (porque significa que no está mirando a la pantalla)
        # ==============================================================
        mirando_fuera = (estado_pitch == 'SEVERO' or estado_yaw == 'SEVERO')
        
        if mirando_fuera:
            # No está mirando a la pantalla - NO CONCENTRADO automático
            estado_final = 'NO_CONCENTRADO'
            concentrado = False
            # Reducir score adicional
            score_total = min(score_total, 55)
        elif severos >= 3 or score_total < 45:
            estado_final = 'NO_CONCENTRADO'
            concentrado = False
        elif severos >= 1 or bajos >= 4 or score_total < 70:
            estado_final = 'BAJA_ATENCION'
            concentrado = False
        else:
            estado_final = 'CONCENTRADO'
            concentrado = True
        
        return {
            'estado': estado_final,
            'concentrado': concentrado,
            'score': score_total,
            'detalles': detalles,
            'metricas_severas': severos,
            'metricas_bajas': bajos,
            'mirando_fuera': mirando_fuera
        }