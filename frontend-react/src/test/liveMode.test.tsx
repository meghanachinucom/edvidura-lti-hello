// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import { LiveModePanel } from "@/components/learner/LiveModePanel";
import { api } from "@/lib/api";

class MockWebSocket {
  static OPEN = 1;
  static instances: MockWebSocket[] = [];
  readyState = MockWebSocket.OPEN;
  onopen: (() => void) | null = null;
  onmessage: ((ev: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  sent: string[] = [];

  constructor(public url: string) {
    MockWebSocket.instances.push(this);
    setTimeout(() => {
      this.onopen?.();
    }, 0);
  }

  send(data: string) {
    this.sent.push(data);
  }

  close() {
    this.readyState = 3;
    this.onclose?.();
  }
}

describe("Ask Vidura LiveModePanel", () => {
  const originalWebSocket = globalThis.WebSocket;
  const originalMediaDevices = navigator.mediaDevices;

  beforeEach(() => {
    MockWebSocket.instances = [];
    (globalThis as unknown as { WebSocket: typeof WebSocket }).WebSocket =
      MockWebSocket as unknown as typeof WebSocket;
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
    (globalThis as unknown as { WebSocket: typeof WebSocket }).WebSocket = originalWebSocket;
    Object.defineProperty(navigator, "mediaDevices", {
      value: originalMediaDevices,
      configurable: true,
    });
  });

  it("activates browser-native voice fallback when live backend is unreachable and cleans up on End Live", async () => {
    vi.spyOn(api, "get").mockRejectedValueOnce(new Error("Network error"));
    const abortMock = vi.fn();
    const startMock = vi.fn();
    let recInstance: any = null;

    class MockSpeechRecognition {
      lang = "en-IN";
      continuous = false;
      interimResults = false;
      onstart: (() => void) | null = null;
      onresult: ((ev: any) => void) | null = null;
      onerror: ((ev: any) => void) | null = null;
      onend: (() => void) | null = null;
      constructor() {
        recInstance = this;
      }
      start() {
        startMock();
        this.onstart?.();
      }
      abort() {
        abortMock();
      }
    }

    let lastUtterance: any = null;
    const speakMock = vi.fn((u: any) => {
      lastUtterance = u;
    });
    const cancelMock = vi.fn();
    const resumeMock = vi.fn();
    (window as any).SpeechRecognition = MockSpeechRecognition;
    (window as any).SpeechSynthesisUtterance = class {
      text: string;
      lang = "en-IN";
      voice: any = null;
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(t: string) {
        this.text = t;
      }
    };
    Object.defineProperty(window, "speechSynthesis", {
      value: {
        speak: speakMock,
        cancel: cancelMock,
        resume: resumeMock,
        getVoices: () => [{ lang: "en-IN", name: "Local Voice", default: true }],
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        speaking: false,
      },
      configurable: true,
    });

    const onClose = vi.fn();
    const onAskTutor = vi.fn().mockResolvedValue("Subtract 5 from both sides. What is 2x?");
    const onRecordTurn = vi.fn();

    render(
      <LiveModePanel
        topic="Linear Equations"
        onClose={onClose}
        onAskTutor={onAskTutor}
        onRecordTurn={onRecordTurn}
      />,
    );

    await waitFor(() => {
      expect(screen.getByText(/Using browser voice mode/i)).toBeTruthy();
      expect(startMock).toHaveBeenCalledTimes(1);
    });

    // Simulate SpeechRecognition auto-restart after onend when active & unmuted
    recInstance.onend?.();
    expect(startMock).toHaveBeenCalledTimes(2);

    // Simulate SpeechRecognition diagnostics (network / audio-capture / not-allowed)
    recInstance.onerror?.({ error: "network" });
    await waitFor(() => {
      expect(
        screen.getByText(/Browser speech recognition service is unavailable right now/i),
      ).toBeTruthy();
    });
    recInstance.onerror?.({ error: "audio-capture" });
    await waitFor(() => {
      expect(screen.getByText("No active microphone input detected.")).toBeTruthy();
    });
    recInstance.onerror?.({ error: "not-allowed" });
    await waitFor(() => {
      expect(
        screen.getByText("Microphone speech recognition is blocked in browser settings."),
      ).toBeTruthy();
    });

    // Simulate live interim speech text before final result
    recInstance.onresult?.({
      resultIndex: 0,
      results: [{ isFinal: false, 0: { transcript: "Help me solve" } }],
    });
    await waitFor(() => {
      expect(screen.getByText(/Hearing: Help me solve/i)).toBeTruthy();
    });

    // Simulate recognized final spoken question
    recInstance.onresult?.({
      resultIndex: 0,
      results: [{ isFinal: true, 0: { transcript: "Help me solve 2x + 5 = 15" } }],
    });

    await waitFor(() => {
      expect(onAskTutor).toHaveBeenCalledWith("Help me solve 2x + 5 = 15");
      expect(onRecordTurn).toHaveBeenCalledWith(
        "Help me solve 2x + 5 = 15",
        "Subtract 5 from both sides. What is 2x?",
      );
      expect(resumeMock).toHaveBeenCalled();
      expect(speakMock).toHaveBeenCalled();
      expect(screen.getByText("Subtract 5 from both sides. What is 2x?")).toBeTruthy();
      // Recognition must pause while TTS is speaking to prevent speaker-echo loops
      expect(abortMock).toHaveBeenCalledTimes(1);
      expect(screen.getAllByText("Speaking...").length).toBeGreaterThan(0);
    });

    // Finish TTS playback -> waits ~150ms for speaker echo to clear, then resumes recognition
    lastUtterance?.onend?.();
    await waitFor(() => {
      expect(startMock).toHaveBeenCalledTimes(3);
      expect(screen.getAllByText("Listening...").length).toBeGreaterThan(0);
    });

    // White-label & no em-dash check
    const containerText = document.body.textContent || "";
    for (const forbidden of ["pipecat", "qwen", "sarvam", "whisper", "—"]) {
      expect(containerText.toLowerCase()).not.toContain(forbidden);
    }

    fireEvent.click(screen.getByRole("button", { name: /end live/i }));
    expect(abortMock).toHaveBeenCalled();
    expect(cancelMock).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();

    delete (window as any).SpeechRecognition;
  });

  it("transitions through listening, thinking, speaking, and cleans up media tracks on End Live", async () => {
    const micTrackStop = vi.fn();
    const camTrackStop = vi.fn();

    Object.defineProperty(navigator, "mediaDevices", {
      value: {
        getUserMedia: vi.fn().mockImplementation(async (constraints: MediaStreamConstraints) => {
          if (constraints.video) {
            return { getTracks: () => [{ stop: camTrackStop }], getAudioTracks: () => [], getVideoTracks: () => [] };
          }
          return {
            getTracks: () => [{ stop: micTrackStop }],
            getAudioTracks: () => [{ enabled: true, stop: micTrackStop }],
            getVideoTracks: () => [],
          };
        }),
      },
      configurable: true,
    });

    vi.spyOn(api, "get").mockResolvedValueOnce({
      enabled: true,
      mock_mode: true,
      locale: "en-IN",
      frame_interval_ms: 1500,
      frame_max_dim: 1024,
    });
    vi.spyOn(api, "post").mockResolvedValueOnce({
      session_id: "live-abc123",
      ws_path: "/api/v1/app/live/ws/live-abc123",
    });

    const onClose = vi.fn();
    render(<LiveModePanel topic="Linear Equations" onClose={onClose} />);

    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toBe("Listening...");
    });

    const ws = MockWebSocket.instances[0];
    expect(ws).toBeDefined();
    if (!ws) throw new Error("Expected WebSocket");

    ws.onmessage?.({ data: JSON.stringify({ event: "thinking" }) });
    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toBe("Thinking...");
    });

    ws.onmessage?.({
      data: JSON.stringify({ event: "transcript_assistant", text: "Subtract 5 from both sides." }),
    });
    ws.onmessage?.({ data: JSON.stringify({ event: "speaking", text: "Subtract 5 from both sides." }) });
    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toBe("Speaking...");
      expect(screen.getByText("Subtract 5 from both sides.")).toBeTruthy();
    });

    // Enable camera then End Live -> both mic and camera tracks must stop
    fireEvent.click(screen.getByRole("button", { name: /^camera$/i }));
    await waitFor(() => {
      expect(screen.getByText("Camera Live")).toBeTruthy();
    });

    fireEvent.click(screen.getByRole("button", { name: /end live/i }));
    expect(micTrackStop).toHaveBeenCalled();
    expect(camTrackStop).toHaveBeenCalled();
    expect(onClose).toHaveBeenCalled();
  });

  it("falls back cleanly when microphone permission is denied", async () => {
    Object.defineProperty(navigator, "mediaDevices", {
      value: {
        getUserMedia: vi.fn().mockRejectedValue(new Error("Permission denied")),
      },
      configurable: true,
    });

    vi.spyOn(api, "get").mockResolvedValueOnce({ enabled: true, locale: "en-IN" });
    vi.spyOn(api, "post").mockResolvedValueOnce({
      session_id: "live-perm1",
      ws_path: "/api/v1/app/live/ws/live-perm1",
    });

    render(<LiveModePanel topic="Linear Equations" onClose={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText(/Microphone access was denied or unavailable/i)).toBeTruthy();
    });
  });

  it("retries with { video: true } on OverconstrainedError and shows specific camera error causes", async () => {
    const camTrackStop = vi.fn();
    const getUserMedia = vi
      .fn()
      // 1. Initial mic call
      .mockResolvedValueOnce({
        getTracks: () => [],
        getAudioTracks: () => [],
        getVideoTracks: () => [],
      })
      // 2. First camera attempt -> OverconstrainedError
      .mockRejectedValueOnce(Object.assign(new Error("Constraint"), { name: "OverconstrainedError" }))
      // 3. Automatic fallback { video: true } -> succeeds
      .mockResolvedValueOnce({
        getTracks: () => [{ stop: camTrackStop }],
        getAudioTracks: () => [],
        getVideoTracks: () => [],
      })
      // 4. Subsequent camera attempt -> NotFoundError
      .mockRejectedValueOnce(Object.assign(new Error("No device"), { name: "NotFoundError" }));

    Object.defineProperty(navigator, "mediaDevices", {
      value: { getUserMedia },
      configurable: true,
    });

    vi.spyOn(api, "get").mockResolvedValueOnce({ enabled: true, locale: "en-IN" });
    vi.spyOn(api, "post").mockResolvedValueOnce({
      session_id: "live-cam1",
      ws_path: "/api/v1/app/live/ws/live-cam1",
    });

    render(<LiveModePanel topic="Linear Equations" onClose={vi.fn()} />);
    await waitFor(() => {
      expect(screen.getByRole("status").textContent).toBe("Listening...");
    });

    // Click Camera -> OverconstrainedError triggers fallback { video: true }
    fireEvent.click(screen.getByRole("button", { name: /^camera$/i }));
    await waitFor(() => {
      expect(screen.getByText("Camera Live")).toBeTruthy();
    });
    expect(getUserMedia).toHaveBeenCalledWith({ video: true });

    // Stop Camera, then click Camera again -> NotFoundError shows specific message
    fireEvent.click(screen.getByRole("button", { name: /stop camera/i }));
    fireEvent.click(screen.getByRole("button", { name: /^camera$/i }));
    await waitFor(() => {
      expect(screen.getByText("No camera device was detected on this computer.")).toBeTruthy();
    });
  });
});
