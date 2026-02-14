import { useRef } from "react";
import { supabase } from "../lib/supabaseClient";

export function useAttentionRecorder() {
  const sessionIdRef = useRef<string | null>(null);
  const framesBufferRef = useRef<any[]>([]);
  const frameCounterRef = useRef<number>(0);

  /* ============================================================
     CREAR SESIÓN DE ATENCIÓN
  ============================================================ */
  const startSession = async (
    intentoId: number,
    usuarioId: string,
    actividadId: number
  ) => {
    const { data, error } = await supabase
      .from("attention_sessions")
      .insert({
        intento_id: intentoId,
        usuario_id: usuarioId,
        actividad_id: actividadId
      })
      .select("id_session")
      .single();

    if (error) {
      console.error("❌ Error creando sesión de atención:", error);
      sessionIdRef.current = null;
      return null;
    }

    sessionIdRef.current = data.id_session;
    frameCounterRef.current = 0;
    framesBufferRef.current = [];

    console.log("✅ Sesión de atención creada:", data.id_session);
    return data.id_session;
  };

  /* ============================================================
     REGISTRAR FRAME (MEMORIA)
  ============================================================ */
  const recordFrame = async (frameData: any) => {
    if (!sessionIdRef.current) return;

    frameCounterRef.current += 1;

    const frame = {
      id_session: sessionIdRef.current,
      frame_number: frameCounterRef.current,
      face_detected: frameData.face_detected ?? false,
      attention_score: frameData.attention_score ?? null,
      is_concentrated: frameData.is_concentrated ?? null,
      ear: frameData.ear ?? null,
      perclos: frameData.perclos ?? null,
      blinks_per_minute: frameData.blinks_per_minute ?? null,
      head_yaw: frameData.head_yaw ?? null,
      head_pitch: frameData.head_pitch ?? null,
      gaze_focus: frameData.gaze_focus ?? null,
      gaze_dispersion: frameData.gaze_dispersion ?? null,
      mar: frameData.mar ?? null,
      is_blink: frameData.is_blink ?? false,
      is_yawn: frameData.is_yawn ?? false
    };

    const { error } = await supabase
      .from("attention_frames")
      .insert(frame);

    if (error) {
      console.error("❌ Error insertando frame:", error);
    } else {
      console.log("✅ Frame insertado:", frame.frame_number);
    }
  };


  /* ============================================================
    GUARDAR SESIÓN COMPLETA
  ============================================================ */
  const saveSession = async (calificacionFinal: number) => {
    if (!sessionIdRef.current) {
      console.error("❌ No existe sesión activa para guardar");
      return;
    }

    const sessionId = sessionIdRef.current;
    const frames = framesBufferRef.current;

    console.log(`💾 Guardando ${frames.length} frames de atención`);

    /* --------------------------
      1) INSERTAR FRAMES (CHUNKS)
    -------------------------- */
    const CHUNK_SIZE = 500;

    for (let i = 0; i < frames.length; i += CHUNK_SIZE) {
      const chunk = frames.slice(i, i + CHUNK_SIZE);

      const { error } = await supabase
        .from("attention_frames")
        .insert(chunk);

      if (error) {
        console.error("❌ Error insertando frames:", error);
        return;
      }
    }

    console.log("✅ Frames guardados correctamente");

    /* --------------------------
      2) CERRAR SESIÓN (SIN MÉTRICAS)
    -------------------------- */
    const { error: closeError } = await supabase
      .from("attention_sessions")
      .update({
        end_time: new Date().toISOString(),
        calificacion_final: calificacionFinal
      })
      .eq("id_session", sessionId);

    if (closeError) {
      console.error("❌ Error cerrando sesión:", closeError);
      return;
    }

    /* --------------------------
      3) CALCULAR MÉTRICAS DESDE SQL
    -------------------------- */
    const { error: rpcError } = await supabase.rpc(
      "calcular_resumen_attention_session",
      { p_session_id: sessionId }
    );

    if (rpcError) {
      console.error("❌ Error calculando métricas SQL:", rpcError);
    } else {
      console.log("✅ Métricas de atención calculadas correctamente");
    }

    /* --------------------------
      4) LIMPIEZA
    -------------------------- */
    framesBufferRef.current = [];
    frameCounterRef.current = 0;
    sessionIdRef.current = null;
  };


  return {
    startSession,
    recordFrame,
    saveSession
  };
}
