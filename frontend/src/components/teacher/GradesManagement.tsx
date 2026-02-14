import { TeacherNavbar } from "./TeacherNavbar";
import { Footer } from "../Footer";
import { Download, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { getTeacherGrades } from "../../lib/teacherApi";

interface GradesManagementProps {
  teacherId: string;
  teacherName: string;
  currentView: string;
  onNavigate: (view: string) => void;
  onLogout: () => void;
}

interface Grade {
  id: number;
  studentId: string;
  studentName: string;
  course: string;
  activity: string;
  grade: number | string;
  status: "graded"  | "submitted";
}

export function GradesManagement({
  teacherId,
  teacherName,
  currentView,
  onNavigate,
  onLogout
}: GradesManagementProps) {

  const [grades, setGrades] = useState<Grade[]>([]);
  const [searchTerm, setSearchTerm] = useState("");

  /* ============================================================
     CARGA DINÁMICA DE CALIFICACIONES DEL DOCENTE
  ============================================================ */
  useEffect(() => {
    if (!teacherId) return;

    async function loadGrades() {
      try {
        const data = await getTeacherGrades(teacherId);
        setGrades(data);
      } catch (error) {
        console.error("❌ Error cargando calificaciones:", error);
      }
    }

    loadGrades();
  }, [teacherId]);

  const filteredGrades = grades.filter(grade =>
    grade.studentName.toLowerCase().includes(searchTerm.toLowerCase()) ||
    grade.course.toLowerCase().includes(searchTerm.toLowerCase()) ||
    grade.activity.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const getStatusBadge = (status: string) => {
    const styles = {
      graded: { bg: "#d4edda", text: "#155724", label: "Calificada" },
      pending: { bg: "#fff3cd", text: "#856404", label: "Pendiente" }
    };
    const style = styles[status as keyof typeof styles];

    return (
      <span
        className="px-3 py-1 rounded-full"
        style={{ backgroundColor: style.bg, color: style.text, fontWeight: 500 }}
      >
        {style.label}
      </span>
    );
  };

  const handleExportExcel = () => {
    alert("Exportando calificaciones a Excel...");
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#ececec]">
      <TeacherNavbar
        teacherName={teacherName}
        currentView={currentView}
        onNavigate={onNavigate}
        onLogout={onLogout}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-8">
        <div className="mb-8">
          <h2 className="text-[#333333] mb-2" style={{ fontWeight: 700 }}>
            Gestión de Calificaciones
          </h2>
          <p className="text-[#006d6f]" style={{ fontWeight: 500 }}>
            Califica actividades y proporciona retroalimentación a tus estudiantes
          </p>
        </div>

        {/* Action Bar */}
        <div className="flex flex-col md:flex-row gap-4 mb-6">
          <div className="flex-1 relative">
            <Search className="absolute left-4 top-1/2 transform -translate-y-1/2 w-5 h-5 text-[#797979]" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Buscar por estudiante, curso o actividad..."
              className="w-full rounded-xl border border-[#797979] bg-white pl-12 pr-4 py-3 text-[#333333] focus:outline-none focus:border-[#006d6f]"
              style={{ fontWeight: 500 }}
            />
          </div>

          <button
            onClick={handleExportExcel}
            className="flex items-center justify-center gap-2 rounded-xl border border-[#797979] bg-[#006d6f] text-white px-6 py-3 hover:bg-[#00595a]"
            style={{ fontWeight: 500, boxShadow: "3px 3px 3px rgba(0, 0, 0, 0.1)" }}
          >
            <Download className="w-4 h-4" />
            Exportar Excel
          </button>
        </div>

        {/* Grades Table */}
        <div
          className="bg-white rounded-2xl border border-[#797979] overflow-hidden mb-6"
          style={{ boxShadow: "5px 5px 5px rgba(0, 0, 0, 0.1)" }}
        >
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-[#006d6f] text-white">
                <tr>
                  <th className="px-6 py-4 text-left">Estudiante</th>
                  <th className="px-6 py-4 text-left">Curso</th>
                  <th className="px-6 py-4 text-left">Actividad</th>
                  <th className="px-6 py-4 text-left">Nota</th>
                  <th className="px-6 py-4 text-left">Estado</th>
                </tr>
              </thead>

              <tbody>
                {filteredGrades.map((grade, index) => (
                  <tr key={grade.id} className={index % 2 === 0 ? "bg-white" : "bg-[#ececec]"}>
                    <td className="px-6 py-4">{grade.studentName}</td>
                    <td className="px-6 py-4">{grade.course}</td>
                    <td className="px-6 py-4">{grade.activity}</td>
                    <td className="px-6 py-4 font-semibold">{grade.grade}</td>
                    <td className="px-6 py-4">{getStatusBadge(grade.status)}</td>
                  </tr>
                ))}
              </tbody>

            </table>
          </div>
        </div>

      </main>

      <Footer />
    </div>
  );
}
