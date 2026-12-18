import { useCallback, useEffect, useRef, useState } from "react";
import {
  Camera,
  CameraOff,
  Mic,
  MicOff,
  Monitor,
  MonitorOff,
  PhoneOff,
  Radio,
  Sparkles,
  Volume2,
} from "lucide-react";
import { useLocale } from "@/i18n";
import { api } from "@/lib/api";
import { coachExchanges } from "@/data/coach";

export type LiveState = "listening" | "thinking" | "speaking" | "paused";

export interface LiveTranscriptItem {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
  status?: "interrupted" | "abstained";
}

interface LiveConfigResponse {
  enabled?: boolean;
  mock_mode?: boolean;
  locale?: string;
  frame_interval_ms?: number;
  frame_max_dim?: number;
  capabilities?: {
    voice?: boolean;
    camera?: boolean;
    screen_share?: boolean;
    barge_in?: boolean;
  };
}

interface LiveSessionResponse {
  session_id: string;
  ws_path: string;
  locale?: string;
  frame_interval_ms?: number;
  frame_max_dim?: number;
}

interface LiveModePanelProps {
  topic: string;
  onClose: () => void;
  onAskTutor?: (question: string) => Promise<string>;
}

function capTwoSentences(text: string): string {
  const cleaned = text.replace(/\s+/g, " ").trim();
  if (!cleaned) return "";
  const parts = cleaned.split(/(?<=[.!?।])\s+/).filter(Boolean);
  return parts.slice(0, 2).join(" ");
}

function localCoachReply(question: string): string {
  const norm = (x: string) => x.toLowerCase().replace(/[^a-z0-9 ]/g, "");
  const n = norm(question);
  const match =
    coachExchanges.find((e) => {
      const qn = norm(e.question);
      const tail = qn.split(" ").slice(-2).join(" ");
      return qn === n || (tail.length > 2 && n.includes(tail));
    }) ?? coachExchanges[0];
  return capTwoSentences(
    match?.answer ||
      "Let us break this down one step at a time. Tell me which step you are trying first.",
  );
}

function stopMediaStream(stream: MediaStream | null | undefined) {
  if (!stream) return;
  try {
    stream.getTracks().forEach((track) => track.stop());
  } catch {
    // ignore track cleanup errors
  }
}

export function LiveModePanel({ topic, onClose, onAskTutor }: LiveModePanelProps) {
  const { bcp47 } = useLocale();

  const [liveState, setLiveState] = useState<LiveState>("paused");
  const [muted, setMuted] = useState(false);
  const [cameraOn, setCameraOn] = useState(false);
  const [screenOn, setScreenOn] = useState(false);
  const [offlineMessage, setOfflineMessage] = useState<string | null>(null);
  const [permissionNote, setPermissionNote] = useState<string | null>(null);
  const [transcript, setTranscript] = useState<LiveTranscriptItem[]>([]);
  const [quickPrompt, setQuickPrompt] = useState("");
  const [connected, setConnected] = useState(false);
  const [fallbackMode, setFallbackMode] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const videoStreamRef = useRef<MediaStream | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const snapshotTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const recognitionRef = useRef<any>(null);
  const fallbackModeRef = useRef(false);
  const speakingFallbackRef = useRef(false);
  const echoResumeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const mutedRef = useRef(false);
  const endedRef = useRef(false);
  const bcp47Ref = useRef(bcp47);
  const frameIntervalMsRef = useRef<number>(1500);
  const frameMaxDimRef = useRef<number>(1024);

  useEffect(() => {
    bcp47Ref.current = bcp47;
  }, [bcp47]);

  const appendItem = useCallback((item: Omit<LiveTranscriptItem, "id">) => {
    setTranscript((prev) => [
      ...prev,
      { ...item, id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}` },
    ]);
  }, []);

  const stopPlayback = useCallback(() => {
    if (audioRef.current) {
      try {
        audioRef.current.pause();
        audioRef.current.currentTime = 0;
      } catch {
        // ignore
      }
      audioRef.current = null;
    }
    if (typeof window !== "undefined" && window.speechSynthesis) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
  }, []);

  const stopRecognition = useCallback(() => {
    if (echoResumeTimerRef.current) {
      clearTimeout(echoResumeTimerRef.current);
      echoResumeTimerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.onend = null;
        recognitionRef.current.abort();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }
  }, []);

  const cleanupAllMedia = useCallback(() => {
    if (snapshotTimerRef.current) {
      clearInterval(snapshotTimerRef.current);
      snapshotTimerRef.current = null;
    }
    speakingFallbackRef.current = false;
    stopRecognition();
    stopMediaStream(micStreamRef.current);
    micStreamRef.current = null;
    stopMediaStream(videoStreamRef.current);
    videoStreamRef.current = null;
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    stopPlayback();
    setCameraOn(false);
    setScreenOn(false);
  }, [stopPlayback, stopRecognition]);

  const handleEndLive = useCallback(() => {
    endedRef.current = true;
    fallbackModeRef.current = false;
    setFallbackMode(false);
    if (wsRef.current) {
      try {
        if (wsRef.current.readyState === WebSocket.OPEN) {
          wsRef.current.send(JSON.stringify({ type: "stop" }));
        }
        wsRef.current.close();
      } catch {
        // ignore
      }
      wsRef.current = null;
    }
    cleanupAllMedia();
    setConnected(false);
    setLiveState("paused");
    onClose();
  }, [cleanupAllMedia, onClose]);

  const startBrowserVoiceLoopRef = useRef<() => void>(() => {});

  const speakBrowserReply = useCallback(
    (text: string, lang: string) => {
      if (endedRef.current) return;
      if (typeof window === "undefined" || !window.speechSynthesis) {
        setLiveState(mutedRef.current ? "paused" : "listening");
        return;
      }
      stopPlayback();
      const cleanText = text.replace(/<[^>]*>/g, " ").trim();
      if (!cleanText) {
        setLiveState(mutedRef.current ? "paused" : "listening");
        return;
      }
      // Pause SpeechRecognition while speaking so laptop speakers do not self-interrupt.
      speakingFallbackRef.current = true;
      stopRecognition();

      const resumeAfterEcho = () => {
        speakingFallbackRef.current = false;
        if (endedRef.current) return;
        setLiveState(mutedRef.current ? "paused" : "listening");
        if (fallbackModeRef.current && !mutedRef.current) {
          echoResumeTimerRef.current = setTimeout(() => {
            if (
              fallbackModeRef.current &&
              !mutedRef.current &&
              !endedRef.current &&
              !speakingFallbackRef.current
            ) {
              startBrowserVoiceLoopRef.current();
            }
          }, 150);
        }
      };

      try {
        const utterance = new SpeechSynthesisUtterance(cleanText);
        utterance.lang = lang;
        const voices = window.speechSynthesis.getVoices?.() || [];
        const prefix = lang.split("-")[0] || lang;
        const match = voices.find((v) => v.lang.startsWith(lang) || v.lang.startsWith(prefix));
        if (match) utterance.voice = match;
        utterance.onend = resumeAfterEcho;
        utterance.onerror = resumeAfterEcho;
        setLiveState("speaking");
        window.speechSynthesis.speak(utterance);
      } catch {
        resumeAfterEcho();
      }
    },
    [stopPlayback, stopRecognition],
  );

  const runFallbackTurn = useCallback(
    async (question: string) => {
      const q = question.trim();
      if (!q || endedRef.current) return;
      stopPlayback();
      appendItem({ role: "user", text: q });
      setLiveState("thinking");

      let replyText = "";
      try {
        if (onAskTutor) {
          replyText = capTwoSentences(await onAskTutor(q));
        } else {
          const resp = await api.post<{ answer?: string; text?: string; reply?: string }>(
            "/api/v1/app/coach",
            { question: q, reply_language: bcp47Ref.current, mode: "socratic" },
          );
          if (resp && typeof resp === "object") {
            replyText = capTwoSentences(resp.answer || resp.text || resp.reply || "");
          }
        }
      } catch {
        replyText = "";
      }

      if (!replyText) {
        replyText = localCoachReply(q);
      }
      if (endedRef.current) return;

      appendItem({ role: "assistant", text: replyText });
      speakBrowserReply(replyText, bcp47Ref.current);
    },
    [appendItem, onAskTutor, speakBrowserReply, stopPlayback],
  );

  const startBrowserVoiceLoop = useCallback(() => {
    if (endedRef.current) return;
    const SpeechRecognition =
      typeof window !== "undefined"
        ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
        : undefined;

    if (!SpeechRecognition) {
      setPermissionNote(
        "Browser speech recognition is unavailable here. Type your question below to hear Vidura reply.",
      );
      setLiveState(mutedRef.current ? "paused" : "listening");
      return;
    }

    stopRecognition();
    try {
      const rec = new SpeechRecognition();
      recognitionRef.current = rec;
      rec.lang = bcp47Ref.current;
      rec.continuous = true;
      rec.interimResults = true;

      rec.onstart = () => {
        if (!endedRef.current && !mutedRef.current) {
          setLiveState("listening");
        }
      };

      rec.onresult = (event: any) => {
        if (endedRef.current) return;
        // Barge-in: stop ongoing TTS if learner starts speaking
        if (typeof window !== "undefined" && window.speechSynthesis?.speaking) {
          stopPlayback();
        }
        const results = event?.results;
        if (!results) return;
        for (let i = event.resultIndex ?? 0; i < results.length; i += 1) {
          const item = results[i];
          if (item?.isFinal) {
            const spoken = String(item[0]?.transcript || "").trim();
            if (spoken) {
              void runFallbackTurn(spoken);
            }
          }
        }
      };

      rec.onerror = (ev: any) => {
        const errCode = String(ev?.error || "");
        if (errCode === "not-allowed" || errCode === "service-not-allowed") {
          setPermissionNote(
            "Microphone permission was blocked in browser or OS settings. You can still type below.",
          );
        }
      };

      rec.onend = () => {
        if (
          fallbackModeRef.current &&
          !mutedRef.current &&
          !endedRef.current &&
          !speakingFallbackRef.current
        ) {
          try {
            rec.start();
          } catch {
            // ignore restart race
          }
        }
      };

      rec.start();
      setLiveState(mutedRef.current ? "paused" : "listening");
    } catch {
      setPermissionNote(
        "Browser speech recognition could not start. Type your question below to hear Vidura reply.",
      );
      setLiveState(mutedRef.current ? "paused" : "listening");
    }
  }, [runFallbackTurn, stopPlayback, stopRecognition]);

  const activateBrowserFallback = useCallback(() => {
    if (endedRef.current || fallbackModeRef.current) return;
    fallbackModeRef.current = true;
    setFallbackMode(true);
    setConnected(false);
    setOfflineMessage("Using browser voice mode. Speak naturally or type below.");
    startBrowserVoiceLoop();
  }, [startBrowserVoiceLoop]);

  useEffect(() => {
    startBrowserVoiceLoopRef.current = startBrowserVoiceLoop;
  }, [startBrowserVoiceLoop]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [transcript]);

  // Connect to Live Mode backend and request microphone access on open
  useEffect(() => {
    let cancelled = false;
    endedRef.current = false;

    async function startLive() {
      try {
        const cfg = await api.get<LiveConfigResponse>(
          `/api/v1/app/live/config?locale=${encodeURIComponent(bcp47Ref.current)}`,
        );
        if (cancelled) return;
        if (!cfg || typeof cfg !== "object" || typeof cfg.enabled !== "boolean" || !cfg.enabled) {
          activateBrowserFallback();
          return;
        }
        if (cfg.frame_interval_ms) {
          frameIntervalMsRef.current = Math.max(1000, cfg.frame_interval_ms);
        }
        if (cfg.frame_max_dim) {
          frameMaxDimRef.current = cfg.frame_max_dim;
        }

        const sess = await api.post<LiveSessionResponse>("/api/v1/app/live/session", {
          locale: bcp47Ref.current,
          topic,
        });
        if (cancelled) return;
        if (!sess || typeof sess !== "object" || typeof sess.ws_path !== "string") {
          activateBrowserFallback();
          return;
        }

        if (navigator.mediaDevices?.getUserMedia) {
          try {
            const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
            if (cancelled) {
              stopMediaStream(micStream);
              return;
            }
            micStreamRef.current = micStream;
          } catch {
            setPermissionNote(
              "Microphone access was denied or unavailable. You can still type questions in Live Mode.",
            );
          }
        } else {
          setPermissionNote(
            "Microphone capture is unavailable in this browser. You can still type questions in Live Mode.",
          );
        }

        const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
        const wsUrl = sess.ws_path.startsWith("ws")
          ? sess.ws_path
          : `${proto}//${window.location.host}${sess.ws_path}`;

        const ws = new WebSocket(wsUrl);
        wsRef.current = ws;

        ws.onopen = () => {
          if (cancelled) return;
          setConnected(true);
          setLiveState("listening");
        };

        ws.onmessage = (ev) => {
          if (cancelled) return;
          try {
            const msg = JSON.parse(ev.data as string) as {
              event?: string;
              text?: string;
              message?: string;
              audio_b64?: string;
              mime_type?: string;
            };
            const evName = msg.event || "";
            if (evName === "listening") {
              setLiveState("listening");
            } else if (evName === "thinking") {
              setLiveState("thinking");
            } else if (evName === "speaking") {
              setLiveState("speaking");
              if (msg.audio_b64) {
                stopPlayback();
                const audio = new Audio(`data:${msg.mime_type || "audio/wav"};base64,${msg.audio_b64}`);
                audioRef.current = audio;
                audio.onended = () => setLiveState("listening");
                audio.play().catch(() => {});
              }
            } else if (evName === "transcript_user" && msg.text) {
              appendItem({ role: "user", text: msg.text });
            } else if (evName === "transcript_assistant" && msg.text) {
              appendItem({ role: "assistant", text: msg.text });
            } else if (evName === "abstained" && msg.text) {
              appendItem({ role: "assistant", text: msg.text, status: "abstained" });
            } else if (evName === "interrupted") {
              stopPlayback();
              setLiveState("listening");
              appendItem({
                role: "system",
                text: "Interrupted. Listening for your next question.",
                status: "interrupted",
              });
            } else if (evName === "error" && msg.message) {
              appendItem({ role: "system", text: msg.message });
            }
          } catch {
            // ignore malformed frames
          }
        };

        ws.onerror = () => {
          if (cancelled) return;
          setConnected(false);
          activateBrowserFallback();
        };

        ws.onclose = () => {
          if (cancelled) return;
          setConnected(false);
          if (!fallbackModeRef.current) {
            setLiveState("paused");
          }
        };
      } catch {
        if (cancelled) return;
        activateBrowserFallback();
      }
    }

    startLive();

    return () => {
      cancelled = true;
      endedRef.current = true;
      fallbackModeRef.current = false;
      if (wsRef.current) {
        try {
          wsRef.current.close();
        } catch {
          // ignore
        }
        wsRef.current = null;
      }
      cleanupAllMedia();
    };
  }, [activateBrowserFallback, appendItem, cleanupAllMedia, stopPlayback, topic]);

  // Sync TopNav language changes to the active live session or browser fallback
  useEffect(() => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "set_locale", locale: bcp47 }));
    } else if (fallbackModeRef.current && !mutedRef.current && !endedRef.current) {
      startBrowserVoiceLoop();
    }
  }, [bcp47, startBrowserVoiceLoop]);

  const startSnapshotLoop = useCallback((stream: MediaStream) => {
    if (snapshotTimerRef.current) {
      clearInterval(snapshotTimerRef.current);
      snapshotTimerRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = stream;
      videoRef.current.play().catch(() => {});
    }

    snapshotTimerRef.current = setInterval(() => {
      const video = videoRef.current;
      if (!video || !wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
      const vw = video.videoWidth || 640;
      const vh = video.videoHeight || 480;
      if (vw === 0 || vh === 0) return;

      const maxDim = frameMaxDimRef.current;
      const scale = Math.min(1, maxDim / Math.max(vw, vh));
      const w = Math.max(64, Math.round(vw * scale));
      const h = Math.max(64, Math.round(vh * scale));

      const canvas = canvasRef.current || document.createElement("canvas");
      canvasRef.current = canvas;
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.drawImage(video, 0, 0, w, h);
      const dataUrl = canvas.toDataURL("image/jpeg", 0.75);
      wsRef.current.send(
        JSON.stringify({
          type: "image_snapshot",
          image_b64: dataUrl,
          speech_trigger: false,
        }),
      );
    }, frameIntervalMsRef.current);
  }, []);

  const toggleMute = () => {
    const nextMuted = !muted;
    mutedRef.current = nextMuted;
    setMuted(nextMuted);
    if (micStreamRef.current) {
      micStreamRef.current.getAudioTracks().forEach((track) => {
        track.enabled = !nextMuted;
      });
    }
    if (fallbackModeRef.current) {
      if (nextMuted) {
        speakingFallbackRef.current = false;
        stopRecognition();
        stopPlayback();
        setLiveState("paused");
      } else {
        startBrowserVoiceLoop();
      }
      return;
    }
    if (nextMuted && liveState === "listening") {
      setLiveState("paused");
    } else if (!nextMuted && connected) {
      setLiveState("listening");
    }
  };

  const toggleCamera = async () => {
    if (cameraOn) {
      if (snapshotTimerRef.current) {
        clearInterval(snapshotTimerRef.current);
        snapshotTimerRef.current = null;
      }
      stopMediaStream(videoStreamRef.current);
      videoStreamRef.current = null;
      if (videoRef.current) videoRef.current.srcObject = null;
      setCameraOn(false);
      return;
    }

    if (screenOn) {
      stopMediaStream(videoStreamRef.current);
      videoStreamRef.current = null;
      setScreenOn(false);
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setPermissionNote("Camera is not supported in this browser. Continuing with voice.");
      return;
    }

    try {
      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: { ideal: "environment" } },
        });
      } catch (firstErr) {
        const firstName =
          firstErr instanceof Error || (typeof firstErr === "object" && firstErr !== null)
            ? String((firstErr as { name?: unknown }).name || "")
            : "";
        if (firstName === "OverconstrainedError" || firstName === "ConstraintNotSatisfiedError") {
          stream = await navigator.mediaDevices.getUserMedia({ video: true });
        } else {
          throw firstErr;
        }
      }
      videoStreamRef.current = stream;
      setCameraOn(true);
      setPermissionNote(null);
      startSnapshotLoop(stream);
    } catch (err) {
      const errName =
        err instanceof Error || (typeof err === "object" && err !== null)
          ? String((err as { name?: unknown }).name || "")
          : "";
      if (errName === "NotAllowedError" || errName === "PermissionDeniedError") {
        setPermissionNote("Camera permission was blocked in browser or OS settings.");
      } else if (errName === "NotFoundError" || errName === "DevicesNotFoundError") {
        setPermissionNote("No camera device was detected on this computer.");
      } else if (errName === "NotReadableError" || errName === "TrackStartError") {
        setPermissionNote("Camera is already in use by another app.");
      } else {
        setPermissionNote(
          errName
            ? `Camera unavailable (${errName}). Continuing with voice-only mode.`
            : "Camera unavailable. Continuing with voice-only mode.",
        );
      }
    }
  };

  const toggleScreenShare = async () => {
    if (screenOn) {
      if (snapshotTimerRef.current) {
        clearInterval(snapshotTimerRef.current);
        snapshotTimerRef.current = null;
      }
      stopMediaStream(videoStreamRef.current);
      videoStreamRef.current = null;
      if (videoRef.current) videoRef.current.srcObject = null;
      setScreenOn(false);
      return;
    }

    if (cameraOn) {
      stopMediaStream(videoStreamRef.current);
      videoStreamRef.current = null;
      setCameraOn(false);
    }

    if (!navigator.mediaDevices?.getDisplayMedia) {
      setPermissionNote(
        "Screen sharing is not supported in this browser. Continuing with voice.",
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({ video: true });
      videoStreamRef.current = stream;
      setScreenOn(true);
      setPermissionNote(null);
      const track = stream.getVideoTracks()[0];
      if (track) {
        track.onended = () => {
          stopMediaStream(stream);
          setScreenOn(false);
        };
      }
      startSnapshotLoop(stream);
    } catch {
      setPermissionNote(
        "Screen share permission was denied or cancelled. Continuing with voice-only mode.",
      );
    }
  };

  const handleInterruptToSpeak = () => {
    speakingFallbackRef.current = false;
    stopPlayback();
    if (fallbackModeRef.current) {
      if (!mutedRef.current) {
        startBrowserVoiceLoop();
      } else {
        setLiveState("paused");
      }
      return;
    }
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "vad_speech_start" }));
    }
    setLiveState(mutedRef.current ? "paused" : "listening");
  };

  const sendLiveText = (e: React.FormEvent) => {
    e.preventDefault();
    const q = quickPrompt.trim();
    if (!q) return;
    if (fallbackModeRef.current) {
      setQuickPrompt("");
      void runFallbackTurn(q);
      return;
    }
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) return;
    if (liveState === "speaking") {
      wsRef.current.send(JSON.stringify({ type: "vad_speech_start" }));
    }
    wsRef.current.send(JSON.stringify({ type: "user_text", text: q, locale: bcp47 }));
    setQuickPrompt("");
  };

  const stateLabel =
    liveState === "listening"
      ? "Listening..."
      : liveState === "thinking"
        ? "Thinking..."
        : liveState === "speaking"
          ? "Speaking..."
          : "Paused";

  return (
    <section
      aria-label="Ask Vidura Live"
      className="rounded-2xl border border-secondary/30 bg-surface p-4 sm:p-5 shadow-sm space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div className="flex items-center gap-2.5">
          <span className="inline-flex size-9 items-center justify-center rounded-full bg-secondary/15 text-secondary">
            <Radio size={18} />
          </span>
          <div>
            <h2 className="font-heading text-base font-bold text-ink flex items-center gap-2">
              <span>Ask Vidura Live</span>
              <span className="rounded-full bg-secondary/10 px-2 py-0.5 text-xs font-semibold text-secondary">
                {bcp47}
              </span>
            </h2>
            <p className="text-xs text-ink-muted" role="status" aria-live="polite">
              {stateLabel}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleEndLive}
          className="inline-flex items-center gap-1.5 rounded-pill bg-rose-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-rose-700 transition-colors"
        >
          <PhoneOff size={14} aria-hidden />
          <span>End Live</span>
        </button>
      </div>

      {offlineMessage && (
        <div
          role={fallbackMode ? "status" : "alert"}
          className={`rounded-control border px-3.5 py-2.5 text-xs ${
            fallbackMode
              ? "border-secondary/30 bg-secondary/5 text-ink"
              : "border-amber-300 bg-amber-50 text-amber-900"
          }`}
        >
          {offlineMessage}
        </div>
      )}

      {permissionNote && (
        <div
          role="status"
          className="rounded-control border border-border bg-page-bg px-3.5 py-2 text-xs text-ink-muted"
        >
          {permissionNote}
        </div>
      )}

      {/* Optional Camera / Screen Preview */}
      {(cameraOn || screenOn) && (
        <div className="relative overflow-hidden rounded-xl border border-border bg-ink/5 aspect-video max-h-56 w-full">
          <video
            ref={videoRef}
            autoPlay
            playsInline
            muted
            className="h-full w-full object-contain"
          />
          <span className="absolute left-2.5 top-2.5 rounded-full bg-surface/90 px-2.5 py-0.5 text-xs font-semibold text-ink shadow-2xs">
            {cameraOn ? "Camera Preview" : "Screen Share Active"}
          </span>
        </div>
      )}

      {/* Controls Bar */}
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={toggleMute}
          aria-pressed={muted}
          className={`inline-flex items-center gap-1.5 rounded-pill border px-3 py-1.5 text-xs font-semibold transition-colors ${
            muted
              ? "border-amber-400 bg-amber-50 text-amber-900"
              : "border-border bg-page-bg text-ink hover:border-secondary"
          }`}
        >
          {muted ? <MicOff size={14} aria-hidden /> : <Mic size={14} aria-hidden />}
          <span>{muted ? "Unmute Mic" : "Mute Mic"}</span>
        </button>

        <button
          type="button"
          onClick={toggleCamera}
          aria-pressed={cameraOn}
          className={`inline-flex items-center gap-1.5 rounded-pill border px-3 py-1.5 text-xs font-semibold transition-colors ${
            cameraOn
              ? "border-secondary bg-secondary/10 text-secondary"
              : "border-border bg-page-bg text-ink hover:border-secondary"
          }`}
        >
          {cameraOn ? <CameraOff size={14} aria-hidden /> : <Camera size={14} aria-hidden />}
          <span>{cameraOn ? "Stop Camera" : "Camera"}</span>
        </button>

        <button
          type="button"
          onClick={toggleScreenShare}
          aria-pressed={screenOn}
          className={`inline-flex items-center gap-1.5 rounded-pill border px-3 py-1.5 text-xs font-semibold transition-colors ${
            screenOn
              ? "border-secondary bg-secondary/10 text-secondary"
              : "border-border bg-page-bg text-ink hover:border-secondary"
          }`}
        >
          {screenOn ? <MonitorOff size={14} aria-hidden /> : <Monitor size={14} aria-hidden />}
          <span>{screenOn ? "Stop Share" : "Screen Share"}</span>
        </button>

        {liveState === "speaking" && (
          <button
            type="button"
            onClick={handleInterruptToSpeak}
            className="inline-flex items-center gap-1.5 rounded-pill border border-secondary bg-secondary/10 px-3 py-1.5 text-xs font-semibold text-secondary hover:bg-secondary/20 transition-colors"
          >
            <Mic size={14} aria-hidden />
            <span>Tap to Speak</span>
          </button>
        )}
      </div>

      {/* Live Scrolling Transcript */}
      <div
        ref={scrollRef}
        aria-label="Live transcript"
        className="max-h-56 min-h-[140px] overflow-y-auto rounded-xl border border-border bg-page-bg p-3 space-y-2.5"
      >
        {transcript.length === 0 ? (
          <p className="text-xs text-ink-muted text-center py-8">
            Speak naturally or send a quick question below. Your tutor will reply step by step.
          </p>
        ) : (
          transcript.map((item) => (
            <div
              key={item.id}
              className={`rounded-xl px-3 py-2 text-xs leading-relaxed ${
                item.role === "user"
                  ? "ml-auto max-w-[85%] bg-secondary/10 border border-secondary/20 text-ink"
                  : item.role === "system"
                    ? "mx-auto max-w-[92%] bg-amber-50 border border-amber-200 text-amber-900"
                    : item.status === "abstained"
                      ? "mr-auto max-w-[90%] bg-amber-50/80 border border-amber-300 text-ink"
                      : "mr-auto max-w-[90%] bg-surface border border-border text-ink"
              }`}
            >
              <div className="flex items-center gap-1.5 font-bold text-secondary mb-0.5">
                {item.role === "assistant" && <Sparkles size={12} aria-hidden />}
                {item.role === "assistant" && <Volume2 size={12} aria-hidden />}
                <span>
                  {item.role === "user"
                    ? "You"
                    : item.role === "system"
                      ? "Live Status"
                      : "Vidura Live"}
                </span>
              </div>
              <p>{item.text}</p>
            </div>
          ))
        )}
      </div>

      {/* Optional quick text input during Live Mode */}
      <form onSubmit={sendLiveText} className="flex items-center gap-2">
        <input
          type="text"
          value={quickPrompt}
          onChange={(e) => setQuickPrompt(e.target.value)}
          disabled={!connected && !fallbackMode}
          placeholder={
            connected || fallbackMode
              ? "Type a quick follow-up while in Live Mode..."
              : "Live Mode disconnected"
          }
          className="flex-1 rounded-control border border-border bg-surface px-3 py-2 text-xs text-ink placeholder:text-ink-muted focus:outline-none focus:ring-2 focus:ring-secondary disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={(!connected && !fallbackMode) || !quickPrompt.trim()}
          className="btn-secondary px-3 py-2 text-xs font-semibold disabled:opacity-40"
        >
          Ask
        </button>
      </form>
    </section>
  );
}
