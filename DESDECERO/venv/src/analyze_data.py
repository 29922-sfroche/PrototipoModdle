"""
Analizador de Datos de Atención
================================
Script para analizar los datos recolectados por el sistema de monitoreo.

Uso:
    python analyze_data.py attention_data/attention_data_XXXXXX.db
    python analyze_data.py attention_data/attention_data_XXXXXX.csv
"""

import sys
import sqlite3
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timedelta


def load_data(filepath: str) -> pd.DataFrame:
    """Carga datos desde CSV o SQLite."""
    path = Path(filepath)
    
    if path.suffix == '.db':
        conn = sqlite3.connect(filepath)
        df = pd.read_sql_query("SELECT * FROM frames", conn)
        conn.close()
    elif path.suffix == '.csv':
        df = pd.read_csv(filepath)
    else:
        raise ValueError(f"Formato no soportado: {path.suffix}")
    
    return df


def analyze_session(df: pd.DataFrame) -> dict:
    """Realiza análisis completo de una sesión."""
    
    # Duración
    duration = df['elapsed_seconds'].max() if 'elapsed_seconds' in df.columns else 0
    total_frames = len(df)
    
    # Distribución de atención
    attention_dist = df['attention_level'].value_counts(normalize=True) * 100
    
    # Estadísticas de score
    score_stats = {
        'mean': df['attention_score'].mean(),
        'std': df['attention_score'].std(),
        'min': df['attention_score'].min(),
        'max': df['attention_score'].max(),
        'median': df['attention_score'].median()
    }
    
    # Eventos
    blinks = df['is_blink'].sum() if 'is_blink' in df.columns else 0
    yawns = df['is_yawn'].sum() if 'is_yawn' in df.columns else 0
    
    # Períodos de desconcentración
    severe_periods = find_distraction_periods(df)
    
    # Métricas promedio
    metric_means = {
        'ear_avg': df['ear_avg'].mean(),
        'perclos': df['perclos'].mean(),
        'blinks_per_minute': df['blinks_per_minute'].mean() if 'blinks_per_minute' in df.columns else 0,
        'head_yaw': df['head_yaw'].abs().mean(),
        'head_pitch': df['head_pitch'].abs().mean(),
        'gaze_focus_ratio': df['gaze_focus_ratio'].mean() if 'gaze_focus_ratio' in df.columns else 0,
        'gaze_dispersion': df['gaze_dispersion'].mean() if 'gaze_dispersion' in df.columns else 0,
        'mar': df['mar'].mean()
    }
    
    return {
        'duration_seconds': duration,
        'duration_formatted': str(timedelta(seconds=int(duration))),
        'total_frames': total_frames,
        'fps_average': total_frames / duration if duration > 0 else 0,
        'attention_distribution': attention_dist.to_dict(),
        'score_statistics': score_stats,
        'total_blinks': int(blinks),
        'total_yawns': int(yawns),
        'distraction_periods': severe_periods,
        'metric_averages': metric_means
    }


def find_distraction_periods(df: pd.DataFrame, min_duration_frames: int = 30) -> list:
    """
    Encuentra períodos continuos de desconcentración severa.
    
    Args:
        df: DataFrame con datos
        min_duration_frames: Mínimo de frames para considerar un período
        
    Returns:
        Lista de períodos con inicio, fin y duración
    """
    periods = []
    in_period = False
    start_idx = 0
    
    for idx, row in df.iterrows():
        is_severe = row['attention_level'] == 'desconcentracion_severa'
        
        if is_severe and not in_period:
            in_period = True
            start_idx = idx
        elif not is_severe and in_period:
            in_period = False
            duration = idx - start_idx
            if duration >= min_duration_frames:
                periods.append({
                    'start_frame': int(start_idx),
                    'end_frame': int(idx),
                    'duration_frames': int(duration),
                    'start_time': df.loc[start_idx, 'elapsed_seconds'] if 'elapsed_seconds' in df.columns else 0,
                    'end_time': df.loc[idx, 'elapsed_seconds'] if 'elapsed_seconds' in df.columns else 0
                })
    
    # Verificar si terminó en período de desconcentración
    if in_period:
        duration = len(df) - start_idx
        if duration >= min_duration_frames:
            periods.append({
                'start_frame': int(start_idx),
                'end_frame': int(len(df) - 1),
                'duration_frames': int(duration),
                'start_time': df.loc[start_idx, 'elapsed_seconds'] if 'elapsed_seconds' in df.columns else 0,
                'end_time': df['elapsed_seconds'].max() if 'elapsed_seconds' in df.columns else 0
            })
    
    return periods


def generate_report(analysis: dict) -> str:
    """Genera un reporte en texto del análisis."""
    
    report = []
    report.append("=" * 70)
    report.append("📊 REPORTE DE ANÁLISIS DE SESIÓN DE ATENCIÓN")
    report.append("=" * 70)
    report.append("")
    
    # Información general
    report.append("📋 INFORMACIÓN GENERAL")
    report.append("-" * 40)
    report.append(f"  Duración: {analysis['duration_formatted']}")
    report.append(f"  Frames totales: {analysis['total_frames']:,}")
    report.append(f"  FPS promedio: {analysis['fps_average']:.1f}")
    report.append("")
    
    # Distribución de atención
    report.append("🎯 DISTRIBUCIÓN DE ATENCIÓN")
    report.append("-" * 40)
    for level, pct in analysis['attention_distribution'].items():
        emoji = "🟢" if level == "concentrado" else "🟡" if level == "baja_atencion" else "🔴"
        report.append(f"  {emoji} {level}: {pct:.1f}%")
    report.append("")
    
    # Estadísticas de score
    report.append("📈 ESTADÍSTICAS DE SCORE")
    report.append("-" * 40)
    stats = analysis['score_statistics']
    report.append(f"  Promedio: {stats['mean']*100:.1f}%")
    report.append(f"  Mediana: {stats['median']*100:.1f}%")
    report.append(f"  Desv. Estándar: {stats['std']*100:.1f}%")
    report.append(f"  Mínimo: {stats['min']*100:.1f}%")
    report.append(f"  Máximo: {stats['max']*100:.1f}%")
    report.append("")
    
    # Eventos
    report.append("👁️ EVENTOS DETECTADOS")
    report.append("-" * 40)
    report.append(f"  Parpadeos totales: {analysis['total_blinks']}")
    report.append(f"  Bostezos totales: {analysis['total_yawns']}")
    report.append("")
    
    # Métricas promedio
    report.append("📊 MÉTRICAS PROMEDIO")
    report.append("-" * 40)
    metrics = analysis['metric_averages']
    report.append(f"  EAR promedio: {metrics['ear_avg']:.3f}")
    report.append(f"  PERCLOS promedio: {metrics['perclos']*100:.1f}%")
    report.append(f"  Parpadeos/min: {metrics['blinks_per_minute']:.1f}")
    report.append(f"  Yaw promedio: {metrics['head_yaw']:.1f}°")
    report.append(f"  Pitch promedio: {metrics['head_pitch']:.1f}°")
    report.append(f"  Foco de mirada: {metrics['gaze_focus_ratio']*100:.1f}%")
    report.append(f"  MAR promedio: {metrics['mar']:.3f}")
    report.append("")
    
    # Períodos de desconcentración
    periods = analysis['distraction_periods']
    if periods:
        report.append("⚠️ PERÍODOS DE DESCONCENTRACIÓN SEVERA")
        report.append("-" * 40)
        for i, period in enumerate(periods, 1):
            duration_sec = period['end_time'] - period['start_time']
            report.append(f"  {i}. {period['start_time']:.1f}s - {period['end_time']:.1f}s "
                         f"(duración: {duration_sec:.1f}s)")
        report.append(f"  Total: {len(periods)} períodos")
    else:
        report.append("✅ No se detectaron períodos prolongados de desconcentración severa")
    
    report.append("")
    report.append("=" * 70)
    
    return "\n".join(report)


def export_summary_csv(df: pd.DataFrame, output_path: str) -> None:
    """Exporta un resumen agregado por minuto."""
    
    if 'elapsed_seconds' not in df.columns:
        print("No se puede crear resumen: falta columna elapsed_seconds")
        return
    
    # Crear columna de minuto
    df['minute'] = (df['elapsed_seconds'] // 60).astype(int)
    
    # Agregar por minuto
    summary = df.groupby('minute').agg({
        'attention_score': ['mean', 'std', 'min', 'max'],
        'ear_avg': 'mean',
        'perclos': 'mean',
        'head_yaw': lambda x: x.abs().mean(),
        'head_pitch': lambda x: x.abs().mean(),
        'is_blink': 'sum',
        'is_yawn': 'sum',
        'attention_level': lambda x: (x == 'concentrado').mean()
    }).round(4)
    
    # Aplanar columnas
    summary.columns = ['_'.join(col).strip() for col in summary.columns.values]
    summary = summary.rename(columns={'attention_level_<lambda>': 'concentrated_ratio'})
    
    summary.to_csv(output_path)
    print(f"Resumen por minuto guardado en: {output_path}")


def main():
    if len(sys.argv) < 2:
        print("Uso: python analyze_data.py <archivo.db|archivo.csv>")
        print("\nEjemplo:")
        print("  python analyze_data.py attention_data/attention_data_20240115_143022.db")
        sys.exit(1)
    
    filepath = sys.argv[1]
    
    if not Path(filepath).exists():
        print(f"Error: Archivo no encontrado: {filepath}")
        sys.exit(1)
    
    print(f"\n📂 Cargando datos desde: {filepath}")
    df = load_data(filepath)
    print(f"   Filas cargadas: {len(df):,}")
    
    print("\n🔍 Analizando sesión...")
    analysis = analyze_session(df)
    
    report = generate_report(analysis)
    print(report)
    
    # Guardar reporte
    report_path = Path(filepath).with_suffix('.report.txt')
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(report)
    print(f"\n📄 Reporte guardado en: {report_path}")
    
    # Exportar resumen por minuto
    summary_path = Path(filepath).with_suffix('.summary.csv')
    export_summary_csv(df, str(summary_path))


if __name__ == '__main__':
    main()