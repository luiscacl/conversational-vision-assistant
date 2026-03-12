from enum import StrEnum


class ClientEventType(StrEnum):
    AUDIO_CHUNK = "audio_chunk"
    VIDEO_FRAME = "video_frame"
    END_UTTERANCE = "end_utterance"
    STOP = "stop"
    PING = "ping"


class ServerEventType(StrEnum):
    SESSION_READY = "session_ready"
    STATUS = "status"
    USER_MESSAGE = "user_message"
    ASSISTANT_MESSAGE = "assistant_message"
    PIPELINE_ERROR = "pipeline_error"
    SPEECH_ENDED = "speech_ended"
    TURN_METRICS = "turn_metrics"
    PONG = "pong"


class ConversationPhase(StrEnum):
    IDLE = "idle"
    CONNECTING = "connecting"
    LISTENING = "listening"
    TRANSCRIBING = "transcribing"
    ANALYZING = "analyzing"
    ERROR = "error"


class PipelineStep(StrEnum):
    CONNECTION = "connection"
    TRANSPORT = "transport"
    AUDIO_CAPTURE = "audio_capture"
    VIDEO_CAPTURE = "video_capture"
    CONVERSATION = "conversation"
    TRANSCRIPTION = "transcription"
    VISION = "vision"
    SPEECH_DETECTION = "speech_detection"
    FRAME_VALIDATION = "frame_validation"
    RESPONSE_COMPOSITION = "response_composition"
    RESPONSE_DELIVERY = "response_delivery"
    HEALTH = "health"


class ErrorCode(StrEnum):
    # transport
    INVALID_JSON = "invalid_json"
    UNSUPPORTED_EVENT = "unsupported_event"
    UNEXPECTED_SERVER_ERROR = "unexpected_server_error"

    # audio_capture
    MISSING_AUDIO_CHUNK = "missing_audio_chunk"
    MISSING_AUDIO_MIME_TYPE = "missing_audio_mime_type"
    INVALID_AUDIO_CHUNK = "invalid_audio_chunk"
    EMPTY_AUDIO_BUFFER = "empty_audio_buffer"

    # video_capture
    MISSING_FRAME = "missing_frame"
    MISSING_FRAME_MIME_TYPE = "missing_frame_mime_type"
    INVALID_FRAME = "invalid_frame"
    FRAME_MISSING = "frame_missing"

    # conversation
    TURN_IN_PROGRESS = "turn_in_progress"

    # transcription
    PROVIDER_UNCONFIGURED = "provider_unconfigured"
    TRANSCRIPTION_TIMEOUT = "transcription_timeout"
    TRANSCRIPTION_PROVIDER_ERROR = "transcription_provider_error"
    EMPTY_TRANSCRIPT = "empty_transcript"

    # speech_detection
    SPEECH_TOO_SHORT = "speech_too_short"
    TURN_TIMEOUT = "turn_timeout"

    # frame_validation
    INVALID_FRAME_FORMAT = "invalid_frame_format"

    # vision
    VISION_TIMEOUT = "vision_timeout"
    VISION_PROVIDER_ERROR = "vision_provider_error"
    EMPTY_RESPONSE = "empty_response"

    # response_composition
    RESPONSE_COMPOSITION_FAILED = "response_composition_failed"


class ComponentStatus(StrEnum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"
    UNCONFIGURED = "unconfigured"
    STUB = "stub"
