import { useEffect, useMemo, useState } from "react";
import { TeacherNavbar } from "./TeacherNavbar";
import { Footer } from "../Footer";
import { supabase } from "../../lib/supabaseClient";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Legend
} from "recharts";

/* ============================================================
   HELPERS UX
============================================================ */
function getLevel(value: number) {
  if (value >= 85) return { label: "Alto", color: "green" };
  if (value >= 70) return { label: "Medio", color: "yellow" };
  return { label: "Bajo", color: "red" };
}

function LevelBadge({ value }: { value: number }) {
  const level = getLevel(value);
  const styles: any = {
    green: "bg-green-100 text-green-700",
    yellow: "bg-yellow-100 text-yellow-700",
    red: "bg-red-100 text-red-700"
  };

  return (
    <span className={`px-3 py-1 rounded-full text-xs font-semibold ${styles[level.color]}`}>
      {level.label}
    </span>
  );
}

/* ============================================================
   PROPS
============================================================ */
interface Props {
  teacherName: string;
  teacherId: string;
  currentView: string;
  onNavigate: (view: string) => void;
  onLogout: () => void;
}

export function TeacherAnalyticsDashboard({
  teacherName,
  teacherId,
  currentView,
  onNavigate,
  onLogout
}: Props) {

  const [courses, setCourses] = useState<any[]>([]);
  const [students, setStudents] = useState<any[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [selectedStudentId, setSelectedStudentId] = useState("");

  const [studentAvg, setStudentAvg] = useState<number | null>(null);
  const [studentActivities, setStudentActivities] = useState<any[]>([]);
  const [studentSoundStats, setStudentSoundStats] = useState<any[]>([]);
  const [coursesAvgChart, setCoursesAvgChart] = useState<any[]>([]);

  /* ============================================================
     CARGA DE DATOS
  ============================================================ */
  useEffect(() => {
    supabase
      .from("cursos")
      .select("id_curso, titulo")
      .eq("docente_id", teacherId)
      .then(({ data }) => {
        setCourses(data ?? []);
        if (data?.length) setSelectedCourseId(data[0].id_curso);
      });
  }, [teacherId]);

  useEffect(() => {
    if (!selectedCourseId) return;

    supabase
      .from("matriculas")
      .select("usuario_id, usuarios(first_name, last_name)")
      .eq("curso_id", selectedCourseId)
      .then(({ data }) => {
        const parsed = (data ?? []).map((r: any) => ({
          usuario_id: r.usuario_id,
          estudiante: `${r.usuarios.first_name} ${r.usuarios.last_name}`
        }));
        setStudents(parsed);
        if (parsed.length) setSelectedStudentId(parsed[0].usuario_id);
      });
  }, [selectedCourseId]);

  useEffect(() => {
    if (!selectedStudentId || !selectedCourseId) return;

    supabase
      .from("attention_sessions")
      .select(`
        avg_attention_score,
        actividades!inner(
          titulo,
          sonido_habilitado,
          curso_id
        )
      `)
      .eq("usuario_id", selectedStudentId)
      .eq("actividades.curso_id", selectedCourseId)
      .not("avg_attention_score", "is", null)
      .then(({ data }) => {
        if (!data?.length) {
          setStudentAvg(null);
          setStudentActivities([]);
          setStudentSoundStats([]);
          return;
        }

        const avg =
          data.reduce((a, b) => a + Number(b.avg_attention_score), 0) / data.length;
        setStudentAvg(avg);

        const grouped: any = {};
        data.forEach((r: any) => {
          const key = r.actividades.titulo;
          if (!grouped[key]) {
            grouped[key] = {
              titulo: key,
              sonido: r.actividades.sonido_habilitado,
              values: []
            };
          }
          grouped[key].values.push(Number(r.avg_attention_score));
        });

        const acts = Object.values(grouped).map((a: any) => ({
          actividad_titulo: a.titulo,
          sonido_habilitado: a.sonido,
          avg_attention_score:
            a.values.reduce((x: number, y: number) => x + y, 0) / a.values.length
        }));

        setStudentActivities(acts);

        const con = acts.filter(a => a.sonido_habilitado);
        const sin = acts.filter(a => !a.sonido_habilitado);

        setStudentSoundStats([
          {
            name: "Con Sonido",
            promedio: con.reduce((a, b) => a + b.avg_attention_score, 0) / (con.length || 1)
          },
          {
            name: "Sin Sonido",
            promedio: sin.reduce((a, b) => a + b.avg_attention_score, 0) / (sin.length || 1)
          }
        ]);
      });
  }, [selectedStudentId, selectedCourseId]);

  useEffect(() => {
    if (!courses.length) return;

    supabase
      .from("vw_concentracion_por_curso")
      .select("curso_id, avg_attention_score, cursos!inner(titulo)")
      .in("curso_id", courses.map(c => c.id_curso))
      .then(({ data }) => {
        const parsed = (data ?? []).map((c: any) => ({
          curso: c.cursos.titulo,
          promedio: Number(c.avg_attention_score)
        }));
        setCoursesAvgChart(parsed);
      });
  }, [courses]);

  /* ============================================================
     DATASETS
  ============================================================ */
  const activityData = useMemo(
    () =>
      studentActivities.map(a => ({
        name: a.actividad_titulo,
        promedio: a.avg_attention_score
      })),
    [studentActivities]
  );

  const activitySoundData = useMemo(
    () =>
      studentActivities.map(a => ({
        actividad: a.actividad_titulo,
        conSonido: a.sonido_habilitado ? a.avg_attention_score : 0,
        sinSonido: !a.sonido_habilitado ? a.avg_attention_score : 0
      })),
    [studentActivities]
  );

  const cursoTable = useMemo(() => {
    const sorted = [...coursesAvgChart].sort((a, b) => b.promedio - a.promedio);
    return sorted;
  }, [coursesAvgChart]);

  const insightText = useMemo(() => {
    if (studentAvg === null) return null;

    const con = studentSoundStats?.find((x: any) => x.name === "Con Sonido")?.promedio ?? null;
    const sin = studentSoundStats?.find((x: any) => x.name === "Sin Sonido")?.promedio ?? null;

    if (con === null || sin === null) {
      return `El estudiante presenta un nivel de concentración ${getLevel(studentAvg).label.toLowerCase()}.`;
    }

    const mejor = con > sin ? "con sonido" : "sin sonido";
    const diff = Math.abs(con - sin);
    return `El estudiante presenta un nivel de concentración ${getLevel(studentAvg).label.toLowerCase()}, con mejor desempeño ${mejor} (diferencia aprox. ${diff.toFixed(2)} puntos).`;
  }, [studentAvg, studentSoundStats]);

  /* ============================================================
     UI
  ============================================================ */
  return (
    <div className="min-h-screen bg-[#ececec] flex flex-col">
      <TeacherNavbar {...{ teacherName, currentView, onNavigate, onLogout }} />

      <main className="max-w-7xl mx-auto px-6 py-8 space-y-10">

        {/* SELECTORES */}
        <div className="flex flex-wrap gap-4">
          <select
            className="p-3 rounded-xl border w-full md:w-1/3 bg-white"
            value={selectedCourseId}
            onChange={e => setSelectedCourseId(e.target.value)}
          >
            {courses.map(c => (
              <option key={c.id_curso} value={c.id_curso}>
                {c.titulo}
              </option>
            ))}
          </select>

          <select
            className="p-3 rounded-xl border w-full md:w-1/3 bg-white"
            value={selectedStudentId}
            onChange={e => setSelectedStudentId(e.target.value)}
          >
            {students.map(s => (
              <option key={s.usuario_id} value={s.usuario_id}>
                {s.estudiante}
              </option>
            ))}
          </select>
        </div>

        {/* KPIs */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <Stat title="Promedio Estudiante" value={studentAvg} />
          <Stat title="Con Sonido" value={studentSoundStats?.[0]?.promedio} />
          <Stat title="Sin Sonido" value={studentSoundStats?.[1]?.promedio} />
        </div>

        {/* INSIGHT */}
        {insightText && (
          <div className="bg-white rounded-2xl border p-5">
            <p className="text-sm text-gray-700">
              <span className="font-semibold text-[#006d6f]">Lectura rápida:</span>{" "}
              {insightText}
            </p>
          </div>
        )}

        {/* ============================================================
            1) PROMEDIO POR ACTIVIDAD  (GRÁFICA + TABLA)
        ============================================================ */}
        <TwoColSection title="Promedio por Actividad">
          <ChartWrapper>
            <BarChart data={activityData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="promedio" fill="#006d6f" />
            </BarChart>
          </ChartWrapper>

          <TableActividad data={studentActivities} />
        </TwoColSection>

        {/* ============================================================
            2) CON / SIN SONIDO POR ACTIVIDAD  (GRÁFICA + TABLA)
        ============================================================ */}
        <TwoColSection title="Con / Sin Sonido por Actividad">
          <ChartWrapper>
            <BarChart data={activitySoundData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="actividad" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Bar dataKey="conSonido" fill="#00bfbf" />
              <Bar dataKey="sinSonido" fill="#f4d7dd" />
            </BarChart>
          </ChartWrapper>

          <TableSonido data={studentActivities} />
        </TwoColSection>

        {/* ============================================================
            3) PROMEDIO GENERAL DEL ESTUDIANTE (SONIDO) (GRÁFICA + TABLA)
        ============================================================ */}
        <TwoColSection title="Promedio General del Estudiante (Sonido)">
          <ChartWrapper>
            <BarChart data={studentSoundStats}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="name" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="promedio" fill="#006d6f" />
            </BarChart>
          </ChartWrapper>

          <TableSoundGeneral data={studentSoundStats} />
        </TwoColSection>

        {/* ============================================================
            4) PROMEDIO GENERAL POR CURSO (TODOS LOS ESTUDIANTES) (GRÁFICA + TABLA)
        ============================================================ */}
        <TwoColSection title="Promedio General por Curso (Todos los Estudiantes)">
          <ChartWrapper>
            <BarChart data={coursesAvgChart}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="curso" />
              <YAxis />
              <Tooltip />
              <Bar dataKey="promedio" fill="#006d6f" />
            </BarChart>
          </ChartWrapper>

          <TableCurso data={cursoTable} />
        </TwoColSection>

      </main>

      <Footer />
    </div>
  );
}

/* ============================================================
   COMPONENTES UI
============================================================ */
function Stat({ title, value }: any) {
  return (
    <div className="bg-white p-6 rounded-2xl text-center border">
      <p className="text-gray-500">{title}</p>
      <p className="text-3xl font-bold text-[#006d6f]">
        {typeof value === "number" ? value.toFixed(2) : "—"}
      </p>
      {typeof value === "number" && (
        <div className="mt-2 flex justify-center">
          <LevelBadge value={value} />
        </div>
      )}
    </div>
  );
}

function TwoColSection({ title, children }: any) {
  return (
    <section className="space-y-4">
      <h3 className="text-xl font-bold">{title}</h3>
      {/* más aire + responsive real */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-8 items-start">
        {children}
      </div>
    </section>
  );
}

function ChartWrapper({ children }: any) {
  return (
    <div className="bg-white p-6 rounded-2xl border">
      <ResponsiveContainer width="100%" height={320}>
        {children}
      </ResponsiveContainer>
    </div>
  );
}

/* ==================== TABLAS ==================== */
function TableActividad({ data }: any) {
  return (
    <TableBox
      headers={["Actividad", "Promedio", "Nivel", "Sonido"]}
    >
      {data.map((a: any, i: number) => (
        <tr key={i} className="border-t">
          <td className="p-3">{a.actividad_titulo}</td>
          <td className="p-3 font-semibold">{Number(a.avg_attention_score).toFixed(2)}</td>
          <td className="p-3"><LevelBadge value={Number(a.avg_attention_score)} /></td>
          <td className="p-3">{a.sonido_habilitado ? "Sí" : "No"}</td>
        </tr>
      ))}
    </TableBox>
  );
}

function TableSonido({ data }: any) {
  return (
    <TableBox
      headers={["Actividad", "Con sonido", "Sin sonido"]}
    >
      {data.map((a: any, i: number) => (
        <tr key={i} className="border-t">
          <td className="p-3">{a.actividad_titulo}</td>
          <td className="p-3 font-semibold">
            {a.sonido_habilitado ? Number(a.avg_attention_score).toFixed(2) : "—"}
          </td>
          <td className="p-3 font-semibold">
            {!a.sonido_habilitado ? Number(a.avg_attention_score).toFixed(2) : "—"}
          </td>
        </tr>
      ))}
    </TableBox>
  );
}

function TableSoundGeneral({ data }: any) {
  return (
    <TableBox headers={["Grupo", "Promedio", "Nivel"]}>
      {(data ?? []).map((r: any, i: number) => (
        <tr key={i} className="border-t">
          <td className="p-3">{r.name}</td>
          <td className="p-3 font-semibold">{Number(r.promedio).toFixed(2)}</td>
          <td className="p-3"><LevelBadge value={Number(r.promedio)} /></td>
        </tr>
      ))}
    </TableBox>
  );
}

function TableCurso({ data }: any) {
  return (
    <TableBox headers={["Curso", "Promedio", "Nivel"]}>
      {data.map((c: any, i: number) => (
        <tr key={i} className="border-t">
          <td className="p-3">{c.curso}</td>
          <td className="p-3 font-semibold">{Number(c.promedio).toFixed(2)}</td>
          <td className="p-3"><LevelBadge value={Number(c.promedio)} /></td>
        </tr>
      ))}
    </TableBox>
  );
}

function TableBox({ headers, children }: any) {
  return (
    <div className="bg-white rounded-2xl border overflow-hidden">
      <div className="px-5 py-4 border-b">
        <p className="font-semibold text-[#006d6f] text-sm">
          Resumen en tabla (para lectura rápida)
        </p>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-[#006d6f] text-white">
            <tr>
              {headers.map((h: string, idx: number) => (
                <th key={idx} className="p-3 text-left whitespace-nowrap">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y">{children}</tbody>
        </table>
      </div>
    </div>
  );
}
