import { useEffect, useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  PlayCircle,
  CheckCircle2,
  BookOpen,
  FileText,
  Save,
  ChevronDown,
  ChevronUp,
} from "lucide-react";
import { t } from "@/i18n";
import { PageHeading } from "@/components/shared/PageHeading";
import { AccessUnavailable } from "@/components/shared/AccessUnavailable";
import { ErrorAlert } from "@/components/shared/ErrorAlert";
import { SlowNetworkNote } from "@/components/shared/SlowNetworkNote";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { LessonVideoMasterclass } from "@/components/shared/LessonVideoMasterclass";
import { getLessonImage } from "@/components/shared/LessonList";
import { VideoCheckpointCard } from "@/components/enterprise/VideoCheckpointCard";
import { lessonById, lessons, type Lesson } from "@/data/lessons";
import { interactiveChapterFor } from "@/data/interactiveLesson";
import { InteractiveLesson } from "@/components/learner/InteractiveLesson";
import { mockState } from "@/data/mockState";
import { api } from "@/lib/api";
import { enterpriseChromeEnabled } from "@/lib/enterpriseChrome";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { adaptLesson } from "@/lib/adapters";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/lessons/$lessonId")({
  head: () => ({
    meta: [
      { title: t("pages.lesson") + t("app.titleSuffix") },
      { name: "description", content: t("pages.lesson") },
      { property: "og:title", content: t("pages.lesson") + t("app.titleSuffix") },
      { property: "og:description", content: t("pages.lesson") },
      { property: "og:type", content: "article" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

const s = (k: string) => t(`LR-02.${k}`);

type LessonStep = "watch" | "read" | "notes";

interface BackendLessonDetail {
  id: string;
  title: string;
  summary?: string;
  body_md?: string;
  body_html?: string;
  kind?: string;
  completed?: boolean;
  order_index?: number;
  course_code?: string;
}

interface LessonDetailResponse {
  lesson: BackendLessonDetail;
  prev?: { id: string; title?: string };
  next?: { id: string; title?: string };
}

function notesStorageKey(lessonId: string) {
  return `edvidura.lessonNotes.${lessonId}`;
}

function loadLocalNotes(lessonId: string): string {
  try {
    return localStorage.getItem(notesStorageKey(lessonId)) ?? "";
  } catch {
    return "";
  }
}

function saveLocalNotes(lessonId: string, value: string): boolean {
  try {
    localStorage.setItem(notesStorageKey(lessonId), value);
    return true;
  } catch {
    return false;
  }
}

function Page() {
  const { lessonId } = Route.useParams();
  const [loading, setLoading] = useState(true);
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [prevId, setPrevId] = useState<string | null>(null);
  const [nextId, setNextId] = useState<string | null>(null);
  const [bodyHtml, setBodyHtml] = useState<string | null>(null);
  const [bodyMd, setBodyMd] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function loadLesson() {
      setLoading(true);
      try {
        const resp = await api.get<LessonDetailResponse>(`/api/v1/app/lessons/${lessonId}`);
        if (active && resp?.lesson) {
          setLesson(adaptLesson(resp.lesson));
          setPrevId(resp.prev?.id ?? null);
          setNextId(resp.next?.id ?? null);
          setBodyHtml(resp.lesson.body_html ?? null);
          setBodyMd(resp.lesson.body_md ?? null);
          setLoading(false);
          return;
        }
      } catch (err) {
        console.warn("Live lesson fetch failed:", err);
      }

      if (!active) return;
      if (seedFallbackEnabled()) {
        const fallback = lessonById(lessonId);
        if (fallback) {
          setLesson(fallback);
          const i = lessons.findIndex((l) => l.id === fallback.id);
          setPrevId(lessons[i - 1]?.id ?? null);
          setNextId(lessons[i + 1]?.id ?? null);
        } else {
          setLesson(null);
        }
      } else {
        setLesson(null);
      }
      setLoading(false);
    }
    loadLesson();
    return () => {
      active = false;
    };
  }, [lessonId]);

  if (loading) {
    return (
      <div className={DESIGN_PRESETS.pageContainer}>
        <LoadingSkeleton count={4} />
      </div>
    );
  }

  if (!lesson) return <AccessUnavailable back={{ to: "/lessons", label: s("back") }} />;
  return (
    <Player
      key={lesson.id}
      lesson={lesson}
      prevId={prevId}
      nextId={nextId}
      bodyHtml={bodyHtml}
      bodyMd={bodyMd}
    />
  );
}

function Player({
  lesson,
  prevId,
  nextId,
  bodyHtml,
  bodyMd,
}: {
  lesson: Lesson;
  prevId: string | null;
  nextId: string | null;
  bodyHtml: string | null;
  bodyMd: string | null;
}) {
  const [done, setDone] = useState(lesson.markedDone);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(false);
  const [step, setStep] = useState<LessonStep>("watch");
  const [notes, setNotes] = useState(() => loadLocalNotes(lesson.id));
  const [notesStatus, setNotesStatus] = useState<"idle" | "saved" | "error">("idle");
  const [showExtras, setShowExtras] = useState(false);

  // No un-complete API exists, so Undo is only offered in demo/review builds.
  const canUndo = seedFallbackEnabled();
  const toggle = async () => {
    if (done && !canUndo) return;
    setSaving(true);
    setError(false);
    try {
      if (!done) {
        await api.post(`/api/v1/app/lessons/${lesson.id}/complete`);
      }
      setDone((d) => !d);
    } catch (err) {
      console.warn("Complete lesson API error:", err);
      if (seedFallbackEnabled() && mockState.lessons.save !== "error") {
        setDone((d) => !d);
      } else {
        setError(true);
      }
    } finally {
      setSaving(false);
    }
  };

  const handleSaveNotes = () => {
    const ok = saveLocalNotes(lesson.id, notes);
    setNotesStatus(ok ? "saved" : "error");
    if (ok) {
      window.setTimeout(() => setNotesStatus("idle"), 2500);
    }
  };

  const chapter = interactiveChapterFor(lesson.title);
  const finishChapter = async () => {
    if (done) return;
    await toggle();
  };

  const steps: Array<{ id: LessonStep; label: string; Icon: typeof PlayCircle }> = [
    { id: "watch", label: "Watch", Icon: PlayCircle },
    { id: "read", label: "Read", Icon: BookOpen },
    { id: "notes", label: "Notes", Icon: FileText },
  ];

  const kindLabel = t(`shared.lessonKind.${lesson.kind}`);

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <Link
        to="/lessons"
        className="inline-flex min-h-11 items-center gap-2 text-ink underline font-medium"
      >
        <ArrowLeft aria-hidden size={18} />
        {s("back")}
      </Link>

      <PageHeading
        text={lesson.title}
        context={lesson.order ? `Lesson ${lesson.order} · ${kindLabel}` : kindLabel}
      />

      {chapter && (
        <div className="mb-2">
          <InteractiveLesson chapter={chapter} onComplete={finishChapter} />
        </div>
      )}

      <div
        role="tablist"
        aria-label="Lesson sections"
        className="flex flex-wrap gap-2 border-b border-border pb-px"
      >
        {steps.map(({ id, label, Icon }) => {
          const selected = step === id;
          return (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={selected}
              id={`lesson-tab-${id}`}
              className={`inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-semibold border-b-2 -mb-px transition-colors ${
                selected
                  ? "border-secondary text-secondary"
                  : "border-transparent text-ink-muted hover:text-ink"
              }`}
              onClick={() => setStep(id)}
            >
              <Icon size={16} aria-hidden />
              {label}
            </button>
          );
        })}
      </div>

      <div role="tabpanel" aria-labelledby={`lesson-tab-${step}`} className="space-y-4">
        {step === "watch" && (
          <div className={`${DESIGN_PRESETS.card} space-y-4`}>
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <PlayCircle className="text-secondary size-5" aria-hidden />
                <h2 className="font-heading text-base font-bold text-ink">Video</h2>
              </div>
              <button
                type="button"
                className={DESIGN_PRESETS.btnSecondary + " text-xs"}
                onClick={() => setStep("read")}
              >
                Continue to reading
              </button>
            </div>
            <LessonVideoMasterclass
              lecture={{
                id: `lec-${lesson.id}`,
                title: lesson.title,
                description:
                  (lesson as { summary?: string }).summary || `Lesson ${lesson.order || ""}`.trim(),
                durationSec: 0,
                coverUrl: getLessonImage(lesson),
                speaker: "",
                chapters: [],
              }}
            />
            {enterpriseChromeEnabled() && (
              <div className="border-t border-border pt-3">
                <button
                  type="button"
                  className="flex w-full items-center justify-between text-left text-sm"
                  aria-expanded={showExtras}
                  onClick={() => setShowExtras((open) => !open)}
                >
                  <span className="font-semibold text-ink">Video checkpoints</span>
                  {showExtras ? (
                    <ChevronUp size={16} className="text-ink-muted" aria-hidden />
                  ) : (
                    <ChevronDown size={16} className="text-ink-muted" aria-hidden />
                  )}
                </button>
                {showExtras && (
                  <div className="mt-3">
                    <VideoCheckpointCard videoId={`les-${lesson.id}`} />
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {step === "read" && (
          <div className={`${DESIGN_PRESETS.card} space-y-4`}>
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <BookOpen className="text-secondary size-5" aria-hidden />
                <h2 className="font-heading text-base font-bold text-ink">Reading</h2>
              </div>
              <button
                type="button"
                className={DESIGN_PRESETS.btnSecondary + " text-xs"}
                onClick={() => setStep("notes")}
              >
                Continue to notes
              </button>
            </div>

            {bodyHtml ? (
              <div
                className="prose max-w-none text-base leading-relaxed text-ink"
                dangerouslySetInnerHTML={{ __html: bodyHtml }}
              />
            ) : bodyMd ? (
              <div className="whitespace-pre-wrap text-base leading-relaxed text-ink">{bodyMd}</div>
            ) : (
              <div className="space-y-4 text-base leading-relaxed text-ink">
                {[0, 1, 2].map((n) => (
                  <p key={n}>{t(`LR-02.body.${lesson.id}.${n}`)}</p>
                ))}
              </div>
            )}
          </div>
        )}

        {step === "notes" && (
          <div className={`${DESIGN_PRESETS.card} space-y-4`}>
            <div className="flex items-center justify-between gap-3 border-b border-border pb-3">
              <div className="flex items-center gap-2">
                <FileText className="text-secondary size-5" aria-hidden />
                <h2 className="font-heading text-base font-bold text-ink">Notes</h2>
              </div>
              {notesStatus === "saved" && (
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-secondary">
                  <CheckCircle2 size={12} aria-hidden />
                  Saved on this device
                </span>
              )}
              {notesStatus === "error" && (
                <span className="text-xs font-semibold text-error">Could not save locally</span>
              )}
            </div>
            <p className="text-sm text-ink-muted">
              Notes are stored in this browser only. They are not synced to the server yet.
            </p>
            <textarea
              value={notes}
              onChange={(e) => {
                setNotes(e.target.value);
                setNotesStatus("idle");
              }}
              rows={10}
              className={DESIGN_PRESETS.textarea + " font-mono text-sm leading-relaxed"}
              placeholder="Write your study notes here…"
            />
            <div className="flex justify-end">
              <button
                type="button"
                onClick={handleSaveNotes}
                className={DESIGN_PRESETS.btnPrimary + " inline-flex items-center gap-1.5 text-sm"}
              >
                <Save size={14} aria-hidden />
                Save on this device
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="sticky bottom-20 tablet:bottom-6 z-10 -mx-4 px-4">
        <div
          className={`${DESIGN_PRESETS.card} flex flex-wrap items-center justify-between gap-3 border-secondary/25 bg-surface/95 backdrop-blur-sm shadow-md`}
        >
          <div className="flex items-center gap-2 text-sm">
            {prevId ? (
              <Link
                to="/lessons/$lessonId"
                params={{ lessonId: prevId }}
                className={DESIGN_PRESETS.btnSecondary + " inline-flex items-center gap-1 text-xs"}
              >
                <ChevronLeft size={14} aria-hidden />
                Previous
              </Link>
            ) : (
              <span className="text-xs text-ink-muted px-2">First lesson</span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={toggle}
              disabled={saving || (done && !canUndo)}
              aria-disabled={saving || (done && !canUndo)}
              className={
                (done ? DESIGN_PRESETS.btnSecondary : DESIGN_PRESETS.btnPrimary) +
                " inline-flex items-center gap-1.5 text-sm"
              }
            >
              {saving
                ? s("saving")
                : done
                  ? canUndo
                    ? "Completed · Undo"
                    : "Completed"
                  : "Mark complete"}
            </button>
            {nextId ? (
              <Link
                to="/lessons/$lessonId"
                params={{ lessonId: nextId }}
                className={DESIGN_PRESETS.btnPrimary + " inline-flex items-center gap-1 text-sm"}
              >
                Next
                <ChevronRight size={14} aria-hidden />
              </Link>
            ) : (
              <Link
                to="/active-quizzes"
                className={DESIGN_PRESETS.btnPrimary + " inline-flex items-center gap-1 text-sm"}
              >
                Quizzes
                <ChevronRight size={14} aria-hidden />
              </Link>
            )}
          </div>
        </div>
        <SlowNetworkNote pending={saving} />
        {error && (
          <div className="mt-2">
            <ErrorAlert message={s("saveError")} />
          </div>
        )}
      </div>
    </div>
  );
}
