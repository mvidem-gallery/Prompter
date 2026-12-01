import type {
  AppConfig,
  AppStateResponse,
  ContextFileMeta,
  RemoteWhisperTestResult,
} from "../types/api";
import { authFetch } from "./auth";

async function parseErrorDetail(response: Response): Promise<string> {
  let detail = `${response.status} ${response.statusText}`;
  try {
    const body = (await response.json()) as { detail?: string; message?: string };
    detail = body.detail || body.message || detail;
  } catch {
    // keep HTTP status text
  }
  return detail;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await authFetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    throw new Error(await parseErrorDetail(response));
  }

  return (await response.json()) as T;
}

export const apiClient = {
  health(): Promise<{ status: string }> {
    return requestJson<{ status: string }>("/api/health");
  },

  getState(): Promise<AppStateResponse> {
    return requestJson<AppStateResponse>("/api/state");
  },

  updateConfig(patch: Partial<AppConfig>): Promise<{ config: AppConfig } | AppConfig> {
    return requestJson<{ config: AppConfig } | AppConfig>("/api/config", {
      method: "PUT",
      body: JSON.stringify(patch),
    });
  },

  startRecording(): Promise<{ recording: boolean }> {
    return requestJson<{ recording: boolean }>("/api/recording/start", {
      method: "POST",
    });
  },

  stopRecording(): Promise<{ recording: boolean }> {
    return requestJson<{ recording: boolean }>("/api/recording/stop", {
      method: "POST",
    });
  },

  sendChat(
    message: string,
    includeTranscriptContext?: boolean
  ): Promise<{ ok?: boolean; user_message_id?: string; assistant_message_id?: string }> {
    return requestJson<{ ok?: boolean; user_message_id?: string; assistant_message_id?: string }>(
      "/api/chat/send",
      {
        method: "POST",
        body: JSON.stringify({
          message,
          ...(includeTranscriptContext !== undefined
            ? { include_transcript_context: includeTranscriptContext }
            : {}),
        }),
      }
    );
  },

  cancelChat(): Promise<{ cancelled?: boolean; ok?: boolean }> {
    return requestJson<{ cancelled?: boolean; ok?: boolean }>("/api/chat/cancel", {
      method: "POST",
    });
  },

  regenerateChat(): Promise<{ ok?: boolean; message_id?: string }> {
    return requestJson<{ ok?: boolean; message_id?: string }>("/api/chat/regenerate", {
      method: "POST",
    });
  },

  clearChat(): Promise<{ ok?: boolean }> {
    return requestJson<{ ok?: boolean }>("/api/chat/clear", {
      method: "POST",
    });
  },

  clearTranscript(): Promise<{ ok?: boolean }> {
    return requestJson<{ ok?: boolean }>("/api/transcript/clear", {
      method: "POST",
    });
  },

  clearSession(): Promise<{ ok?: boolean }> {
    return requestJson<{ ok?: boolean }>("/api/session/clear", {
      method: "POST",
    });
  },

  async uploadContextFiles(
    files: File[]
  ): Promise<{ ok?: boolean; context_files?: ContextFileMeta[] }> {
    const formData = new FormData();
    for (const file of files) {
      formData.append("files", file);
    }
    const response = await authFetch("/api/context/files", {
      method: "POST",
      body: formData,
    });
    if (!response.ok) {
      throw new Error(await parseErrorDetail(response));
    }
    return (await response.json()) as { ok?: boolean; context_files?: ContextFileMeta[] };
  },

  toggleContextFile(
    id: string,
    enabled: boolean
  ): Promise<{ ok?: boolean; file?: ContextFileMeta; context_files?: ContextFileMeta[] }> {
    return requestJson<{
      ok?: boolean;
      file?: ContextFileMeta;
      context_files?: ContextFileMeta[];
    }>(`/api/context/files/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ enabled }),
    });
  },

  removeContextFile(
    id: string
  ): Promise<{ ok?: boolean; context_files?: ContextFileMeta[] }> {
    return requestJson<{ ok?: boolean; context_files?: ContextFileMeta[] }>(
      `/api/context/files/${encodeURIComponent(id)}`,
      {
        method: "DELETE",
      }
    );
  },

  clearContextFiles(): Promise<{ ok?: boolean; context_files?: ContextFileMeta[] }> {
    return requestJson<{ ok?: boolean; context_files?: ContextFileMeta[] }>(
      "/api/context/files",
      {
        method: "DELETE",
      }
    );
  },

  testRemoteTranscriber(
    payload?: Partial<AppConfig>
  ): Promise<RemoteWhisperTestResult> {
    return requestJson<RemoteWhisperTestResult>("/api/transcriber/test-remote", {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    });
  },

  async exportSession(format: "md" | "json"): Promise<{ content: string; filename: string }> {
    const response = await authFetch(`/api/session/export?format=${format}`);
    if (!response.ok) {
      throw new Error(`Export failed: ${response.status} ${response.statusText}`);
    }
    const contentType = response.headers.get("content-type") || "";
    const content = contentType.includes("application/json")
      ? JSON.stringify(await response.json(), null, 2)
      : await response.text();
    const stamp = new Date().toISOString().replace(/[:.]/g, "-").slice(0, 19);
    return {
      content,
      filename: `prompter-session-${stamp}.${format}`,
    };
  },
};
