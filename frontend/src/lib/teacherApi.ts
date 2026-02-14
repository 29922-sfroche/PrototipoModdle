// frontend/src/lib/teacherApi.ts
import { supabase } from "./supabaseClient";

/* ============================================================
   1) Obtener usuario por username (profesor)
============================================================ */
export async function getCurrentTeacher(username: string) {
  const { data, error } = await supabase
    .from("usuarios")
    .select("*")
    .eq("username", username)
    .maybeSingle();

  if (error) {
    console.error("❌ Error cargando profesor:", error);
    return null;
  }
  return data;
}

/* ============================================================
   2) Cursos asignados al profesor
============================================================ */
export async function getTeacherCourses(teacherId: string) {
  const { data, error } = await supabase
    .from("cursos")
    .select(`
      *,
      matriculas ( count )
    `)
    .eq("docente_id", teacherId)
    .order("creado_en", { ascending: false });

  if (error) {
    console.error("❌ Error obteniendo cursos del profesor:", error);
    return [];
  }

  // 🔹 SOLO agregamos el total de estudiantes
  return data.map((course: any) => ({
    ...course,
    total_estudiantes: course.matriculas?.[0]?.count ?? 0
  }));
}

/* ============================================================
   3) Actividades del curso
============================================================ */
export async function getCourseActivities(courseId: string) {
  const { data, error } = await supabase
    .from("actividades")
    .select("*")
    .eq("curso_id", courseId)
    .order("creado_en", { ascending: false });

  if (error) {
    console.error("❌ Error cargando actividades:", error);
    return [];
  }

  return data;
}

/* ============================================================
   4) Dashboard
============================================================ */
export async function getTeacherStats(teacherId: string) {

  /* =====================================================
     1. CURSOS ACTIVOS DEL DOCENTE
  ===================================================== */
  const { data: cursos, error: cursosError } = await supabase
    .from("cursos")
    .select("id_curso")
    .eq("docente_id", teacherId)
    .eq("estado", "active");

  if (cursosError) throw cursosError;

  const cursosIds = cursos?.map(c => c.id_curso) || [];

  /* =====================================================
     2. ESTUDIANTES INSCRITOS
  ===================================================== */
  const { count: estudiantesCount } = await supabase
    .from("matriculas")
    .select("*", { count: "exact", head: true })
    .in("curso_id", cursosIds);

  /* =====================================================
     3. ACTIVIDADES PENDIENTES (SIN CALIFICAR)
     Se consideran intentos en estado 'en_progreso'
  ===================================================== */
  // Obtener primero los ids de actividades de los cursos del docente
  const { data: actividades, error: actividadesError } = await supabase
    .from("actividades")
    .select("id_actividad")
    .in("curso_id", cursosIds);

  if (actividadesError) throw actividadesError;

  const actividadIds = actividades?.map(a => a.id_actividad) || [];

  const { count: actividadesPendientes } = await supabase
    .from("intentos_actividad")
    .select("*", { count: "exact", head: true })
    .eq("estado", "en_progreso")
    .in("actividad_id", actividadIds);

  /* =====================================================
     4. PRÓXIMAS EVALUACIONES (7 DÍAS)
  ===================================================== */
  const hoy = new Date();
  const semana = new Date();
  semana.setDate(hoy.getDate() + 7);

  const { count: proximasEvaluaciones } = await supabase
    .from("actividades")
    .select("*", { count: "exact", head: true })
    .in("curso_id", cursosIds)
    .gte("fecha_cierre", hoy.toISOString())
    .lte("fecha_cierre", semana.toISOString());

  /* =====================================================
     5. PROMEDIO GENERAL (RESULTADOS)
  ===================================================== */
  const { data: resultados } = await supabase
    .from("resultados_estudiante")
    .select("calificacion")
    .in("curso_id", cursosIds)
    .not("calificacion", "is", null);

  const promedio =
    resultados && resultados.length > 0
      ? (
          resultados.reduce((sum, r) => sum + Number(r.calificacion), 0) /
          resultados.length
        ).toFixed(1)
      : "0.0";

  return {
    activeCourses: cursosIds.length,
    enrolledStudents: estudiantesCount ?? 0,
    pendingActivities: actividadesPendientes ?? 0,
    nextEvaluations: proximasEvaluaciones ?? 0,
    generalAverage: promedio
  };
}


/* ============================================================
   5) Obtener parciales del curso
============================================================ */
export async function getCourseParciales(courseId: string) {
  const { data, error } = await supabase
    .from("parciales")
    .select("*")
    .eq("curso_id", courseId)
    .order("numero", { ascending: true });

  if (error) {
    console.error("❌ Error cargando parciales:", error);
    return [];
  }
  return data;
}

/* ============================================================
   6) Crear actividad
============================================================ */
export async function createActivity(payload: any) {
  const { data, error } = await supabase
    .from("actividades")
    .insert([payload])
    .select();

  if (error) {
    console.error("❌ ERROR al crear actividad:", error);
    return null;
  }

  return data?.[0];
}

/* ============================================================
   7) Eliminar actividad
============================================================ */
export async function deleteActivity(activityId: number) {
  console.log("🗑 Eliminando actividad con borrado manual en cascada…");

  try {
    // 1️⃣ Borrar configuración sonora
    await supabase
      .from("actividad_sonido_config")
      .delete()
      .eq("actividad_id", activityId);

    // 2️⃣ Obtener todas las preguntas relacionadas
    const { data: preguntas } = await supabase
      .from("preguntas")
      .select("id_pregunta")
      .eq("actividad_id", activityId);

    if (preguntas && preguntas.length > 0) {
      const preguntasIds = preguntas.map((p) => p.id_pregunta);

      // 3️⃣ Borrar opciones de respuesta
      await supabase
        .from("opciones_respuesta")
        .delete()
        .in("pregunta_id", preguntasIds);

      // 4️⃣ Borrar preguntas
      await supabase
        .from("preguntas")
        .delete()
        .eq("actividad_id", activityId);
    }

    // 5️⃣ Borrar intentos de actividad
    await supabase
      .from("intentos_actividad")
      .delete()
      .eq("actividad_id", activityId);

    // 6️⃣ Borrar resultados de estudiantes
    await supabase
      .from("resultados_estudiante")
      .delete()
      .eq("actividad_id", activityId);

    // 7️⃣ Borrar la actividad
    const { error: delError } = await supabase
      .from("actividades")
      .delete()
      .eq("id_actividad", activityId);

    if (delError) {
      console.error("❌ Error al eliminar actividad:", delError);
      return false;
    }

    console.log("✅ Actividad eliminada correctamente.");
    return true;

  } catch (err) {
    console.error("❌ Error general en eliminación:", err);
    return false;
  }
}


/* ============================================================
   8) Actualizar actividad
============================================================ */
export async function updateActivity(activityId: number, changes: any) {
  const { error } = await supabase
    .from("actividades")
    .update(changes)
    .eq("id_actividad", activityId);

  if (error) {
    console.error("❌ ERROR al actualizar actividad:", error);
    return false;
  }
  return true;
}

/* ============================================================
   9) Subir archivo TXT a STORAGE
============================================================ */
export async function uploadQuestionsFile(courseId: string, activityId: number, file: File) {
  const filePath = `${courseId}/quiz_${activityId}.txt`;

  const { error } = await supabase.storage
    .from("bancos_preguntas")
    .upload(filePath, file, { upsert: true });

  if (error) {
    console.error("❌ Error subiendo archivo TXT:", error);
    return null;
  }

  return filePath;
}

/* ============================================================
   10) Guardar URL pública en actividad
============================================================ */
export async function attachBankToActivity(activityId: number, filePath: string) {
  const publicUrl = supabase.storage
    .from("bancos_preguntas")
    .getPublicUrl(filePath).data.publicUrl;

  const { error } = await supabase
    .from("actividades")
    .update({ banco_preguntas_url: publicUrl })
    .eq("id_actividad", activityId);

  if (error) {
    console.error("❌ Error guardando URL:", error);
    return false;
  }

  return true;
}

/* ============================================================
   11) Leer archivo TXT localmente (FileReader)
============================================================ */
export async function readFileText(file: File): Promise<string | null> {
  return new Promise((resolve) => {
    const reader = new FileReader();

    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () => resolve(null);

    reader.readAsText(file);
  });
}

/* ============================================================
   12) Parsear preguntas del TXT
============================================================ */
export function parseQuestions(txt: string) {
  const lines = txt.split("\n").map((l) => l.trim()).filter((l) => l.length > 0);

  const questions = [];
  let currentQuestion = null;
  let options = [];

  for (const line of lines) {
    // Detectar un ANSWER:
    if (/^ANSWER:/i.test(line)) {
      if (currentQuestion) {
        const correctLetter = line.replace("ANSWER:", "").trim().toUpperCase();

        // Marcar opción correcta
        options = options.map((opt) => ({
          ...opt,
          es_correcta: opt.letra === correctLetter,
        }));

        // Agregar la pregunta lista
        questions.push({
          enunciado: currentQuestion,
          opciones: options,
        });

        currentQuestion = null;
        options = [];
      }
    } 

    // Detectar opción A), B), C), D)
    else if (/^[A-D]\)/.test(line)) {
      const letra = line[0];
      const texto = line.substring(2).trim();

      options.push({
        letra,
        texto,
        es_correcta: false,
      });
    } 

    // Es un enunciado nuevo
    else {
      currentQuestion = line;
    }
  }

  return questions;
}


/* ============================================================
   13) Crear preguntas en BD
============================================================ */
type ParsedOption = {
  letra?: string;
  texto: string;
  es_correcta: boolean;
};

type ParsedQuestion = {
  enunciado: string;
  opciones: ParsedOption[];
};

export async function createQuestions(activityId: number, parsedQuestions: ParsedQuestion[]) {
  for (const q of parsedQuestions) {

    // Crear pregunta
    const { data: pregunta, error: errP } = await supabase
      .from("preguntas")
      .insert({
        actividad_id: activityId,
        enunciado: q.enunciado,
        tipo: "opcion_multiple",
        puntaje: 1,
      })
      .select()
      .single();

    if (errP) {
      console.error("❌ Error guardando pregunta:", errP);
      continue;
    }

    // Crear opciones
    const rows = q.opciones.map((op) => ({
      pregunta_id: pregunta.id_pregunta,
      texto: op.texto,
      es_correcta: op.es_correcta,
    }));

    const { error: errOpt } = await supabase
      .from("opciones_respuesta")
      .insert(rows);

    if (errOpt) {
      console.error("❌ Error guardando opciones:", errOpt);
    }
  }

  return true;
}


/* ============================================================
   14) Obtener preguntas
============================================================ */
export async function getQuestions(activityId: number) {
  const { data, error } = await supabase
    .from("preguntas")
    .select("id_pregunta, enunciado, tipo, puntaje")
    .eq("actividad_id", activityId)
    .order("id_pregunta");

  if (error) {
    console.error("❌ Error cargando preguntas:", error);
    return [];
  }

  return data;
}

/* ============================================================
   15) Crear configuración sonora para una actividad
============================================================ */
export async function createActivitySoundConfig(payload: any) {
  const { data, error } = await supabase
    .from("actividad_sonido_config")
    .insert([payload])
    .select()
    .maybeSingle();

  if (error) {
    console.error("❌ Error creando configuración sonora:", error);
    return null;
  }

  return data;
}

/* ============================================================
   16) Obtener configuración sonora de una actividad
============================================================ */
export async function getActivitySoundConfig(activityId: number) {
  const { data, error } = await supabase
    .from("actividad_sonido_config")
    .select("*")
    .eq("actividad_id", activityId)
    .maybeSingle();

  if (error) {
    console.error("❌ Error obteniendo config sonora:", error);
    return null;
  }

  return data;
}

/* ============================================================
   17) Actualizar configuración sonora
============================================================ */
export async function updateActivitySoundConfig(activityId: number, changes: any) {
  const { error } = await supabase
    .from("actividad_sonido_config")
    .update(changes)
    .eq("actividad_id", activityId);

  if (error) {
    console.error("❌ Error actualizando config sonora:", error);
    return false;
  }

  return true;
}

/* ============================================================
   18) Eliminar config sonora (si la actividad se elimina)
============================================================ */
export async function deleteActivitySoundConfig(activityId: number) {
  const { error } = await supabase
    .from("actividad_sonido_config")
    .delete()
    .eq("actividad_id", activityId);

  if (error) {
    console.error("❌ Error eliminando config sonora:", error);
    return false;
  }

  return true;
}


/* ============================================================
   19) Obtener calificaciones del profesor
============================================================ */
/* ============================================================
   Obtener actividades + calificaciones del docente
============================================================ */
export async function getTeacherGrades(teacherId: string) {

  /* ============================================================
     1️⃣ Cursos del docente
  ============================================================ */
  const { data: cursos, error: cursosError } = await supabase
    .from("cursos")
    .select("id_curso, titulo")
    .eq("docente_id", teacherId);

  if (cursosError || !cursos?.length) {
    console.error("❌ Error obteniendo cursos:", cursosError);
    return [];
  }

  const cursoIds = cursos.map(c => c.id_curso);

  /* ============================================================
     2️⃣ Estudiantes matriculados por curso
  ============================================================ */
  const { data: matriculas, error: matriculasError } = await supabase
    .from("matriculas")
    .select(`
      curso_id,
      usuario_id,
      usuarios (
        first_name,
        last_name
      )
    `)
    .in("curso_id", cursoIds);

  if (matriculasError) {
    console.error("❌ Error obteniendo matrículas:", matriculasError);
    return [];
  }

  // 🔹 Agrupar estudiantes por curso
  const studentsByCourse: Record<string, any[]> = {};
  matriculas.forEach((m: any) => {
    if (!studentsByCourse[m.curso_id]) {
      studentsByCourse[m.curso_id] = [];
    }
    studentsByCourse[m.curso_id].push({
      id: m.usuario_id,
      name: `${m.usuarios.first_name} ${m.usuarios.last_name}`
    });
  });

  /* ============================================================
     3️⃣ Actividades + intentos
  ============================================================ */
  const { data: actividades, error } = await supabase
    .from("actividades")
    .select(`
      id_actividad,
      titulo,
      curso_id,
      intentos_actividad (
        id_intento,
        calificacion_total,
        estado,
        usuario_id
      )
    `)
    .in("curso_id", cursoIds)
    .order("creado_en", { ascending: false });

  if (error) {
    console.error("❌ Error obteniendo actividades:", error);
    return [];
  }

  /* ============================================================
     4️⃣ Normalización FINAL (GRADEBOOK REAL)
  ============================================================ */
  const rows: any[] = [];

  actividades.forEach((actividad: any) => {
    const curso = cursos.find(c => c.id_curso === actividad.curso_id);
    const students = studentsByCourse[actividad.curso_id] || [];

    students.forEach((student) => {
      const intento = actividad.intentos_actividad?.find(
        (i: any) => i.usuario_id === student.id
      );

      rows.push({
        id: `${actividad.id_actividad}-${student.id}`,
        studentId: student.id,
        studentName: student.name,
        course: curso?.titulo ?? "—",
        activity: actividad.titulo,
        grade: intento?.calificacion_total ?? "-",
        status: intento?.calificacion_total != null ? "graded" : "pending"
      });
    });
  });

  return rows;
}

