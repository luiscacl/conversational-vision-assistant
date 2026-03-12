import type { ConversationPhase } from '../protocol/socket-protocol'
import { PHASE } from '../protocol/socket-protocol'

export type DisplayState =
  | 'idle'
  | 'connecting'
  | 'listening'
  | 'user_speaking'
  | 'transcribing'
  | 'analyzing'
  | 'responding'
  | 'error'

const SPEECH_LEVEL_THRESHOLD = 0.02

export interface DisplayStateResult {
  state: DisplayState
  label: string
  showAudioBars: boolean
}

export function phaseToDisplayState(
  phase: ConversationPhase,
  audioLevel: number = 0,
): DisplayStateResult {
  if (phase === PHASE.Idle) {
    return { state: 'idle', label: 'Idle', showAudioBars: false }
  }

  if (phase === PHASE.Connecting) {
    return { state: 'connecting', label: 'Connecting', showAudioBars: false }
  }

  if (phase === PHASE.Error) {
    return { state: 'error', label: 'Error', showAudioBars: false }
  }

  if (phase === PHASE.Listening) {
    const hasSpeech = audioLevel > SPEECH_LEVEL_THRESHOLD
    return {
      state: hasSpeech ? 'user_speaking' : 'listening',
      label: hasSpeech ? 'Speaking' : 'Listening',
      showAudioBars: true,
    }
  }

  if (phase === PHASE.Transcribing) {
    return { state: 'transcribing', label: 'Transcribing', showAudioBars: false }
  }

  if (phase === PHASE.Analyzing) {
    return { state: 'analyzing', label: 'Analyzing', showAudioBars: false }
  }

  return { state: 'idle', label: 'Idle', showAudioBars: false }
}
