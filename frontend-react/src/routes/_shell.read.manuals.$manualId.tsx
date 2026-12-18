import { useEffect, useState } from "react";
import { createFileRoute } from "@tanstack/react-router";
import { t } from "@/i18n";
import { AccessUnavailable } from "@/components/shared/AccessUnavailable";
import { LoadingSkeleton } from "@/components/shared/LoadingSkeleton";
import { StandaloneReader } from "@/components/learner/StandaloneReader";
import { ebookById, type Ebook } from "@/data/ebooks";
import { ebookChapters, type Chapter } from "@/data/ebookContent";
import { mockState } from "@/data/mockState";
import { api } from "@/lib/api";
import { enterpriseChromeEnabled } from "@/lib/enterpriseChrome";
import { seedFallbackEnabled } from "@/lib/seedFallback";
import { adaptEbook, adaptChapters, type BackendManualDetail } from "@/lib/adapters";
import { ChapterDoubtTutorDrawer } from "@/components/enterprise/ChapterDoubtTutorDrawer";
import { DESIGN_PRESETS } from "@/lib/designSystem";

// LR-16 Standalone reader (read-only).
export const Route = createFileRoute("/_shell/read/manuals/$manualId")({
  head: () => ({
    meta: [
      { title: t("pages.readManual") + t("app.titleSuffix") },
      { name: "description", content: t("LR-16.note") },
      { property: "og:title", content: t("pages.readManual") + t("app.titleSuffix") },
      { property: "og:description", content: t("LR-16.note") },
      { property: "og:type", content: "article" },
      { name: "twitter:card", content: "summary" },
    ],
  }),
  component: Page,
});

function Page() {
  const { manualId } = Route.useParams();
  const [loading, setLoading] = useState(true);
  const [book, setBook] = useState<Ebook | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);

  useEffect(() => {
    let active = true;
    async function loadManual() {
      if (mockState.library.unavailableId === manualId) {
        if (active) setLoading(false);
        return;
      }
      try {
        const resp = await api.get<BackendManualDetail>(`/api/v1/app/manuals/${manualId}`);
        if (active && resp?.manual) {
          setBook(adaptEbook(resp.manual));
          setChapters(adaptChapters(manualId, resp.chapters));
          setLoading(false);
          return;
        }
      } catch {
        // fail closed unless prototype seeds are enabled
      }
      if (active) {
        if (seedFallbackEnabled()) {
          const fallback = ebookById(manualId);
          if (fallback) {
            setBook(fallback);
            setChapters(ebookChapters[fallback.id] ?? ebookChapters[manualId] ?? []);
          } else {
            setBook(null);
            setChapters([]);
          }
        } else {
          setBook(null);
          setChapters([]);
        }
        setLoading(false);
      }
    }
    loadManual();
    return () => {
      active = false;
    };
  }, [manualId]);

  if (loading) {
    return (
      <div className={DESIGN_PRESETS.pageContainer}>
        <LoadingSkeleton count={6} />
      </div>
    );
  }

  // Unknown or unavailable record: neutral page, never confirming it exists elsewhere.
  if (!book || mockState.library.unavailableId === manualId)
    return <AccessUnavailable back={{ to: "/manuals", label: t("LR-16.back") }} />;

  return (
    <div className="relative">
      {enterpriseChromeEnabled() && (
        <div className="fixed bottom-6 right-6 z-40">
          <ChapterDoubtTutorDrawer
            chapterId={chapters[0]?.id || manualId}
            chapterTitle={chapters[0]?.title || book.title}
            userId=""
          />
        </div>
      )}
      <StandaloneReader key={book.id} book={book} chapters={chapters} />
    </div>
  );
}
