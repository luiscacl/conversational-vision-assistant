import { useCallback, useEffect, useRef, useState } from 'react'

export type TTSStatus = 'disabled' | 'idle' | 'speaking' | 'error'

const TTS_ENABLED_KEY = 'tts_enabled'
const TTS_LOG_PREFIX = '[TTS]'

function getStoredEnabled(): boolean {
  try {
    const stored = localStorage.getItem(TTS_ENABLED_KEY)
    if (stored === null) return true
    return stored === 'true'
  } catch {
    return true
  }
}

function setStoredEnabled(value: boolean): void {
  try {
    localStorage.setItem(TTS_ENABLED_KEY, String(value))
  } catch {
  }
}

function log(event: string, detail?: Record<string, unknown>): void {
  if (typeof window !== 'undefined' && import.meta.env.DEV) {
    console.debug(TTS_LOG_PREFIX, event, detail ?? '')
  }
}

function getEnUsVoice(syn: SpeechSynthesis): SpeechSynthesisVoice | null {
  const voices = syn.getVoices()
  const enUs = voices.find((v) => v.lang === 'en-US')
  if (enUs) return enUs
  return voices.find((v) => v.lang.startsWith('en')) ?? null
}

export function useTTS(isActive: boolean) {
  const [enabled, setEnabledState] = useState(getStoredEnabled)
  const [status, setStatus] = useState<TTSStatus>(() =>
    getStoredEnabled() ? 'idle' : 'disabled',
  )
  const [unblocked, setUnblocked] = useState(false)
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null)
  const synthesisRef = useRef<SpeechSynthesis | null>(null)

  const stop = useCallback(() => {
    const syn = typeof window !== 'undefined' ? window.speechSynthesis : null
    if (syn) {
      syn.cancel()
      log('cancel')
    }
    setStatus((s) => (s === 'speaking' ? 'idle' : s))
  }, [])

  const unblock = useCallback(() => {
    const syn = typeof window !== 'undefined' ? window.speechSynthesis : null
    if (!syn) {
      log('unblock_skip', { reason: 'no_speechSynthesis' })
      return
    }
    if (unblocked) {
      log('unblock_skip', { reason: 'already_unblocked' })
      return
    }
    try {
      const u = new SpeechSynthesisUtterance(' ')
      u.lang = 'en-US'
      const voice = getEnUsVoice(syn)
      if (voice) u.voice = voice
      u.volume = 0.01
      u.rate = 10
      u.onend = () => {
        setUnblocked(true)
        log('unblocked')
      }
      u.onerror = () => {
        setUnblocked(true)
        log('unblock_error', { error: 'warmup_failed' })
      }
      syn.speak(u)
    } catch (err) {
      log('unblock_error', { error: String(err) })
    }
  }, [unblocked])

  const speak = useCallback(
    (text: string) => {
      if (!enabled || !text?.trim()) return

      const syn =
        typeof window !== 'undefined' ? window.speechSynthesis : null
      if (!syn) {
        setStatus('error')
        log('error', { reason: 'no_speechSynthesis' })
        return
      }

      syn.cancel()
      log('speak', { length: text.trim().length })

      const utterance = new SpeechSynthesisUtterance(text.trim())
      utterance.lang = 'en-US'
      const voice = getEnUsVoice(syn)
      if (voice) utterance.voice = voice
      utterance.rate = 0.95
      utterance.pitch = 1
      utterance.volume = 1

      utterance.onstart = () => setStatus('speaking')
      utterance.onend = () => setStatus('idle')
      utterance.onerror = (e) => {
        setStatus('error')
        log('error', { reason: e.error ?? 'utterance_error' })
      }

      utteranceRef.current = utterance
      synthesisRef.current = syn
      syn.speak(utterance)
    },
    [enabled],
  )

  const setEnabled = useCallback((value: boolean) => {
    setEnabledState(value)
    setStoredEnabled(value)
    if (!value) {
      const syn = typeof window !== 'undefined' ? window.speechSynthesis : null
      if (syn) syn.cancel()
      setStatus('disabled')
      log('disabled')
    } else {
      setStatus('idle')
      log('enabled')
    }
  }, [])

  useEffect(() => {
    if (!isActive) {
      stop()
    }
  }, [isActive, stop])

  useEffect(() => {
    return () => {
      const syn = typeof window !== 'undefined' ? window.speechSynthesis : null
      if (syn) syn.cancel()
    }
  }, [])

  return { speak, stop, unblock, status, enabled, setEnabled }
}
