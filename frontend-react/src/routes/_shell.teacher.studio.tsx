import { useState } from "react";
import { createFileRoute, Link } from "@tanstack/react-router";
import { PageHeading } from "@/components/shared/PageHeading";
import { ApiError, api } from "@/lib/api";
import { DESIGN_PRESETS } from "@/lib/designSystem";

export const Route = createFileRoute("/_shell/teacher/studio")({
  head: () => ({
    meta: [
      { title: "Lesson videos · EdVidura" },
      { name: "description", content: "Upload the full chapter PDF. EdVidura builds the Papermorph lesson and can export the MP4." },
    ],
  }),
  component: StudioPage,
});

type ChapterBeat = {
  watch: string;
  change: string;
  mark: string;
  beside: string;
};

type ChapterBrief = {
  title: string;
  points: string[];
  prompt: string;
  choices: string[];
  correct_index: number;
  beats?: ChapterBeat[];
};

type ChapterResult = {
  slug: string;
  title: string;
  player_url: string;
  video_url: string | null;
  video_status: string;
  video_error?: string;
  brief?: ChapterBrief;
};

function StudioPage() {
  const [pdf, setPdf] = useState<File | null>(null);
  const [busy, setBusy] = useState<"pdf" | "video" | null>(null);
  const [error, setError] = useState("");
  const [chapter, setChapter] = useState<ChapterResult | null>(null);

  const generateFromPdf = async () => {
    if (!pdf) {
      setError("Upload the full chapter PDF.");
      return;
    }
    if (!pdf.name.toLowerCase().endsWith(".pdf")) {
      setError("Upload a PDF file.");
      return;
    }
    if (pdf.size > 20 * 1024 * 1024) {
      setError("The PDF is larger than 20 MB.");
      return;
    }
    setBusy("pdf");
    setError("");
    const body = new FormData();
    body.append("upload", pdf);
    try {
      const data = await api.post<ChapterResult>("/api/v1/app/studio/chapters/from-pdf", body, { timeoutMs: 180000 });
      setChapter(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The PDF could not become a chapter.");
    } finally {
      setBusy(null);
    }
  };

  const exportVideo = async () => {
    if (!chapter) return;
    setBusy("video");
    setError("");
    try {
      let data = await api.post<ChapterResult>(`/api/v1/app/studio/chapters/${chapter.slug}/video`, {}, { timeoutMs: 30000 });
      setChapter((current) => ({ ...(current ?? data), ...data, title: current?.title || data.title }));
      for (let i = 0; i < 40 && data.video_status === "running"; i += 1) {
        await new Promise((resolve) => setTimeout(resolve, 3000));
        data = await api.get<ChapterResult>(`/api/v1/app/studio/chapters/${chapter.slug}`);
        setChapter((current) => ({ ...(current ?? data), ...data, title: current?.title || data.title }));
      }
      if (data.video_status === "error") setError(data.video_error || "The video export stopped.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The video could not be exported.");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className={DESIGN_PRESETS.pageContainer}>
      <PageHeading
        text="Studio"
        context="Authoring lab for chapter videos. Published lessons live under Content; eBooks under Manuals."
        action={
          <div className="flex flex-wrap gap-2">
            <Link to="/teacher/content" className={DESIGN_PRESETS.btnSecondary + " text-xs"}>
              Content
            </Link>
            <Link to="/teacher/manuals" className={DESIGN_PRESETS.btnSecondary + " text-xs"}>
              Manuals
            </Link>
          </div>
        }
      />
      <form
        className={`${DESIGN_PRESETS.card} space-y-4`}
        onSubmit={(event) => {
          event.preventDefault();
          void generateFromPdf();
        }}
      >
        <h2 className="font-heading text-sm font-bold text-ink">Full chapter PDF</h2>
        <p className="text-sm text-ink-muted">
          Upload the complete chapter file. The video is built from the whole chapter.
        </p>
        <label className="block text-sm font-bold text-ink">
          Chapter PDF
          <input
            className={`${DESIGN_PRESETS.input} mt-1 file:mr-3 file:rounded-control file:border-0 file:bg-secondary file:px-3 file:py-1 file:text-sm file:font-bold file:text-white`}
            type="file"
            accept="application/pdf,.pdf"
            required
            onChange={(event) => setPdf(event.target.files?.[0] ?? null)}
          />
        </label>
        <button
          type="submit"
          disabled={busy !== null || !pdf}
          className={DESIGN_PRESETS.btnPrimary + " disabled:opacity-50"}
        >
          {busy === "pdf" ? "Reading the chapter and voicing it…" : "Build the video chapter"}
        </button>
      </form>
      {error && <p className="mt-4 text-sm font-medium text-error" role="alert">{error}</p>}
      {chapter && (
        <section className="mt-6 overflow-hidden rounded-2xl border border-border bg-surface" aria-label="Generated chapter">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3">
            <h2 className="font-heading text-sm font-bold text-ink">{chapter.title}</h2>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void exportVideo()}
                disabled={busy !== null || chapter.video_status === "running"}
                className="inline-flex min-h-11 items-center rounded-xl border border-border px-4 text-sm font-bold disabled:opacity-50"
              >
                {chapter.video_status === "running" || busy === "video" ? "Exporting MP4…" : "Export MP4"}
              </button>
              {chapter.video_url && (
                <a className="inline-flex min-h-11 items-center rounded-xl bg-secondary px-4 text-sm font-bold text-white" href={chapter.video_url}>
                  Download MP4
                </a>
              )}
            </div>
          </div>
          {chapter.brief && chapter.brief.beats && chapter.brief.beats.length > 0 && (
            <table className="w-full text-left text-sm text-ink">
              <caption className="px-4 py-3 text-left font-heading text-sm font-bold">Beat table</caption>
              <thead className="text-ink-muted">
                <tr>
                  <th className="px-4 py-2 font-medium">Eye watches</th>
                  <th className="px-4 py-2 font-medium">Change</th>
                  <th className="px-4 py-2 font-medium">On the word</th>
                </tr>
              </thead>
              <tbody>
                {chapter.brief.beats.map((beat) => (
                  <tr key={`${beat.mark}-${beat.watch}`} className="border-t border-border">
                    <td className="px-4 py-2">{beat.watch}</td>
                    <td className="px-4 py-2">{beat.change}</td>
                    <td className="px-4 py-2">{beat.mark}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <iframe title={`${chapter.title} chapter`} src={chapter.player_url} className="h-[min(78vh,820px)] w-full border-0 bg-ink" allow="autoplay" />
        </section>
      )}
    </div>
  );
}
