import { useEffect, useId, useState } from "react";
import { MessageSquare, Send } from "lucide-react";
import { api } from "@/lib/api";

interface PeblMessage {
  id: string;
  author_name?: string;
  author_subject?: string;
  body: string;
  created_at?: string;
  parent_id?: string | null;
}

interface PeblDiscussRailProps {
  manualId: string;
  chapterSlug: string;
  chapterTitle?: string;
}

export function PeblDiscussRail({ manualId, chapterSlug, chapterTitle }: PeblDiscussRailProps) {
  const id = useId();
  const [messages, setMessages] = useState<PeblMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [posting, setPosting] = useState(false);
  const [body, setBody] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    if (!manualId || !chapterSlug) {
      setMessages([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    api
      .get<{ messages?: PeblMessage[] }>(
        `/api/v1/app/manuals/${encodeURIComponent(manualId)}/discussions?chapter=${encodeURIComponent(chapterSlug)}`,
      )
      .then((res) => {
        setMessages(Array.isArray(res?.messages) ? res.messages : []);
      })
      .catch((err: any) => {
        setMessages([]);
        setError(err?.message || "Could not load chapter discussion.");
      })
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [manualId, chapterSlug]);

  const post = async (e: React.FormEvent) => {
    e.preventDefault();
    const text = body.trim();
    if (!text || posting) return;
    setPosting(true);
    setError(null);
    try {
      const res = await api.post<{ message?: PeblMessage }>(
        `/api/v1/app/manuals/${encodeURIComponent(manualId)}/discussions`,
        {
          chapter_slug: chapterSlug,
          chapter_title: chapterTitle || chapterSlug,
          body: text,
          client_id: crypto.randomUUID(),
        },
      );
      if (res?.message) {
        setMessages((prev) => [...prev, res.message!]);
      } else {
        load();
      }
      setBody("");
    } catch (err: any) {
      setError(err?.message || "Could not post to discussion.");
    } finally {
      setPosting(false);
    }
  };

  return (
    <section
      aria-labelledby={`${id}-title`}
      className="rounded-surface border border-border bg-surface p-4 space-y-3"
    >
      <div className="flex items-center gap-2">
        <MessageSquare size={16} className="text-secondary" />
        <h2 id={`${id}-title`} className="font-heading text-[18px] text-ink">
          PeBL Discuss
        </h2>
      </div>
      <p className="text-xs text-ink-muted">
        Class thread for this chapter. Posts sync through the App API.
      </p>

      {loading ? (
        <p className="text-sm text-ink-muted">Loading discussion…</p>
      ) : messages.length === 0 ? (
        <p className="text-sm text-ink-muted">No posts yet. Start the chapter discussion.</p>
      ) : (
        <ul className="max-h-64 space-y-2 overflow-y-auto">
          {messages.map((m) => (
            <li key={m.id} className="rounded-surface border border-border/70 bg-page-bg px-3 py-2">
              <div className="flex items-baseline justify-between gap-2">
                <span className="text-xs font-semibold text-ink">
                  {m.author_name || m.author_subject || "Learner"}
                </span>
                {m.created_at && (
                  <span className="text-[10px] text-ink-muted">
                    {new Date(m.created_at).toLocaleString()}
                  </span>
                )}
              </div>
              <p className="mt-1 text-sm text-ink whitespace-pre-wrap">{m.body}</p>
            </li>
          ))}
        </ul>
      )}

      {error && <p className="text-xs font-semibold text-error">{error}</p>}

      <form onSubmit={post} className="flex flex-col gap-2">
        <label htmlFor={`${id}-body`} className="sr-only">
          Discussion message
        </label>
        <textarea
          id={`${id}-body`}
          rows={3}
          value={body}
          onChange={(e) => setBody(e.target.value)}
          placeholder="Ask or reply about this chapter…"
          className="min-h-11 w-full rounded-surface border-control bg-surface px-3 py-2 text-sm text-ink"
        />
        <button
          type="submit"
          disabled={posting || !body.trim()}
          className="btn-primary inline-flex items-center justify-center gap-1.5 self-start text-xs"
        >
          <Send size={14} />
          {posting ? "Posting…" : "Post"}
        </button>
      </form>
    </section>
  );
}
