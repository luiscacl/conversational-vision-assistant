export const CLIENT_EVENT = {
  AudioChunk: 'audio_chunk',
  VideoFrame: 'video_frame',
  EndUtterance: 'end_utterance',
  Stop: 'stop',
  Ping: 'ping',
} as const

export type ClientEventType = (typeof CLIENT_EVENT)[keyof typeof CLIENT_EVENT]

export const SERVER_EVENT = {
  SessionReady: 'session_ready',
  Status: 'status',
  UserMessage: 'user_message',
  AssistantMessage: 'assistant_message',
  PipelineError: 'pipeline_error',
  SpeechEnded: 'speech_ended',
  TurnMetrics: 'turn_metrics',
  Pong: 'pong',
} as const

export type ServerEventType = (typeof SERVER_EVENT)[keyof typeof SERVER_EVENT]

export const PHASE = {
  Idle: 'idle',
  Connecting: 'connecting',
  Listening: 'listening',
  Transcribing: 'transcribing',
  Analyzing: 'analyzing',
  Error: 'error',
} as const

export type ConversationPhase = (typeof PHASE)[keyof typeof PHASE]

export const PIPELINE_STEP = {
  Connection: 'connection',
  Transport: 'transport',
  AudioCapture: 'audio_capture',
  VideoCapture: 'video_capture',
  AudioSetup: 'audio_setup',
  MediaSetup: 'media_setup',
  Conversation: 'conversation',
  SpeechDetection: 'speech_detection',
  Transcription: 'transcription',
  Vision: 'vision',
  ResponseDelivery: 'response_delivery',
} as const

export type PipelineStep = (typeof PIPELINE_STEP)[keyof typeof PIPELINE_STEP]

export const ERROR_CODE = {
  NoAudioTrack: 'no_audio_track',
  MediaRecorderInitFailed: 'media_recorder_init_failed',
  MediaRecorderStartFailed: 'media_recorder_start_failed',
  AudioChunkProcessingFailed: 'audio_chunk_processing_failed',
  AudioAnalysisInitFailed: 'audio_analysis_init_failed',
  InvalidSocketPayload: 'invalid_socket_payload',
  SocketError: 'socket_error',
  SocketClosed: 'socket_closed',
  MediaAccessFailed: 'media_access_failed',
} as const

export type FrontendErrorCode = (typeof ERROR_CODE)[keyof typeof ERROR_CODE]

export interface SessionReadyPayload {
  type: typeof SERVER_EVENT.SessionReady
  sessionId: string
  status: string
}

export interface StatusPayload {
  type: typeof SERVER_EVENT.Status
  phase: ConversationPhase
}

export interface UserMessagePayload {
  type: typeof SERVER_EVENT.UserMessage
  message: {
    id: string
    role: 'user'
    text: string
    createdAt: string
    metadata?: Record<string, unknown>
  }
}

export interface AssistantMessagePayload {
  type: typeof SERVER_EVENT.AssistantMessage
  message: {
    id: string
    role: 'assistant'
    text: string
    createdAt: string
    metadata?: Record<string, unknown>
  }
  metrics: {
    audioPreparationMs?: number
    transcriptionMs?: number
    frameRetrievalMs?: number
    visionMs?: number
    responseCompositionMs?: number
    responseDeliveryMs?: number
    totalMs?: number
  }
  memoryUsed?: boolean
}

export interface SpeechEndedPayload {
  type: typeof SERVER_EVENT.SpeechEnded
  reason: string
  metrics: {
    chunkCount?: number
    speechChunkCount?: number
    speechDurationS?: number | null
    turnDurationS?: number | null
    inactivityTimeoutS?: number
    minSpeechDurationS?: number
    maxTurnDurationS?: number
  }
}

export interface PipelineErrorPayload {
  type: typeof SERVER_EVENT.PipelineError
  code: string
  step: string
  message: string
  retryable: boolean
  sessionId?: string
  turnId?: string
}

export interface TurnMetricsPayload {
  type: typeof SERVER_EVENT.TurnMetrics
  sessionId: string
  turnId: string
  metrics: {
    audioPreparationMs?: number
    transcriptionMs?: number
    frameRetrievalMs?: number
    visionMs?: number
    responseCompositionMs?: number
    responseDeliveryMs?: number
    totalMs: number
  }
}

export type ServerPayload =
  | SessionReadyPayload
  | StatusPayload
  | UserMessagePayload
  | AssistantMessagePayload
  | SpeechEndedPayload
  | PipelineErrorPayload
  | TurnMetricsPayload
