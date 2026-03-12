import { useEffect, useRef, useState } from 'react'
import { PanelRightOpen, PanelRightClose, Play } from 'lucide-react'
import { ChatThread } from './components/ChatThread'
import { VideoPanel } from './components/VideoPanel'
import { TTSIndicator } from './components/TTSIndicator'
import { OperationsPanel } from './components/operations/OperationsPanel'
import { useConversation } from './hooks/useConversation'
import { useHealthCheck } from './hooks/useHealthCheck'
import { usePipelineTracker } from './hooks/usePipelineTracker'
import { useTTS } from './hooks/useTTS'

function App() {
  const {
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
  } = useConversation()

  const { healthData, lastCheckedAt } = useHealthCheck(isActive)
  const pipelineSteps = usePipelineTracker(phase, events, metrics)
  const tts = useTTS(isActive)

  const lastSpokenIdRef = useRef<string | null>(null)

  const lastAssistantMessage = messages.filter((m) => m.role === 'assistant').pop()
  const canPlayLast = Boolean(lastAssistantMessage?.text?.trim())

  const handleStartConversation = () => {
    tts.unblock()
    void startConversation()
  }

  const handlePlayLastResponse = () => {
    if (lastAssistantMessage?.text?.trim()) {
      tts.speak(lastAssistantMessage.text)
    }
  }

  useEffect(() => {
    if (!tts.enabled || !isActive) return
    const last = messages[messages.length - 1]
    if (last?.role === 'assistant' && last.id !== lastSpokenIdRef.current) {
      lastSpokenIdRef.current = last.id
      tts.speak(last.text)
    }
  }, [messages, tts.enabled, isActive, tts.speak])

  const [sidebarOpen, setSidebarOpen] = useState(true)

  return (
    <div className={`app-shell ${sidebarOpen ? 'sidebar-open' : ''}`}>
      <header className="header-bar">
        <div className="header-left">
          <span className="header-title">Conversational Vision Assistant</span>
        </div>
        <div className="header-right">
          <div className="header-tts-group" title="TTS: toggle on/off. Play: replay last response.">
            <TTSIndicator
              status={tts.status}
              enabled={tts.enabled}
              onToggle={() => tts.setEnabled(!tts.enabled)}
            />
            <button
              type="button"
              className="button button-icon"
              onClick={handlePlayLastResponse}
              disabled={!canPlayLast || tts.status === 'speaking'}
              title="Play last response"
              aria-label="Play last response"
            >
              <Play size={18} />
            </button>
          </div>
          <button
            className="button button-primary"
            onClick={handleStartConversation}
            disabled={isActive}
          >
            Start Conversation
          </button>
          <button
            className="button button-secondary"
            onClick={() => void stopConversation()}
            disabled={!isActive}
          >
            Stop
          </button>
          <button
            className="button button-icon"
            onClick={() => setSidebarOpen((v) => !v)}
            title={sidebarOpen ? 'Close operations panel' : 'Open operations panel'}
            type="button"
          >
            {sidebarOpen ? <PanelRightClose size={18} /> : <PanelRightOpen size={18} />}
          </button>
        </div>
      </header>

      <div className="main-area">
        <section className="content-columns">
          <VideoPanel videoRef={videoRef} isActive={isActive} phase={phase} sessionId={sessionId} audioLevel={audioLevel}/>
          <ChatThread messages={messages} lastError={lastError} />
        </section>

        {sidebarOpen && (
          <OperationsPanel
            sessionId={sessionId}
            connected={connected}
            phase={phase}
            isActive={isActive}
            mediaStatus={mediaStatus}
            sessionStartedAt={sessionStartedAt}
            turnCount={turnCount}
            failedTurnCount={failedTurnCount}
            events={events}
            errorHistory={errorHistory}
            metrics={metrics}
            messages={messages}
            healthData={healthData}
            lastCheckedAt={lastCheckedAt}
            pipelineSteps={pipelineSteps}
            ttsStatus={tts.status}
            ttsEnabled={tts.enabled}
            memoryUsedLastTurn={memoryUsedLastTurn}
          />
        )}
      </div>
    </div>
  )
}

export default App
