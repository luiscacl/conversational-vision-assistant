import { useEffect, useRef, useState, useCallback } from 'react'
import type {
  AssistantMetrics,
  ChatMessage,
  MediaDeviceStatus,
  PipelineErrorPayload,
  TimelineEvent,
} from '../types'
import {
  normalizeAssistantMessage,
  normalizePipelineError,
  normalizeSessionReady,
  normalizeStatus,
} from '../adapters/wsMessageNormalizer'
import {
  CLIENT_EVENT,
  ERROR_CODE,
  PHASE,
  PIPELINE_STEP,
  SERVER_EVENT,
  type ConversationPhase,
} from '../protocol/socket-protocol'

const DEFAULT_API_BASE =
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

const DEFAULT_WS_BASE =
  import.meta.env.VITE_WS_BASE_URL ??
  `${DEFAULT_API_BASE.replace(/^http/, 'ws')}/ws`

const SNAPSHOT_INTERVAL_MS = 1000
const NEXT_TURN_DELAY_MS = 150
const SPEECH_THRESHOLD = 0.03
const SNAPSHOT_WIDTH = 960
const RECORDER_TIMESLICE_MS = 250

type SocketPayload = Record<string, unknown>

function getSupportedAudioMimeType(): string {
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
  ]

  for (const candidate of candidates) {
    if (MediaRecorder.isTypeSupported(candidate)) {
      return candidate
    }
  }

  return ''
}

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()

    reader.onloadend = () => {
      const result = reader.result
      if (typeof result !== 'string') {
        reject(new Error('Unable to read audio chunk.'))
        return
      }

      const [, base64 = ''] = result.split(',')
      resolve(base64)
    }

    reader.onerror = () => {
      reject(reader.error ?? new Error('Unable to read audio chunk.'))
    }

    reader.readAsDataURL(blob)
  })
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

export function useConversation() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [phase, setPhase] = useState<ConversationPhase>(PHASE.Idle)
  const [connected, setConnected] = useState(false)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [lastError, setLastError] = useState<PipelineErrorPayload | null>(null)
  const [metrics, setMetrics] = useState<AssistantMetrics | null>(null)
  const [events, setEvents] = useState<TimelineEvent[]>([])
  const [errorHistory, setErrorHistory] = useState<PipelineErrorPayload[]>([])
  const [turnCount, setTurnCount] = useState(0)
  const [failedTurnCount, setFailedTurnCount] = useState(0)
  const [sessionStartedAt, setSessionStartedAt] = useState<string | null>(null)
  const [audioLevel, setAudioLevel] = useState(0)
  const [memoryUsedLastTurn, setMemoryUsedLastTurn] = useState<boolean | null>(null)

  const videoRef = useRef<HTMLVideoElement | null>(null)

  const socketRef = useRef<WebSocket | null>(null)
  const mediaStreamRef = useRef<MediaStream | null>(null)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const audioContextRef = useRef<AudioContext | null>(null)
  const analyserRef = useRef<AnalyserNode | null>(null)
  const sourceNodeRef = useRef<MediaStreamAudioSourceNode | null>(null)
  const rmsBufferRef = useRef<Uint8Array<ArrayBuffer> | null>(null)

  const snapshotIntervalRef = useRef<number | null>(null)
  const nextTurnTimeoutRef = useRef<number | null>(null)

  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  const chunkQueueRef = useRef<Promise<void>>(Promise.resolve())
  const manualStopRef = useRef(false)
  const sessionActiveRef = useRef(false)
  const phaseRef = useRef<ConversationPhase>(PHASE.Idle)
  const audioMimeTypeRef = useRef('')
  const pendingFinalizationRef = useRef(false)

  useEffect(() => {
    phaseRef.current = phase
  }, [phase])

  useEffect(() => {
    return () => {
      void stopConversation()
    }
  }, [])

  useEffect(() => {
    if (phase !== PHASE.Listening) {
      setAudioLevel(0)
      return
    }

    let rafId: number
    let last = 0
    const intervalMs = 80

    const update = (now: number) => {
      rafId = requestAnimationFrame(update)
      if (now - last >= intervalMs) {
        last = now
        setAudioLevel(readAudioLevelForVisualization())
      }
    }

    rafId = requestAnimationFrame(update)
    return () => cancelAnimationFrame(rafId)
  }, [phase])

  const isActive = phase !== PHASE.Idle

  const mediaStatus: MediaDeviceStatus = (() => {
    if (!isActive) return { camera: 'inactive' as const, microphone: 'inactive' as const }
    const stream = mediaStreamRef.current
    if (!stream) return { camera: 'inactive' as const, microphone: 'inactive' as const }
    const videoTracks = stream.getVideoTracks()
    const audioTracks = stream.getAudioTracks()
    return {
      camera: videoTracks.length > 0 && videoTracks[0].readyState === 'live' ? 'active' : 'error',
      microphone: audioTracks.length > 0 && audioTracks[0].readyState === 'live' ? 'active' : 'error',
    }
  })()

  const MAX_EVENTS = 50
  const MAX_ERRORS = 10

  const addEvent = useCallback((event: string, level: TimelineEvent['level'], step?: string, detail?: string) => {
    const entry: TimelineEvent = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      timestamp: new Date().toISOString(),
      event,
      step,
      detail,
      level,
    }
    setEvents((prev) => [...prev.slice(-(MAX_EVENTS - 1)), entry])
  }, [])

  function pushError(error: PipelineErrorPayload) {
    setLastError(error)
    setErrorHistory((prev) => [error, ...prev].slice(0, MAX_ERRORS))
  }

  function setPipelineError(error: PipelineErrorPayload, nextPhase: ConversationPhase = PHASE.Error) {
    pushError(error)
    setPhase(nextPhase)
    addEvent('pipeline_error', 'error', error.step, `${error.code}: ${error.message}`)
  }

  function clearNextTurnTimeout() {
    if (nextTurnTimeoutRef.current !== null) {
      window.clearTimeout(nextTurnTimeoutRef.current)
      nextTurnTimeoutRef.current = null
    }
  }

  function clearSnapshotInterval() {
    if (snapshotIntervalRef.current !== null) {
      window.clearInterval(snapshotIntervalRef.current)
      snapshotIntervalRef.current = null
    }
  }

  function disconnectAnalyser() {
    sourceNodeRef.current?.disconnect()
    analyserRef.current?.disconnect()

    sourceNodeRef.current = null
    analyserRef.current = null
    rmsBufferRef.current = null
  }

  function sendSocketEvent(payload: Record<string, unknown>) {
    const socket = socketRef.current
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      return
    }

    socket.send(JSON.stringify(payload))
  }

  function getCanvas(): HTMLCanvasElement {
    if (!canvasRef.current) {
      canvasRef.current = document.createElement('canvas')
    }
    return canvasRef.current
  }

  function captureCurrentVideoFrame():
    | { base64: string; mimeType: 'image/jpeg' }
    | null {
    const video = videoRef.current
    if (!video || video.videoWidth === 0 || video.videoHeight === 0) {
      return null
    }

    const targetWidth = Math.min(video.videoWidth, SNAPSHOT_WIDTH)
    const targetHeight = Math.round((video.videoHeight / video.videoWidth) * targetWidth)

    const canvas = getCanvas()
    canvas.width = targetWidth
    canvas.height = targetHeight

    const context = canvas.getContext('2d')
    if (!context) {
      return null
    }

    context.drawImage(video, 0, 0, targetWidth, targetHeight)

    const dataUrl = canvas.toDataURL('image/jpeg', 0.8)
    const [, base64 = ''] = dataUrl.split(',')

    return { base64, mimeType: 'image/jpeg' }
  }

  function sendCurrentVideoFrame() {
    const frame = captureCurrentVideoFrame()
    if (!frame) {
      return
    }

    sendSocketEvent({
      type: CLIENT_EVENT.VideoFrame,
      data: frame.base64,
      mimeType: frame.mimeType,
    })
  }

  function startSnapshotLoop() {
    clearSnapshotInterval()

    snapshotIntervalRef.current = window.setInterval(() => {
      if (!sessionActiveRef.current) {
        return
      }

      sendCurrentVideoFrame()
    }, SNAPSHOT_INTERVAL_MS)
  }

  function scheduleNextTurn() {
    clearNextTurnTimeout()

    nextTurnTimeoutRef.current = window.setTimeout(() => {
      nextTurnTimeoutRef.current = null

      if (!sessionActiveRef.current) {
        return
      }

      if (mediaRecorderRef.current) {
        return
      }

      void beginTurnCapture()
    }, NEXT_TURN_DELAY_MS)
  }

  async function ensureAudioContext(): Promise<AudioContext> {
    const existingContext = audioContextRef.current
    if (existingContext) {
      if (existingContext.state === 'suspended') {
        await existingContext.resume()
      }
      return existingContext
    }

    const context = new AudioContext()
    audioContextRef.current = context

    if (context.state === 'suspended') {
      await context.resume()
    }

    return context
  }

  function sampleSpeechLevel(): boolean {
    const analyser = analyserRef.current
    if (!analyser) {
      return false
    }

    if (!rmsBufferRef.current || rmsBufferRef.current.length !== analyser.frequencyBinCount) {
      rmsBufferRef.current = new Uint8Array(new ArrayBuffer(analyser.frequencyBinCount))
    }

    const data = rmsBufferRef.current
    analyser.getByteTimeDomainData(data)

    let sum = 0
    for (let i = 0; i < data.length; i += 1) {
      const normalized = (data[i] - 128) / 128
      sum += normalized * normalized
    }

    const rms = Math.sqrt(sum / data.length)
    return rms > SPEECH_THRESHOLD
  }

  function readAudioLevelForVisualization(): number {
    const analyser = analyserRef.current
    if (!analyser) return 0

    if (!rmsBufferRef.current || rmsBufferRef.current.length !== analyser.frequencyBinCount) {
      rmsBufferRef.current = new Uint8Array(new ArrayBuffer(analyser.frequencyBinCount))
    }

    const data = rmsBufferRef.current
    analyser.getByteTimeDomainData(data)

    let sum = 0
    for (let i = 0; i < data.length; i += 1) {
      const normalized = (data[i] - 128) / 128
      sum += normalized * normalized
    }

    return Math.min(1, Math.sqrt(sum / data.length) * 4)
  }

  async function processAudioChunk(blob: Blob, mimeType: string, hasSpeech: boolean) {
    const base64 = await blobToBase64(blob)

    if (!sessionActiveRef.current) {
      return
    }

    sendSocketEvent({
      type: CLIENT_EVENT.AudioChunk,
      data: base64,
      mimeType,
      hasSpeech,
    })
  }

  async function beginTurnCapture() {
    const stream = mediaStreamRef.current
    const socket = socketRef.current

    if (!sessionActiveRef.current) return
    if (!stream) return
    if (!socket || socket.readyState !== WebSocket.OPEN) return
    if (mediaRecorderRef.current) return

    pendingFinalizationRef.current = false
    chunkQueueRef.current = Promise.resolve()

    const preferredMimeType = audioMimeTypeRef.current || getSupportedAudioMimeType()
    audioMimeTypeRef.current = preferredMimeType

    const audioTracks = stream.getAudioTracks()

    if (audioTracks.length === 0) {
      setPipelineError({
        step: PIPELINE_STEP.AudioSetup,
        code: ERROR_CODE.NoAudioTrack,
        message: 'No audio track is available for recording.',
        retryable: false,
      })
      return
    }

    const audioOnlyStream = new MediaStream(audioTracks)

    let recorder: MediaRecorder

    try {
      recorder = preferredMimeType
        ? new MediaRecorder(audioOnlyStream, { mimeType: preferredMimeType })
        : new MediaRecorder(audioOnlyStream)

    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : 'Unable to create MediaRecorder.'

      setPipelineError({
        step: PIPELINE_STEP.AudioSetup,
        code: ERROR_CODE.MediaRecorderInitFailed,
        message,
        retryable: false,
      })
      return
    }

    mediaRecorderRef.current = recorder

    recorder.ondataavailable = (event: BlobEvent) => {
      if (event.data.size === 0) {
        return
      }

      const chunkMimeType =
        recorder.mimeType || preferredMimeType || 'audio/webm'

      const hasSpeech = sampleSpeechLevel()

      chunkQueueRef.current = chunkQueueRef.current
        .then(() => processAudioChunk(event.data, chunkMimeType, hasSpeech))
        .catch((error: unknown) => {
          const message =
            error instanceof Error
              ? error.message
              : 'Unable to process audio chunk.'

          setPipelineError({
            step: PIPELINE_STEP.AudioSetup,
            code: ERROR_CODE.AudioChunkProcessingFailed,
            message,
            retryable: false,
          })
        })
    }

    recorder.onstop = () => {
      mediaRecorderRef.current = null

      void (async () => {
        await chunkQueueRef.current

        if (!sessionActiveRef.current) {
          return
        }

        if (!pendingFinalizationRef.current) {
          return
        }

        pendingFinalizationRef.current = false
        sendCurrentVideoFrame()
        sendSocketEvent({ type: CLIENT_EVENT.EndUtterance })
      })()
    }

    try {
      recorder.start(RECORDER_TIMESLICE_MS)

    } catch (error) {
      mediaRecorderRef.current = null

      const message =
        error instanceof Error
          ? error.message
          : 'Unable to start MediaRecorder.'

      setPipelineError({
        step: PIPELINE_STEP.AudioSetup,
        code: ERROR_CODE.MediaRecorderStartFailed,
        message,
        retryable: false,
      })

      return
    }

    setPhase(PHASE.Listening)

    try {
      const audioContext = await ensureAudioContext()

      if (!sessionActiveRef.current) {
        if (recorder.state !== 'inactive') {
          recorder.stop()
        }
        return
      }

      const sourceNode = audioContext.createMediaStreamSource(audioOnlyStream)
      const analyser = audioContext.createAnalyser()
      analyser.fftSize = 2048

      sourceNode.connect(analyser)

      sourceNodeRef.current = sourceNode
      analyserRef.current = analyser

    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : 'Unable to initialize audio analysis.'

      setPipelineError({
        step: PIPELINE_STEP.AudioSetup,
        code: ERROR_CODE.AudioAnalysisInitFailed,
        message,
        retryable: false,
      })

      if (recorder.state !== 'inactive') {
        recorder.stop()
      }
    }
  }

  function handleSpeechEnded() {
    const recorder = mediaRecorderRef.current
    if (!recorder) {
      return
    }

    if (phaseRef.current !== PHASE.Listening) {
      return
    }

    pendingFinalizationRef.current = true
    setPhase(PHASE.Transcribing)
    disconnectAnalyser()

    if (recorder.state !== 'inactive') {
      recorder.stop()
    }
  }

  function handleSocketMessage(payload: SocketPayload) {
    const type = payload.type

    if (type === SERVER_EVENT.SessionReady) {
      const nextSessionId = normalizeSessionReady(payload)
      setSessionId(nextSessionId)
      addEvent('session_started', 'success', PIPELINE_STEP.Connection, `Session ${nextSessionId ?? 'unknown'}`)
      sendCurrentVideoFrame()
      startSnapshotLoop()
      void beginTurnCapture()
      return
    }

    if (type === SERVER_EVENT.Status) {
      const phaseVal = normalizeStatus(payload)
      if (phaseVal) setPhase(phaseVal as ConversationPhase)
      return
    }

    if (type === SERVER_EVENT.SpeechEnded) {
      addEvent('speech_ended', 'info', PIPELINE_STEP.SpeechDetection, typeof payload.reason === 'string' ? payload.reason : undefined)
      handleSpeechEnded()
      return
    }

    if (type === SERVER_EVENT.UserMessage) {
      if (isObject(payload.message)) {
        setMessages((current) => [...current, payload.message as ChatMessage])
        addEvent('transcription_completed', 'success', PIPELINE_STEP.Transcription)
      }
      return
    }

    if (type === SERVER_EVENT.AssistantMessage) {
      const { message, metrics, memoryUsed } = normalizeAssistantMessage(payload)
      if (message) setMessages((current) => [...current, message as unknown as ChatMessage])
      setMetrics(metrics)
      setMemoryUsedLastTurn(memoryUsed)

      setTurnCount((c) => c + 1)
      setLastError(null)
      addEvent('assistant_response_sent', 'success', PIPELINE_STEP.ResponseDelivery)
      scheduleNextTurn()
      return
    }

    if (type === SERVER_EVENT.PipelineError) {
      setFailedTurnCount((c) => c + 1)
      setPipelineError(normalizePipelineError(payload))
      scheduleNextTurn()
    }
  }

  async function startConversation() {
    if (sessionActiveRef.current) {
      return
    }

    manualStopRef.current = false
    sessionActiveRef.current = true

    setMessages([])
    setMetrics(null)
    setLastError(null)
    setSessionId(null)
    setPhase(PHASE.Connecting)
    setEvents([])
    setErrorHistory([])
    setTurnCount(0)
    setFailedTurnCount(0)
    setSessionStartedAt(new Date().toISOString())
    setMemoryUsedLastTurn(null)

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: true,
      })

      if (!sessionActiveRef.current) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }

      mediaStreamRef.current = stream

      if (videoRef.current) {
        videoRef.current.srcObject = stream
        await videoRef.current.play()
      }

      const socket = new WebSocket(DEFAULT_WS_BASE)
      socketRef.current = socket

      socket.onopen = () => {
        if (!sessionActiveRef.current) {
          socket.close()
          return
        }

        setConnected(true)
        addEvent('websocket_connected', 'success', PIPELINE_STEP.Connection)
      }

      socket.onmessage = (event: MessageEvent<string>) => {
        let payload: unknown

        try {
          payload = JSON.parse(event.data)
        } catch {
          setPipelineError({
            step: PIPELINE_STEP.Transport,
            code: ERROR_CODE.InvalidSocketPayload,
            message: 'Received invalid JSON from the WebSocket server.',
            retryable: false,
          })
          return
        }

        if (!isObject(payload)) {
          setPipelineError({
            step: PIPELINE_STEP.Transport,
            code: ERROR_CODE.InvalidSocketPayload,
            message: 'Received an invalid WebSocket payload.',
            retryable: false,
          })
          return
        }

        handleSocketMessage(payload)
      }

      socket.onerror = () => {
        setPipelineError({
          step: PIPELINE_STEP.Transport,
          code: ERROR_CODE.SocketError,
          message: 'The WebSocket connection encountered an error.',
          retryable: true,
        })
      }

      socket.onclose = () => {
        setConnected(false)
        socketRef.current = null
        addEvent('websocket_disconnected', 'warning', PIPELINE_STEP.Connection)

        if (!sessionActiveRef.current) {
          return
        }

        sessionActiveRef.current = false
        clearSnapshotInterval()
        disconnectAnalyser()
        clearNextTurnTimeout()

        const recorder = mediaRecorderRef.current
        mediaRecorderRef.current = null
        if (recorder && recorder.state !== 'inactive') {
          recorder.stop()
        }

        const ctx = audioContextRef.current
        audioContextRef.current = null
        if (ctx) {
          ctx.close().catch(() => {})
        }

        mediaStreamRef.current?.getTracks().forEach((t) => t.stop())
        mediaStreamRef.current = null

        if (videoRef.current) {
          videoRef.current.srcObject = null
        }

        if (!manualStopRef.current) {
          setPipelineError({
            step: PIPELINE_STEP.Transport,
            code: ERROR_CODE.SocketClosed,
            message: 'The WebSocket connection was closed.',
            retryable: true,
          })
        }
      }

    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : 'Unable to start camera or microphone.'

      setPipelineError({
        step: PIPELINE_STEP.MediaSetup,
        code: ERROR_CODE.MediaAccessFailed,
        message,
        retryable: false,
      })

      sessionActiveRef.current = false
      await stopConversation({ resetPhase: false })
    }
  }

  async function stopConversation(options: { resetPhase?: boolean } = {}) {
    addEvent('session_stopped', 'info', PIPELINE_STEP.Connection)
    manualStopRef.current = true
    sessionActiveRef.current = false
    pendingFinalizationRef.current = false

    clearNextTurnTimeout()
    clearSnapshotInterval()
    disconnectAnalyser()

    const recorder = mediaRecorderRef.current
    mediaRecorderRef.current = null

    if (recorder && recorder.state !== 'inactive') {
      recorder.stop()
    }

    const audioContext = audioContextRef.current
    audioContextRef.current = null

    if (audioContext) {
      try {
        await audioContext.close()
      } catch {
        // AudioContext may already be closed
      }
    }

    mediaStreamRef.current?.getTracks().forEach((track) => track.stop())
    mediaStreamRef.current = null

    if (videoRef.current) {
      videoRef.current.srcObject = null
    }

    const socket = socketRef.current
    socketRef.current = null

    if (socket) {
      try {
        if (socket.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({ type: CLIENT_EVENT.Stop }))
        }
      } catch {
        // Socket may already be closing
      }

      try {
        socket.close()
      } catch {
        // Socket may already be closed
      }
    }

    canvasRef.current = null

    setConnected(false)
    setSessionId(null)

    if (options.resetPhase ?? true) {
      setPhase(PHASE.Idle)
    }
  }

  return {
    connected,
    isActive,
    lastError,
    messages,
    metrics,
    phase,
    sessionId,
    startConversation,
    stopConversation,
    videoRef,
    events,
    errorHistory,
    turnCount,
    failedTurnCount,
    mediaStatus,
    sessionStartedAt,
    audioLevel,
    memoryUsedLastTurn,
  }
}
