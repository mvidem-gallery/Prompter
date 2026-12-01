export type WidgetKey = "header" | "toolbar" | "transcript" | "chat" | "composer" | "logs";

export type WidgetScales = Record<WidgetKey, number>;

export interface LayoutRatios {
  transcript_ratio: number;
  composer_height: number;
  log_height: number;
}

export interface PromptProfile {
  id: string;
  name: string;
  description: string;
  interview_system_prompt: string;
  chat_system_prompt: string;
  is_builtin: boolean;
}

export interface AppConfig {
  transcription_mode: "local" | "gemini" | "openai" | "remote" | string;
  transcription_language: string;
  whisper_model_size: string;
  whisper_initial_prompt: string;
  remote_whisper_url: string;
  remote_whisper_model: string;
  remote_whisper_api_key: string;
  remote_ssh_enabled: boolean;
  remote_ssh_host: string;
  remote_ssh_port: number;
  remote_ssh_local_port: number;
  remote_ssh_remote_port: number;
  remote_ssh_dir?: string;
  remote_ssh_start_command?: string;
  gemini_transcriber_model: string;
  gemini_transcriber_prompt: string;
  gemini_api_key: string;
  openai_api_key: string;
  anthropic_api_key: string;
  responder_provider: "gemini" | "claude" | string;
  gemini_responder_models: string[];
  claude_responder_models: string[];
  active_responder_model: string | null;
  active_prompt_profile_id: string;
  prompt_profiles: PromptProfile[];
  interview_system_prompt: string;
  chat_system_prompt: string;
  include_transcript_context: boolean;
  max_chat_history: number;
  widget_scales: WidgetScales;
  layout_ratios: LayoutRatios;
  response_interval: number;
  auto_respond: boolean;
  max_context_phrases: number;
  max_phrases: number;
  phrase_timeout: number;
  max_phrase_seconds: number;
  record_timeout: number;
  energy_threshold: number;
  dynamic_energy_threshold: boolean;
  pause_threshold: number;
  non_speaking_duration: number;
  mic_enabled: boolean;
  mic_device_index: number | null;
  speaker_device_index: number | null;
  sessions_dir: string;
  /** UI color theme; added by the backend (Prompt 0003). Absent on older servers → "dark". */
  ui_theme?: "dark" | "light" | string;
}

export interface AudioDeviceInfo {
  index: number;
  name: string;
  sample_rate: number;
  channels: number;
  is_loopback: boolean;
  is_input: boolean;
  is_output: boolean;
}

export interface TranscriptEntry {
  speaker: string;
  text: string;
  timestamp: string;
  is_new_phrase?: boolean;
}

export interface ChatMessage {
  role: "user" | "assistant" | string;
  text: string;
  model_name: string;
  timestamp: string;
  ttft_seconds: number;
  elapsed_seconds: number;
  cancelled: boolean;
  message_id: string;
  /** True while a live interview hint is still streaming (not cancellable). */
  live?: boolean;
}

export interface ResponseEntry {
  text: string;
  model_name: string;
  timestamp: string;
  ttft_seconds: number;
  elapsed_seconds: number;
}

export interface LogEntry {
  seq: number;
  level: string;
  source: string;
  message: string;
  timestamp: string;
  formatted: string;
}

export interface StatusInfo {
  component?: string;
  text: string;
  kind: "info" | "ok" | "warn" | "error" | string;
}

export interface ContextFileMeta {
  id: string;
  name: string;
  mime_type: string;
  size_bytes: number;
  enabled: boolean;
}

export interface RemoteWhisperTestRequest {
  remote_whisper_url?: string;
  remote_whisper_model?: string;
  remote_whisper_api_key?: string;
  remote_ssh_enabled?: boolean;
  remote_ssh_host?: string;
  remote_ssh_port?: number;
  remote_ssh_local_port?: number;
  remote_ssh_remote_port?: number;
  remote_ssh_dir?: string;
  remote_ssh_start_command?: string;
}

export interface RemoteWhisperTestResult {
  ok: boolean;
  latency_ms: number | null;
  model?: string | null;
  device?: string | null;
  gpu_name?: string | null;
  model_dir?: string | null;
  error?: string | null;
}

export interface AppStateResponse {
  session_id: string;
  recording: boolean;
  pipeline_ready: boolean;
  chat_streaming: boolean;
  active_chat_message_id?: string | null;
  config: AppConfig;
  available_gemini_models: string[];
  available_claude_models?: string[];
  available_gemini_transcriber_models: string[];
  statuses?: Record<string, StatusInfo>;
  transcripts: TranscriptEntry[];
  responses?: ResponseEntry[];
  chat_messages: ChatMessage[];
  context_files?: ContextFileMeta[];
  logs?: LogEntry[];
  audio_devices?: {
    inputs: AudioDeviceInfo[];
    loopbacks: AudioDeviceInfo[];
  };
}

export interface WsEventFrame {
  topic: "transcript" | "response" | "chat" | "status" | "log" | "session" | string;
  payload: Record<string, unknown>;
  timestamp?: string;
  seq?: number;
}

export const DEFAULT_WIDGET_SCALES: WidgetScales = {
  header: 1.0,
  toolbar: 1.0,
  transcript: 1.0,
  chat: 1.0,
  composer: 1.0,
  logs: 1.0,
};

export const DEFAULT_LAYOUT_RATIOS: LayoutRatios = {
  transcript_ratio: 0.38,
  composer_height: 120,
  log_height: 150,
};

export const AVAILABLE_GEMINI_MODELS = [
  "gemini-2.5-pro",
  "gemini-2.5-flash",
  "gemini-2.5-flash-lite",
  "gemini-2.0-flash",
  "gemini-2.0-flash-lite",
  "gemini-3.1-flash-lite",
  "gemini-3.5-flash-lite",
  "gemini-3.8-flash",
  "gemini-4-hydrogen",
];

export const AVAILABLE_CLAUDE_MODELS = [
  "claude-sonnet-4-5",
  "claude-opus-4-1",
  "claude-haiku-4-5",
];
