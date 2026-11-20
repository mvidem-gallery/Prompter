import type { AppConfig, AppStateResponse } from "../types/api";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = (await response.json()) as { detail?: string; message?: string };
      detail = body.detail || body.message || detail;
    } catch {
      // keep HTTP status text
    }
    throw new Error(detail);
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

  clearSession(): Promise<{ ok?: boolean }> {
    return requestJson<{ ok?: boolean }>("/api/session/clear", {
      method: "POST",
    });
  },

  async exportSession(format: "md" | "json"): Promise<{ content: string; filename: string }> {
    const response = await fetch(`/api/session/export?format=${format}`);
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
