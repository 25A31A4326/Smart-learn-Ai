import React, { useEffect, useRef, useState } from 'react';
import {
  Mic,
  MicOff,
  Square,
  Volume2,
  VolumeX,
  X,
  AlertTriangle,
  Loader2,
  Sparkles,
} from 'lucide-react';

function stripMarkdownForSpeech(text) {
  return String(text || '')
    .replace(/```[\s\S]*?```/g, ' Code block omitted. ')
    .replace(/`([^`]+)`/g, '$1')
    .replace(/[#*_>~]/g, '')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}

export default function VoiceModeModal({ open, onClose, onAskVoice, aiLabel = 'SmartLearn AI' }) {
  const [phase, setPhase] = useState('idle'); // idle | listening | thinking | speaking | error
  const [active, setActive] = useState(false);
  const [muted, setMuted] = useState(false);
  const [voiceLang, setVoiceLang] = useState('en-US');
  const [transcript, setTranscript] = useState('');
  const [lastReply, setLastReply] = useState('');
  const [error, setError] = useState('');

  const recRef = useRef(null);
  const activeRef = useRef(false);
  const mutedRef = useRef(false);
  const busyRef = useRef(false);
  const errorRef = useRef(false);
  const langRef = useRef('en-US');

  useEffect(() => {
    langRef.current = voiceLang;
  }, [voiceLang]);

  useEffect(() => {
    activeRef.current = active;
  }, [active]);

  useEffect(() => {
    mutedRef.current = muted;
    if (muted && typeof window !== 'undefined' && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
  }, [muted]);

  const stopAll = () => {
    activeRef.current = false;
    setActive(false);
    busyRef.current = false;
    try {
      recRef.current?.stop();
    } catch {
      // ignore
    }
    recRef.current = null;
    try {
      window.speechSynthesis?.cancel();
    } catch {
      // ignore
    }
    setPhase('idle');
  };

  useEffect(() => {
    if (!open) {
      stopAll();
      setTranscript('');
      setLastReply('');
      setError('');
    }
    return () => {
      stopAll();
    };
  }, [open]);

  if (!open) return null;

  const speakText = (text) =>
    new Promise((resolve) => {
      if (mutedRef.current || !window.speechSynthesis) {
        resolve();
        return;
      }
      try {
        window.speechSynthesis.cancel();
        const spoken = stripMarkdownForSpeech(text);
        if (!spoken) {
          resolve();
          return;
        }
        const utter = new SpeechSynthesisUtterance(spoken.slice(0, 1200));
        // Auto-match Telugu script or user's selected voice language
        const hasTelugu = /[\u0C00-\u0C7F]/.test(spoken);
        utter.lang = hasTelugu ? 'te-IN' : langRef.current;
        utter.rate = 1.0;
        utter.pitch = 1.0;
        utter.onstart = () => setPhase('speaking');
        utter.onend = () => resolve();
        utter.onerror = () => resolve();
        window.speechSynthesis.speak(utter);
      } catch {
        resolve();
      }
    });

  const listenOnce = () => {
    if (!activeRef.current) return;
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      setError(
        'Voice recognition is not supported in this browser. Try Chrome, Edge, or Safari over HTTPS/localhost.'
      );
      setPhase('error');
      setActive(false);
      activeRef.current = false;
      return;
    }

    const rec = new SpeechRec();
    rec.lang = langRef.current;
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    recRef.current = rec;
    errorRef.current = false;

    let finalSpoken = '';

    rec.onstart = () => {
      setError('');
      setPhase('listening');
    };

    rec.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const chunk = event.results[i][0].transcript;
        if (event.results[i].isFinal) finalSpoken += `${chunk} `;
        else interim += chunk;
      }
      setTranscript((finalSpoken + interim).trim());
    };

    rec.onerror = (event) => {
      if (event.error === 'not-allowed' || event.error === 'permission-denied') {
        errorRef.current = true;
        setError('Microphone permission was denied. Please allow microphone access in your browser settings and try again.');
        setPhase('error');
        setActive(false);
        activeRef.current = false;
        return;
      }
      if (event.error === 'no-speech') {
        if (activeRef.current && !busyRef.current) {
          setTimeout(listenOnce, 300);
        }
        return;
      }
      errorRef.current = true;
      setError(`Speech recognition error: ${event.error}.`);
      setPhase('error');
    };

    rec.onend = async () => {
      const cleaned = finalSpoken.trim();
      if (!cleaned || !activeRef.current || busyRef.current) {
        if (activeRef.current && !busyRef.current && !errorRef.current) {
          setTimeout(listenOnce, 350);
        }
        return;
      }
      busyRef.current = true;
      setPhase('thinking');
      setLastReply('');
      try {
        const reply = await onAskVoice(cleaned);
        if (!activeRef.current) return;
        if (reply) {
          setLastReply(reply);
          await speakText(reply);
        }
      } catch (err) {
        setError(err.message || 'Could not process voice question.');
      } finally {
        busyRef.current = false;
        if (activeRef.current) {
          setTranscript('');
          setPhase('listening');
          setTimeout(listenOnce, 350);
        } else {
          setPhase('idle');
        }
      }
    };

    try {
      rec.start();
    } catch (err) {
      setError(`Could not start microphone: ${err.message}`);
      setPhase('error');
      setActive(false);
      activeRef.current = false;
    }
  };

  const handleStart = async () => {
    setError('');
    setTranscript('');
    setLastReply('');

    // Explicitly request microphone permission first for clear error feedback
    if (navigator.mediaDevices?.getUserMedia) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        stream.getTracks().forEach((t) => t.stop());
      } catch {
        setError(
          'Microphone access was denied or no microphone was detected. Please grant microphone permission and try again.'
        );
        setPhase('error');
        return;
      }
    }

    setActive(true);
    activeRef.current = true;
    listenOnce();
  };

  const statusMeta = {
    idle: { label: 'Ready to start Voice Mode', color: 'text-[#50667C]', ring: 'bg-[#C9D5E2] border-[#9FB3C7]' },
    listening: { label: 'Listening... speak your question', color: 'text-[#263B50]', ring: 'bg-[#526E88]/20 border-[#526E88] animate-pulse' },
    thinking: { label: `Thinking with ${aiLabel}...`, color: 'text-[#3C5873]', ring: 'bg-[#526E88]/15 border-[#526E88]/60' },
    speaking: { label: 'AI is speaking...', color: 'text-emerald-800', ring: 'bg-emerald-500/20 border-emerald-500 animate-pulse' },
    error: { label: 'Voice interaction paused', color: 'text-rose-800', ring: 'bg-rose-100 border-rose-300' },
  }[phase];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#263B50]/50 backdrop-blur-sm p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Voice Mode"
        className="sl-card w-full max-w-md p-6 sm:p-7 space-y-6 shadow-soft bg-[#E8EDF3]"
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-[#526E88] text-white sl-on-accent flex items-center justify-center">
              <Sparkles className="h-4 w-4 sl-on-accent" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-[#263B50]">Voice Mode</h2>
              <p className="text-[11px] text-[#50667C]">Two-way voice with {aiLabel}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => {
              stopAll();
              onClose?.();
            }}
            className="p-2 rounded-xl text-[#50667C] hover:text-[#263B50] hover:bg-[#D6E0EA]"
            aria-label="Close Voice Mode"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Visual Indicator */}
        <div className="flex flex-col items-center justify-center py-4 space-y-4">
          <div
            className={`h-24 w-24 rounded-full border-2 flex items-center justify-center transition-all ${statusMeta.ring}`}
          >
            {phase === 'thinking' ? (
              <Loader2 className="h-9 w-9 text-[#526E88] animate-spin" />
            ) : phase === 'speaking' ? (
              <Volume2 className="h-9 w-9 text-emerald-700" />
            ) : active ? (
              <Mic className="h-9 w-9 text-[#526E88]" />
            ) : (
              <MicOff className="h-9 w-9 text-[#62788E]" />
            )}
          </div>
          <p className={`text-sm font-medium ${statusMeta.color}`}>{statusMeta.label}</p>
          <select
            aria-label="Voice language"
            value={voiceLang}
            onChange={(e) => setVoiceLang(e.target.value)}
            disabled={active}
            className="sl-input text-xs py-1.5 w-auto"
          >
            <option value="en-US">English (US)</option>
            <option value="en-IN">English (India)</option>
            <option value="te-IN">Telugu (తెలుగు)</option>
            <option value="hi-IN">Hindi (हिन्दी)</option>
            <option value="ta-IN">Tamil (தமிழ்)</option>
          </select>
        </div>

        {/* Live Transcript & Last Reply */}
        {(transcript || lastReply) && (
          <div className="rounded-xl bg-[#D6E0EA] border border-[#B8C6D6] p-3.5 space-y-2 max-h-40 overflow-y-auto text-xs">
            {transcript && (
              <div>
                <span className="font-semibold text-[#263B50]">You: </span>
                <span className="text-[#3D546B]">{transcript}</span>
              </div>
            )}
            {lastReply && (
              <div className="pt-1 border-t border-[#B8C6D6]">
                <span className="font-semibold text-[#3C5873]">AI: </span>
                <span className="text-[#263B50]">{stripMarkdownForSpeech(lastReply).slice(0, 260)}</span>
              </div>
            )}
          </div>
        )}

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2.5 flex items-start gap-2 text-xs text-rose-800">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-rose-600" />
            <span>{error}</span>
          </div>
        )}

        {/* Controls */}
        <div className="grid grid-cols-2 gap-2.5">
          {!active ? (
            <button
              type="button"
              onClick={handleStart}
              className="sl-btn-primary col-span-2 py-2.5"
            >
              <Mic className="h-4 w-4 sl-on-accent" />
              <span className="sl-on-accent">Start Voice Conversation</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={stopAll}
              className="col-span-2 inline-flex items-center justify-center gap-2 rounded-xl bg-rose-600 hover:bg-rose-700 text-white sl-on-accent font-medium py-2.5 text-sm transition-colors"
            >
              <Square className="h-4 w-4 fill-current sl-on-accent" />
              <span className="sl-on-accent">Stop Conversation</span>
            </button>
          )}

          <button
            type="button"
            onClick={() => setMuted((m) => !m)}
            className="sl-btn-secondary text-xs py-2"
          >
            {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
            {muted ? 'Unmute Audio' : 'Mute Audio'}
          </button>

          <button
            type="button"
            onClick={() => {
              stopAll();
              onClose?.();
            }}
            className="sl-btn-secondary text-xs py-2"
          >
            Close Voice Mode
          </button>
        </div>
      </div>
    </div>
  );
}
