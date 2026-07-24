import { CommitStrategy, useScribe } from "@elevenlabs/react";
import {
  Keyboard,
  Mic,
  MicOff,
  PhoneOff,
  Volume2,
  X,
} from "lucide-react";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { api } from "../api";
import type { ConversationResponse } from "../types";

type VoiceSessionState =
  | "inactive"
  | "connecting"
  | "listening"
  | "thinking"
  | "speaking"
  | "muted"
  | "error";

export function useVoiceSession({
  configured,
  ttsConfigured,
  disabled,
  onSubmit,
  onCommand,
}: {
  configured: boolean;
  ttsConfigured: boolean;
  disabled: boolean;
  onSubmit: (
    transcript: string,
    sessionId?: string,
  ) => Promise<ConversationResponse | undefined>;
  onCommand: (transcript: string) => {
    handled: boolean;
    message?: string;
    action?: "end" | "mute" | "unmute" | "interrupt";
  };
}) {
  const [state, setState] = useState<VoiceSessionState>("inactive");
  const [active, setActive] = useState(false);
  const [muted, setMuted] = useState(false);
  const [message, setMessage] = useState("");
  const [speakingTurn, setSpeakingTurn] = useState<number>();
  const audioRef = useRef<HTMLAudioElement | undefined>(undefined);
  const activeRef = useRef(false);
  const connectingRef = useRef(false);
  const mutedRef = useRef(false);
  const intentionalEndRef = useRef(false);
  const generationRef = useRef(0);
  const processingRef = useRef(false);
  const queuedTranscriptRef = useRef("");
  const callSessionRef = useRef<string | undefined>(undefined);
  const timeoutRef = useRef<number | undefined>(undefined);
  const onSubmitRef = useRef(onSubmit);
  const onCommandRef = useRef(onCommand);
  const interruptRef = useRef<(announce?: boolean) => void>(() => undefined);
  const endRef = useRef<() => void>(() => undefined);

  useEffect(() => {
    onSubmitRef.current = onSubmit;
  }, [onSubmit]);
  useEffect(() => {
    onCommandRef.current = onCommand;
  }, [onCommand]);

  const closeDisconnectedCall = useCallback((statusMessage: string) => {
    const sessionId = callSessionRef.current;
    callSessionRef.current = undefined;
    queuedTranscriptRef.current = "";
    processingRef.current = false;
    if (sessionId) void api.clearConversation(sessionId).catch(() => undefined);
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
      audioRef.current = undefined;
    }
    activeRef.current = false;
    setActive(false);
    setMuted(false);
    setSpeakingTurn(undefined);
    mutedRef.current = false;
    setState("error");
    setMessage(statusMessage);
  }, []);

  const scribe = useScribe({
    onPartialTranscript: ({ text }) => {
      if (audioRef.current && text.trim().length >= 2) {
        interruptRef.current(true);
      }
    },
    onCommittedTranscript: ({ text }) => {
      const transcript = text.trim();
      if (!transcript || !activeRef.current) return;
      if (processingRef.current) {
        queuedTranscriptRef.current = transcript;
        setMessage("I heard you. I will use that as the next turn.");
        return;
      }
      void handleCommittedRef.current(transcript);
    },
    onError: () => {
      if (!intentionalEndRef.current) {
        closeDisconnectedCall(
          "Live transcription stopped. Your text conversation is still available.",
        );
      }
    },
    onDisconnect: () => {
      if (!intentionalEndRef.current && activeRef.current) {
        closeDisconnectedCall(
          "The live voice session ended. Start a new one when you are ready.",
        );
      }
    },
  });

  const stopAudio = useCallback((announce = false) => {
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
      audioRef.current = undefined;
    }
    setSpeakingTurn(undefined);
    if (activeRef.current) {
      setState(mutedRef.current ? "muted" : "listening");
    } else {
      setState("inactive");
    }
    if (announce) setMessage("Interrupted. I am listening.");
  }, []);
  useEffect(() => {
    interruptRef.current = stopAudio;
  }, [stopAudio]);

  const playTurn = useCallback(async (
    sessionId: string,
    turnIndex: number,
    endAfterPlayback = false,
  ) => {
    stopAudio();
    if (!ttsConfigured) {
      setMessage("Voice playback is not configured. The certified text answer remains available.");
      return;
    }
    const audio = new Audio(api.voicePlaybackUrl(sessionId, turnIndex));
    audio.preload = "auto";
    audioRef.current = audio;
    setSpeakingTurn(turnIndex);
    setState("speaking");
    setMessage("Speaking. Start talking to interrupt.");
    audio.onended = () => {
      audioRef.current = undefined;
      setSpeakingTurn(undefined);
      if (endAfterPlayback) {
        endRef.current();
        return;
      }
      setState(activeRef.current ? (mutedRef.current ? "muted" : "listening") : "inactive");
      setMessage(activeRef.current ? "Listening for your next question." : "");
    };
    const failPlayback = () => {
      audioRef.current = undefined;
      setSpeakingTurn(undefined);
      setState(activeRef.current ? (mutedRef.current ? "muted" : "listening") : "inactive");
      setMessage("Voice playback failed. The certified text answer is still available.");
    };
    audio.onerror = failPlayback;
    try {
      await audio.play();
    } catch {
      failPlayback();
    }
  }, [stopAudio, ttsConfigured]);

  const handleCommittedRef = useRef<(transcript: string) => Promise<void>>(
    async () => undefined,
  );
  const handleCommitted = useCallback(async (transcript: string) => {
    if (!activeRef.current || disabled) return;
    const command = onCommandRef.current(transcript);
    if (command.handled) {
      if (command.action === "end") {
        endRef.current();
        return;
      }
      if (command.action === "mute" && !scribe.isMuted) {
        scribe.mute();
        mutedRef.current = true;
        setMuted(true);
        setState("muted");
      } else if (command.action === "unmute" && scribe.isMuted) {
        scribe.unmute();
        mutedRef.current = false;
        setMuted(false);
        setState("listening");
      } else if (command.action === "interrupt") {
        interruptRef.current();
      }
      setMessage(command.message || "Command completed.");
      return;
    }
    processingRef.current = true;
    const generation = ++generationRef.current;
    stopAudio();
    setState("thinking");
    setMessage("Checking the graph and verifying evidence…");
    let result: ConversationResponse | undefined;
    try {
      result = await onSubmitRef.current(transcript, callSessionRef.current);
    } catch (cause) {
      processingRef.current = false;
      setState(mutedRef.current ? "muted" : "listening");
      setMessage(
        cause instanceof Error
          ? cause.message
          : "FoodGraph could not complete that private voice turn.",
      );
      return;
    }
    if (generation !== generationRef.current || !activeRef.current) {
      processingRef.current = false;
      return;
    }
    processingRef.current = false;
    if (!result) {
      setState(mutedRef.current ? "muted" : "listening");
      setMessage("That turn was withheld. You can rephrase it or continue by typing.");
    } else if (!result.can_continue) {
      callSessionRef.current = result.session_id;
      if (ttsConfigured) {
        await playTurn(result.session_id, result.turn_count, true);
      } else {
        endRef.current();
        setMessage("Turn limit reached. Start a new conversation to continue.");
      }
      return;
    } else if (ttsConfigured) {
      callSessionRef.current = result.session_id;
      await playTurn(result.session_id, result.turn_count);
    } else {
      callSessionRef.current = result.session_id;
      setState(mutedRef.current ? "muted" : "listening");
      setMessage("Answer ready. Voice playback is not configured.");
    }
    const queued = queuedTranscriptRef.current;
    queuedTranscriptRef.current = "";
    if (queued && activeRef.current) {
      await handleCommittedRef.current(queued);
    }
  }, [disabled, playTurn, scribe, stopAudio, ttsConfigured]);
  useEffect(() => {
    handleCommittedRef.current = handleCommitted;
  }, [handleCommitted]);

  const end = useCallback(() => {
    intentionalEndRef.current = true;
    connectingRef.current = false;
    generationRef.current += 1;
    processingRef.current = false;
    queuedTranscriptRef.current = "";
    window.clearTimeout(timeoutRef.current);
    stopAudio();
    scribe.disconnect();
    activeRef.current = false;
    setActive(false);
    setMuted(false);
    mutedRef.current = false;
    const sessionId = callSessionRef.current;
    callSessionRef.current = undefined;
    if (sessionId) void api.clearConversation(sessionId).catch(() => undefined);
    setMessage("");
    setState("inactive");
  }, [scribe, stopAudio]);

  const start = useCallback(async () => {
    if (!configured || disabled || activeRef.current || connectingRef.current) return;
    connectingRef.current = true;
    intentionalEndRef.current = false;
    setMessage("");
    setState("connecting");
    try {
      const session = await api.realtimeVoiceToken();
      await scribe.connect({
        token: session.token,
        modelId: session.model,
        languageCode: session.language,
        commitStrategy: CommitStrategy.VAD,
        vadSilenceThresholdSecs: session.vad_silence_threshold_secs,
        vadThreshold: 0.4,
        minSpeechDurationMs: 160,
        minSilenceDurationMs: 120,
        microphone: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
          channelCount: 1,
        },
      });
      activeRef.current = true;
      connectingRef.current = false;
      setActive(true);
      setMuted(false);
      mutedRef.current = false;
      setState("listening");
      setMessage("Listening. Speech is processed transiently and never added to chat.");
      timeoutRef.current = window.setTimeout(end, session.max_session_seconds * 1_000);
    } catch (error) {
      activeRef.current = false;
      connectingRef.current = false;
      setActive(false);
      setState("error");
      setMessage(
        error instanceof Error
          ? error.message
          : "FoodGraph could not start the live voice session.",
      );
    }
  }, [configured, disabled, end, scribe]);

  const toggleMute = useCallback(() => {
    if (!activeRef.current) return;
    if (scribe.isMuted) {
      scribe.unmute();
      setMuted(false);
      mutedRef.current = false;
      setState("listening");
      setMessage("Listening for your next question.");
    } else {
      scribe.mute();
      setMuted(true);
      mutedRef.current = true;
      setState("muted");
      setMessage("Microphone muted. The voice session remains connected.");
    }
  }, [scribe]);

  useEffect(() => {
    endRef.current = end;
  }, [end]);
  useEffect(() => {
    if (disabled && activeRef.current) endRef.current();
  }, [disabled]);
  useEffect(() => () => endRef.current(), []);

  return {
    active,
    state,
    muted,
    message,
    speakingTurn,
    start,
    end,
    toggleMute,
    interrupt: () => stopAudio(true),
    playTurn,
  };
}

export type VoiceSessionController = ReturnType<typeof useVoiceSession>;

export function VoiceSessionBar({
  voice,
  configured,
  disabled,
  onTypeInstead,
}: {
  voice: ReturnType<typeof useVoiceSession>;
  configured: boolean;
  disabled: boolean;
  onTypeInstead: () => void;
}) {
  if (!voice.active && voice.state === "speaking") {
    return (
      <section
        className="voice-session-active"
        data-state="speaking"
        aria-label="Final spoken answer"
      >
        <div className="voice-session-state">
          <span className="voice-wave" aria-hidden>
            <i /><i /><i /><i /><i />
          </span>
          <div>
            <strong>Speaking final answer</strong>
            <small>The turn limit was reached. Start a new conversation to continue.</small>
          </div>
        </div>
        <div className="voice-session-actions">
          <button type="button" onClick={voice.interrupt}>
            <X aria-hidden /> Interrupt
          </button>
        </div>
      </section>
    );
  }

  if (!voice.active) {
    return (
      <div className="voice-session-start">
        <button
          type="button"
          className="conversation-mic"
          onClick={() => void voice.start()}
          disabled={disabled || !configured || voice.state === "connecting"}
          aria-label="Start hands-free voice conversation"
        >
          <Mic aria-hidden />
        </button>
        <div>
          <strong>
            {voice.state === "connecting"
              ? "Connecting microphone…"
              : configured
                ? "Start voice conversation"
                : "Voice unavailable"}
          </strong>
          <small>
            {configured
              ? "Call mode: speech is processed transiently and never shown in chat. FoodGraph stores no raw audio; provider retention follows your ElevenLabs settings."
              : "Configure ElevenLabs to enable live transcription."}
          </small>
        </div>
        {voice.state === "error" && voice.message ? (
          <p role="status">{voice.message}</p>
        ) : null}
      </div>
    );
  }

  const stateLabel = {
    inactive: "Ready",
    connecting: "Connecting…",
    listening: "Listening",
    thinking: "Checking evidence",
    speaking: "Speaking",
    muted: "Muted",
    error: "Voice error",
  }[voice.state];

  return (
    <section className="voice-session-active" data-state={voice.state} aria-label="Live voice conversation">
      <div className="voice-session-state">
        <span className="voice-wave" aria-hidden>
          <i /><i /><i /><i /><i />
        </span>
        <div>
          <strong>{stateLabel}</strong>
          <small>{voice.message || "Speak naturally."}</small>
        </div>
      </div>
      <div className="voice-session-actions">
        {voice.state === "speaking" ? (
          <button type="button" onClick={voice.interrupt}>
            <X aria-hidden /> Interrupt
          </button>
        ) : (
          <button type="button" onClick={voice.toggleMute}>
            {voice.muted ? <Mic aria-hidden /> : <MicOff aria-hidden />}
            {voice.muted ? "Resume" : "Mute"}
          </button>
        )}
        <button
          type="button"
          onClick={() => {
            if (!voice.muted) voice.toggleMute();
            onTypeInstead();
          }}
        >
          <Keyboard aria-hidden /> Type instead
        </button>
        <button type="button" className="voice-end" onClick={voice.end}>
          <PhoneOff aria-hidden /> End
        </button>
      </div>
      <p className="sr-only" aria-live="polite">{stateLabel}. {voice.message}</p>
      {voice.state === "speaking" ? <Volume2 className="voice-speaking-icon" aria-hidden /> : null}
    </section>
  );
}
