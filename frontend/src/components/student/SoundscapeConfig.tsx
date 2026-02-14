// frontend/src/components/student/SoundscapeConfig.tsx
import { useEffect, useRef, useState } from "react";
import {
  Headphones,
  Volume2,
  VolumeX,
  Play,
  ArrowLeft,
  Brain,
  Wind,
  Coffee,
  Trees,
  CloudRain,
  Upload,
  Sparkles,
} from "lucide-react";
import { Footer } from "../Footer";
import { supabase } from "../../lib/supabaseClient";

interface SoundscapeConfigProps {
  courseTitle: string;
  examType: string;
  onBack: () => void;
  onStartExam: () => void;
  soundscapesEnabled?: boolean;
}

interface SoundscapeOption {
  id: number;
  name: string;
  description: string;
  icon: React.ReactNode;
  audioUrl: string | null;
}

function getIconForCategory(categoria: string | null): React.ReactNode {
  if (!categoria) return <Headphones className="w-8 h-8" />;

  const cat = categoria.toLowerCase();
  if (cat.includes("blanco") || cat.includes("white")) return <Wind className="w-8 h-8" />;
  if (cat.includes("café") || cat.includes("cafe") || cat.includes("brown")) return <Coffee className="w-8 h-8" />;
  if (cat.includes("verde") || cat.includes("green")) return <Trees className="w-8 h-8" />;
  if (cat.includes("natural") || cat.includes("lluvia") || cat.includes("rain")) return <CloudRain className="w-8 h-8" />;
  if (cat.includes("personal")) return <Upload className="w-8 h-8" />;

  return <Headphones className="w-8 h-8" />;
}

function normalizeCategory(raw: string | null): "agua" | "aves" | "viento" | "insectos" | "otros" {
  if (!raw) return "otros";

  const c = raw
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, ""); // quita acentos

  if (c.includes("agua") || c.includes("rain") || c.includes("water"))
    return "agua";

  if (c.includes("ave") || c.includes("bird"))
    return "aves";

  if (c.includes("viento") || c.includes("wind"))
    return "viento";

  if (c.includes("insect") || c.includes("cricket") || c.includes("mosquito"))
    return "insectos";

  return "otros";
}


export function SoundscapeConfig({
  courseTitle,
  examType,
  onBack,
  onStartExam,
  soundscapesEnabled = true,
}: SoundscapeConfigProps) {
  const [options, setOptions] = useState<SoundscapeOption[]>([]);
  const [selectedSoundId, setSelectedSoundId] = useState<number | null>(null);
  const [volume, setVolume] = useState(50);
  //const [intensity, setIntensity] = useState(50);
  const [isPreviewPlaying, setIsPreviewPlaying] = useState(false);

  const groupedByCategory = options.reduce((acc: any, sound: any) => {
    const category = sound.category || "otros";
    if (!acc[category]) acc[category] = [];
    acc[category].push(sound);
    return acc;
  }, {});

  // ===============================
  // 🎥 ESTADO TEMPORAL DE CÁMARA
  // ===============================
  const [cameraOn, setCameraOn] = useState(false);
  const cameraStreamRef = useRef<MediaStream | null>(null);

  const enableCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      cameraStreamRef.current = stream;
      setCameraOn(true);
    } catch (err) {
      alert("⚠️ Debes permitir el acceso a la cámara para continuar.");
      setCameraOn(false);
    }
  };

  const disableCamera = () => {
    if (cameraStreamRef.current) {
      cameraStreamRef.current.getTracks().forEach(t => t.stop());
      cameraStreamRef.current = null;
    }
    setCameraOn(false);
  };


  function formatCategoryLabel(cat: string) {
    switch (cat) {
      case "agua":
        return "🌊 Agua";
      case "aves":
        return "🐦 Aves";
      case "viento":
        return "🍃 Viento";
      case "insectos":
        return "🦗 Insectos";
      default:
        return "🎧 Otros";
    }
  }




  const audioRef = useRef<HTMLAudioElement | null>(null);

  // ✅ FIX: función central para detener y limpiar el audio (sin tocar UI)
  const stopAndCleanupAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current.src = "";
      audioRef.current = null;
    }
    setIsPreviewPlaying(false);
  };

  // ✅ FIX: cleanup automático al salir/desmontar el componente (cambio de vista)
  useEffect(() => {
    return () => {
      stopAndCleanupAudio();
    };
  }, []);

  /* ============================
        1) CARGAR SONIDOS
  ============================ */
  useEffect(() => {
    async function loadSoundscapes() {
      const { data, error } = await supabase
        .from("paisajes_sonoros")
        .select(
          "id_sonido, nombre, descripcion, categoria, archivo_audio, habilitado, habilitado_estudiantes"
        )
        .eq("habilitado", true)
        .eq("habilitado_estudiantes", true);

      if (error) {
        console.error("❌ Error cargando paisajes sonoros:", error);
        return;
      }

      const opts = (data || []).map((row: any) => ({
        id: row.id_sonido,
        name: row.nombre,
        description: row.descripcion || "",
        icon: getIconForCategory(row.categoria),
        audioUrl: row.archivo_audio || null,
        category: normalizeCategory(row.categoria),
      }));


      setOptions(opts);

      if (opts.length > 0) {
        const first = opts[0];
        setSelectedSoundId(first.id);

        // 🔥 FIX: crear el audio inmediatamente
        if (first.audioUrl) {
          const audio = new Audio(first.audioUrl);
          audio.preload = "auto";
          audio.crossOrigin = "anonymous";
          audio.loop = true;
          audio.volume = volume / 100;
          audioRef.current = audio;
        }
      }

    }

    loadSoundscapes();
  }, []);

  /* ============================
        2) CREAR / LIMPIAR AUDIO
  ============================ */
  useEffect(() => {
    const selected = options.find((o) => o.id === selectedSoundId);

    // ✅ FIX: usa la función central (equivalente a lo que ya hacías, pero más seguro)
    stopAndCleanupAudio();

    if (!selected?.audioUrl) return;

    const audio = new Audio(selected.audioUrl);

    audio.preload = "auto";
    audio.crossOrigin = "anonymous";
    audio.loop = true;
    audio.volume = volume / 100;

    audioRef.current = audio;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedSoundId, options]);

  /* ============================
        3) ACTUALIZAR VOLUMEN
  ============================ */
  useEffect(() => {
    if (audioRef.current) audioRef.current.volume = volume / 100;
  }, [volume]);

  /* ============================
        4) PREVIEW
  ============================ */
  const handlePreview = async () => {
    const audio = audioRef.current;

    if (!audio) {
      console.warn("⚠️ No hay audio para reproducir.");
      return;
    }

    if (!isPreviewPlaying) {
      try {
        await audio.play();
        setIsPreviewPlaying(true);
      } catch (err) {
        console.error("❌ Error al reproducir:", err);
      }
    } else {
      // ✅ FIX: además de pausar, reinicia a 0 para evitar que quede “vivo”
      audio.pause();
      audio.currentTime = 0;
      setIsPreviewPlaying(false);
    }
  };

  /* ============================
      B — SI NO HAY SONIDO
  ============================ */
  if (!soundscapesEnabled) {
    return (
      <div className="min-h-screen flex flex-col bg-[#ececec]">
        <div className="w-full h-1 bg-[#006d6f]"></div>

        <main className="flex-1 max-w-4xl w-full mx-auto px-6 py-8">
          <div className="flex items-center gap-4 mb-6">
            <button
              onClick={() => {
                // ✅ FIX: por seguridad, limpiar cualquier audio antes de volver
                stopAndCleanupAudio();
                onBack();
              }}
              className="flex items-center gap-2 text-[#006d6f] hover:text-[#00bfbf]"
            >
              <ArrowLeft className="w-5 h-5" />
              <span>Volver</span>
            </button>
          </div>

          <div className="rounded-2xl border border-[#cccccc] bg-white p-8 text-center shadow-md">
            <div className="w-20 h-20 rounded-full bg-gradient-to-br from-[#006d6f] to-[#00bfbf] flex items-center justify-center mx-auto mb-6">
              <Brain className="w-10 h-10 text-white" />
            </div>

            <h1 className="text-[#006d6f] font-bold mb-4">Preparado para empezar tu examen</h1>

            <p className="text-[#666666] mb-6 max-w-2xl mx-auto">
              Lee las instrucciones cuidadosamente y comienza cuando estés listo.
            </p>

            <div className="mb-6 flex items-center justify-center gap-2">
              <span className="font-semibold text-[#006d6f]">{courseTitle}</span>
              <span className="text-[#999999]">•</span>
              <span className="text-[#666666]">{examType}</span>
            </div>

            <button
              onClick={() => {
                // 🔥 GUARDAR SONIDO SELECCIONADO PARA EL EXAMEN
                if (selectedSoundId) {
                  const selected = options.find(o => o.id === selectedSoundId);
                  if (selected?.audioUrl) {
                    localStorage.setItem("examSoundUrl", selected.audioUrl);
                    localStorage.setItem("examSoundVolume", String(volume));
                    localStorage.setItem("examSoundName", selected.name);
                  }
                }

                // lo que ya tenías
                stopAndCleanupAudio();
                localStorage.setItem("attentionActive", "true");
                onStartExam();
              }}

              className="flex-1 rounded-2xl bg-[#006d6f] text-white px-8 py-4 hover:bg-[#005555]"
            >
              Iniciar Examen
            </button>
          </div>
        </main>

        <Footer />
      </div>
    );
  }

  /* ============================
      A — CONFIGURACIÓN COMPLETA
  ============================ */
  return (
    <div className="min-h-screen flex flex-col bg-[#ececec]">
      <div className="w-full h-1 bg-[#006d6f]"></div>

      <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-8">
        <div className="flex items-center gap-4 mb-6">
          <button
            onClick={() => {
              // ✅ FIX: detener audio al volver
              stopAndCleanupAudio();
              onBack();
            }}
            className="flex items-center gap-2 text-[#006d6f] hover:text-[#00bfbf]"
          >
            <ArrowLeft className="w-5 h-5" />
            <span>Volver</span>
          </button>
        </div>

        {/* ============================================
              SELECTOR DE SONIDOS
        ============================================ */}
        <div className="mb-8">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-12 h-12 rounded-full bg-[#00bfbf] flex items-center justify-center">
              <Headphones className="w-6 h-6 text-white" />
            </div>
            <h1 className="text-[#006d6f] font-bold">Configuración del Entorno Sonoro</h1>
          </div>
          <p className="text-[#666666] max-w-4xl">
            Selecciona el tipo de sonido que deseas utilizar durante tu prueba.
          </p>
        </div>

        {/* GRID */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* LEFT PANEL */}
          <div className="lg:col-span-2 space-y-8">
            <div>
              <h3 className="text-[#333333] font-semibold mb-4">
                Selecciona tu Paisaje Sonoro
              </h3>

              {options.length === 0 ? (
                <p className="text-[#666666]">
                  No hay paisajes sonoros disponibles.
                </p>
              ) : (
                <div className="space-y-10">
                  {Object.entries(groupedByCategory).map(([category, sounds]: any) => (
                    <div key={category} className="space-y-4">

                      {/* LABEL DE CATEGORÍA */}
                      <h4 className="text-[#006d6f] font-bold text-lg">
                        {formatCategoryLabel(category)}
                      </h4>

                      {/* GRID SOLO PARA LOS SONIDOS */}
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        {sounds.map((option: any) => (
                          <button
                            key={option.id}
                            onClick={() => setSelectedSoundId(option.id)}
                            className={`rounded-2xl border-2 bg-white p-6 text-left transition-all ${
                              selectedSoundId === option.id
                                ? "border-[#00bfbf] shadow-lg"
                                : "border-[#cccccc]"
                            }`}
                          >
                            <div className="flex items-start gap-4">
                              <div
                                className={`rounded-full p-3 ${
                                  selectedSoundId === option.id
                                    ? "bg-[#00bfbf] text-white"
                                    : "bg-[#ececec] text-[#006d6f]"
                                }`}
                              >
                                {option.icon}
                              </div>

                              <div>
                                <h4
                                  className={`font-semibold mb-2 ${
                                    selectedSoundId === option.id
                                      ? "text-[#006d6f]"
                                      : "text-[#333333]"
                                  }`}
                                >
                                  {option.name}
                                </h4>

                                <p className="text-[#666666] text-sm">
                                  {option.description}
                                </p>
                              </div>
                            </div>
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}

            </div>

            {/* VOLUME + INTENSITY */}
            <div className="rounded-2xl border border-[#cccccc] bg-white p-8 shadow-md">
              <h3 className="text-[#333333] font-semibold mb-6">Ajustes de Audio</h3>

              {/* Volume */}
              <div className="mb-8">
                <div className="flex justify-between mb-3">
                  <label className="text-[#333333] font-medium">Control de Volumen</label>
                  <span className="text-[#006d6f] font-semibold">{volume}%</span>
                </div>

                <div className="flex items-center gap-4">
                  <VolumeX className="text-[#999999]" />
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={volume}
                    onChange={(e) => setVolume(Number(e.target.value))}
                    className="flex-1"
                  />
                  <Volume2 className="text-[#006d6f]" />
                </div>
              </div>


              {/*Intensity 
              <div className="mb-6">
                <div className="flex justify-between mb-3">
                  <label className="text-[#333333] font-medium">
                    Intensidad / Profundidad
                  </label>
                  <span className="text-[#006d6f] font-semibold">{intensity}%</span>
                </div>

                <input
                  type="range"
                  min="0"
                  max="100"
                  value={intensity}
                  onChange={(e) => setIntensity(Number(e.target.value))}
                  className="w-full"
                />
              </div>*/}

              {/* PREVIEW BUTTON */}
              <button
                onClick={handlePreview}
                disabled={!audioRef.current}
                className={`w-full rounded-xl border px-6 py-3 flex justify-center items-center gap-2 ${
                  isPreviewPlaying
                    ? "bg-[#00bfbf] text-white"
                    : "bg-[#ececec] text-[#333333] hover:bg-[#d8d8d8]"
                }`}
              >
                <Play className="w-5 h-5" />
                {isPreviewPlaying ? "Reproduciendo..." : "Previsualizar Sonido"}
              </button>
            </div>

            {/* ===============================
                🎥 CONTROL DE CÁMARA
            =============================== */}
            <div className="rounded-2xl border border-[#cccccc] bg-white p-6 shadow-md">
              <h3 className="text-[#333333] font-semibold mb-4">
                Verificación de Cámara
              </h3>

              {!cameraOn && (
                <button
                  onClick={enableCamera}
                  className="flex items-center justify-center gap-2 rounded-xl bg-[#00bfbf] text-white px-6 py-3 hover:bg-[#009e9e]"
                >
                  📷 Activar cámara
                </button>
              )}

              {cameraOn && (
                <div className="flex flex-col items-center gap-2">
                  <p className="text-green-600 font-medium">
                    ✅ Cámara encendida correctamente
                  </p>
                  <button
                    onClick={disableCamera}
                    className="text-sm text-red-600 underline"
                  >
                    Apagar cámara
                  </button>
                </div>
              )}
            </div>


            {/* ACTIONS */}
            <div className="flex flex-col sm:flex-row gap-4">
              <button
                onClick={() => {
                  // ✅ FIX: detener audio al volver
                  stopAndCleanupAudio();
                  onBack();
                }}
                className="flex-1 rounded-2xl border-2 border-[#797979] bg-white px-8 py-4 hover:bg-[#f5f5f5]"
              >
                Volver
              </button> 

<button
  onClick={() => {

    if (!cameraOn) {
      alert("⚠️ Debes activar la cámara antes de iniciar el examen.");
      return;
    }

    // 🔥 GUARDAR SONIDO SELECCIONADO PARA EL EXAMEN
    if (selectedSoundId) {
      const selected = options.find(o => o.id === selectedSoundId);
      if (selected?.audioUrl) {
        localStorage.setItem("examSoundUrl", selected.audioUrl);
        localStorage.setItem("examSoundVolume", String(volume));
        localStorage.setItem("examSoundName", selected.name);
      }
    }

    // 🔥 SOLUCIÓN A (OBLIGATORIA)
    if (cameraStreamRef.current) {
      cameraStreamRef.current.getTracks().forEach(track => track.stop());
      cameraStreamRef.current = null;
    }
    setCameraOn(false);

    // lo que ya tenías
    stopAndCleanupAudio();
    localStorage.setItem("attentionActive", "true");
    onStartExam();
  }}

  disabled={!cameraOn}
  className={`flex-1 rounded-2xl px-8 py-4 text-white ${
    cameraOn
      ? "bg-[#006d6f] hover:bg-[#005555]"
      : "bg-gray-400 cursor-not-allowed"
  }`}
>
  Iniciar Examen
</button>

            </div>
          </div>

          {/* RIGHT PANEL */}
          <div className="lg:col-span-1">
            <div className="rounded-2xl border border-[#cccccc] bg-gradient-to-br from-[#e8f5f5] to-white p-6 sticky top-8 shadow-md">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-full bg-[#00bfbf] flex items-center justify-center">
                  <Brain className="w-5 h-5 text-white" />
                </div>
                <h3 className="font-semibold text-[#006d6f]">Recomendación</h3>
              </div>

              <p className="text-[#333333] mb-4">
                Los sonidos suaves ayudan a estabilizar el enfoque.
              </p>

              <div className="rounded-xl p-4 bg-white shadow mb-4">
                <h4 className="text-[#006d6f] font-semibold mb-2 text-sm">
                  Basado en investigación
                </h4>
                <p className="text-[#666666] text-sm">
                  Está demostrado que los paisajes sonoros reducen la ansiedad.
                </p>
              </div>

              <div className="flex items-start gap-2 text-[#00bfbf] text-sm">
                <Sparkles className="w-4 h-4 mt-1" />
                <p className="italic">Puedes concentrarte mejor con sonido en el examen.</p>
              </div>

              <div className="mt-6 pt-6 border-t border-[#cccccc]">
                <p className="text-center text-[#666666] text-sm">
                  Modo silencioso disponible
                </p>
              </div>
            </div>
          </div>
        </div>
      </main>

      <Footer />

      <style>{`
        @keyframes pulse {
          0%, 100% { opacity: 0.6; transform: scaleY(0.8); }
          50% { opacity: 1; transform: scaleY(1); }
        }
      `}</style>
    </div>
  );
}
