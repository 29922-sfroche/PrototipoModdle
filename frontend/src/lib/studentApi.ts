import { getHeapCodeStatistics } from "v8";
import { supabase } from "./supabaseClient";

/* ============================================================
   0) Obtener estudiante REAL desde tabla "usuarios"
============================================================ */
export async function getStudentByUsername(username: string) {
  const { data, error } = await supabase
    .from("usuarios")
    .select("*")
    .eq("username", username)
    .maybeSingle();

  if (error) {
    console.error("❌ Error obteniendo estudiante:", error);
    return null;
  }

  return data;
}

/* ============================================================
   1) Obtener cursos del estudiante (JOIN matriculas → cursos)
============================================================ */
export async function getStudentCourses(studentId: string) {
  const { data, error } = await supabase
    .from("matriculas")
    .select(`
      curso_id,
      cursos:cursos!matriculas_curso_id_fkey (
        id_curso,
        titulo,
        codigo,
        descripcion,
        imagen_url
      )
    `)
    .eq("usuario_id", studentId);

  if (error) {
    console.error("❌ Error cargando cursos del estudiante:", error);
    return [];
  }

  return data.map((m) => m.cursos);
}

/* ============================================================
   2) Obtener actividades del curso
============================================================ */
export async function getCourseActivities(courseId: string) {
  const { data, error } = await supabase
    .from("actividades")
    .select(`
      id_actividad,
      titulo,
      descripcion,
      tipo,
      sonido_habilitado,
      duracion_minutos,
      fecha_apertura,
      fecha_cierre,
      creado_en
    `)
    .eq("curso_id", courseId)
    .order("creado_en", { ascending: true });

  if (error) {
    console.error("❌ Error cargando actividades:", error);
    return [];
  }

  return data;
}

/* ============================================================
   3) Obtener configuración sonora REAL
============================================================ */
export async function getActivitySoundConfig(activityId: number) {
  const { data, error } = await supabase
    .from("actividad_sonido_config")
    .select("*")
    .eq("actividad_id", activityId)
    .maybeSingle();

  if (error) {
    console.error("❌ Error obteniendo configuración sonora:", error);
    return null;
  }

  return data;
}

/* ============================================================
   4) Obtener preguntas + opciones (JOIN)
============================================================ */
export async function getActivityQuestions(activityId: number) {
  const { data, error } = await supabase
    .from("preguntas")
    .select(`
      id_pregunta,
      enunciado,
      tipo,
      puntaje,
      opciones_respuesta (
        id_opcion,
        texto,
        es_correcta
      )
    `)
    .eq("actividad_id", activityId)
    .order("id_pregunta");

  if (error) {
    console.error("❌ Error obteniendo preguntas:", error);
    return [];
  }

  return data;
}

/* ============================================================
   5) Obtener un paisaje sonoro específico
============================================================ */
export async function getSoundById(soundId: number) {
  const { data, error } = await supabase
    .from("paisajes_sonoros")
    .select("*")
    .eq("id_sonido", soundId)
    .maybeSingle();

  if (error) {
    console.error("❌ Error cargando sonido:", error);
    return null;
  }

  return data;
}

/* ============================================================
   6) Crear intento de examen
============================================================ */
export async function createExamAttempt(activityId: number, userId: string) {




  /* ============================================================
     1) Obtener actividad y validar errores
  ============================================================ */
  const { data: actividad, error: actError } = await supabase
    .from("actividades")
    .select("fecha_apertura, fecha_cierre")
    .eq("id_actividad", activityId)
    .single();

  if (actError || !actividad) {
    console.error("❌ Error obteniendo actividad:", actError);
    throw new Error("Actividad no encontrada");
  }

  /* ============================================================
     2) Validación de fechas (backend real)
  ============================================================ */
  const now = new Date();

  if (
    (actividad.fecha_apertura && now < new Date(actividad.fecha_apertura)) ||
    (actividad.fecha_cierre && now > new Date(actividad.fecha_cierre))
  ) {
    throw new Error("La evaluación no está disponible en este momento");
  }

  /* ============================================================
     3) Evitar múltiples intentos en progreso
  ============================================================ */
  const { data: intentoActivo, error: intentoError } = await supabase
    .from("intentos_actividad")
    .select("*")
    .eq("actividad_id", activityId)
    .eq("usuario_id", userId)
    .eq("estado", "en_progreso")
    .maybeSingle();

  if (intentoError) {
    console.error("❌ Error verificando intento activo:", intentoError);
    throw new Error("Error verificando intentos existentes");
  }

  // 🔁 Si ya existe un intento en progreso, se reutiliza
  if (intentoActivo) {
    return intentoActivo;
  }

  /* ============================================================
     4) Crear nuevo intento
  ============================================================ */
  const { data, error } = await supabase
    .from("intentos_actividad")
    .insert({
      actividad_id: activityId,
      usuario_id: userId,
      estado: "en_progreso",
    })
    .select()
    .single();

  if (error) {
    console.error("❌ Error creando intento:", error);
    throw new Error("No se pudo crear el intento del examen");
  }

  return data; // contiene id_intento
}

/* ============================================================
   7) Enviar intento, calificar y guardar respuestas en BD
============================================================ */
export async function submitExamAttempt(
  attemptId: number,
  activityId: number,
  userId: string,
  answers: { [preguntaId: string]: number }
) {
  // 1. Obtener info de la actividad + curso
  const { data: actividad, error: err1 } = await supabase
    .from("actividades")
    .select(`
      id_actividad,
      titulo,
      curso_id,
      cursos (
        id_curso,
        titulo
      )
    `)
    .eq("id_actividad", activityId)
    .single();

  if (err1 || !actividad) {
    console.error("❌ Error obteniendo actividad", err1);
    return null;
  }

  const cursoId = actividad.curso_id;
  const cursoTitulo = actividad.cursos?.titulo ?? "Curso desconocido";
  const actividadTitulo = actividad.titulo;

  // 2. Obtener opciones correctas
  const { data: opciones } = await supabase
    .from("opciones_respuesta")
    .select("pregunta_id, id_opcion, es_correcta");

  let score = 0;
  const respuestasInsertar = [];

  for (const preguntaId of Object.keys(answers)) {
    const opcionSeleccionada = answers[preguntaId];

    const correcta = opciones.find(
      (o) => o.pregunta_id === Number(preguntaId) && o.es_correcta
    );

    const esCorrecta =
      correcta && correcta.id_opcion === opcionSeleccionada;

    if (esCorrecta) score++;

    respuestasInsertar.push({
      intento_id: attemptId,
      pregunta_id: Number(preguntaId),
      opcion_id: opcionSeleccionada,
    });
  }

  await supabase.from("respuestas_intento").insert(respuestasInsertar);

  const totalPreguntas = Object.keys(answers).length;
  const porcentaje = Math.round((score / totalPreguntas) * 100);

  await supabase
    .from("intentos_actividad")
    .update({
      fecha_envio: new Date(),
      calificacion_total: score,
      estado: "finalizado",
    })
    .eq("id_intento", attemptId);

  // 🔥 3. Insertar correctamente en resultados_estudiante
  await supabase.from("resultados_estudiante").insert({
    usuario_id: userId,
    curso_id: cursoId,
    actividad_id: activityId,
    intento_id: attemptId,

    curso_titulo: cursoTitulo,
    actividad_titulo: actividadTitulo,

    calificacion: score,
    estado: "finalizado",
    fecha: new Date().toISOString(),
  });

  return {
    score,
    total: totalPreguntas,
    porcentaje,
  };
}


/* ============================================================
   Obtener resultados del estudiante (TODAS las actividades)
============================================================ */
export async function getStudentResults_new(studentId: string) {
  // 1) Cursos donde está matriculado el estudiante
  const { data: matriculas, error: matError } = await supabase
    .from("matriculas")
    .select(`
      curso_id,
      cursos (
        id_curso,
        titulo
      )
    `)
    .eq("usuario_id", studentId);

  if (matError) {
    console.error("❌ Error obteniendo matrículas:", matError);
    return [];
  }

  const cursos = (matriculas || [])
    .map((m: any) => m.cursos)
    .filter(Boolean);

  if (cursos.length === 0) return [];

  const cursoIds = cursos.map((c: any) => c.id_curso);

  // 2) Todas las actividades de esos cursos
  const { data: actividades, error: actError } = await supabase
    .from("actividades")
    .select(`
      id_actividad,
      titulo,
      curso_id,
      fecha_apertura,
      fecha_cierre,
      creado_en
    `)
    .in("curso_id", cursoIds)
    .order("creado_en", { ascending: false });

  if (actError) {
    console.error("❌ Error obteniendo actividades:", actError);
    return [];
  }

  if (!actividades || actividades.length === 0) return [];

  const actividadIds = actividades.map((a: any) => a.id_actividad);

  // 3) Intentos del estudiante para esas actividades
  const { data: intentos, error: intError } = await supabase
    .from("intentos_actividad")
    .select(`
      id_intento,
      actividad_id,
      calificacion_total,
      estado,
      fecha_inicio,
      fecha_envio
    `)
    .eq("usuario_id", studentId)
    .in("actividad_id", actividadIds)
    .order("fecha_envio", { ascending: false }); // el más reciente primero

  if (intError) {
    console.error("❌ Error obteniendo intentos:", intError);
    return [];
  }

  // 4) Indexar por actividad: nos quedamos con el intento más reciente
  const intentoPorActividad = new Map<number, any>();
  (intentos || []).forEach((i: any) => {
    if (!intentoPorActividad.has(i.actividad_id)) {
      intentoPorActividad.set(i.actividad_id, i);
    }
  });

  // 5) Merge final
  const rows = (actividades || []).map((a: any) => {
    const curso = cursos.find((c: any) => c.id_curso === a.curso_id);
    const intento = intentoPorActividad.get(a.id_actividad);

    // si no hay intento => no_presentado
    // ✅ BLOQUE CORREGIDO (VALIDA FECHA)
    if (!intento) {
      const now = new Date();
      const cierre = a.fecha_cierre ? new Date(a.fecha_cierre) : null;

      const status =
        cierre && now > cierre
          ? "no_presentado"   // 🔒 ya cerró y no rindió
          : "en_progreso";    // ⏳ aún puede rendir

      return {
        id: `act-${a.id_actividad}`,
        course: curso?.titulo ?? "—",
        activity: a.titulo ?? "—",
        grade: null,
        status,
        date: cierre
          ? cierre.toLocaleDateString()
          : a.fecha_apertura
          ? new Date(a.fecha_apertura).toLocaleDateString()
          : "-"
      };
    }


    // si hay intento => estado real
    const estado =
      intento.estado === "finalizado"
        ? "finalizado"
        : intento.estado === "en_progreso"
        ? "en_progreso"
        : "en_progreso";

    return {
      id: intento.id_intento,
      course: curso?.titulo ?? "—",
      activity: a.titulo ?? "—",
      grade:
        intento.calificacion_total !== null && intento.calificacion_total !== undefined
          ? Number(intento.calificacion_total)
          : null,
      status: estado,
      date: intento.fecha_envio
        ? new Date(intento.fecha_envio).toLocaleDateString()
        : intento.fecha_inicio
        ? new Date(intento.fecha_inicio).toLocaleDateString()
        : "-"
    };
  });

  return rows;
}


export async function saveSoundUsage({
  usuario,
  actividad,
  sonido,
}: {
  usuario: string;
  actividad: string;
  sonido: string;
}) {
  const { data, error } = await supabase
    .from("registro_sonido_examen") // ✅ TABLA CORRECTA
    .insert({
      usuario: usuario,             // ✅ columna correcta
      actividad: actividad,         // ✅ columna correcta
      sonido: sonido,               // ✅ columna correcta
    })
    .select();

  if (error) {
    console.error("❌ Error guardando uso de sonido:", error);
  } else {
    console.log("✅ Uso de sonido guardado:", data);
  }
}
