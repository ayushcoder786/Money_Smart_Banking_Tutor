const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

function parseApiError(data, status) {
  if (data && typeof data.detail === "string") {
    return data.detail;
  }
  if (data && Array.isArray(data.detail) && data.detail.length > 0 && data.detail[0]?.msg) {
    return data.detail[0].msg.replace(/^Value error,\s*/i, "");
  }
  if (status === 401) return "Your session expired. Please sign in again.";
  if (status === 403) return "You do not have permission for this action.";
  return "Request failed. Please check your configuration and try again.";
}

async function apiJson(path, { method = "GET", token, body } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const resp = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    const err = new Error(parseApiError(data, resp.status));
    err.status = resp.status;
    throw err;
  }
  return data;
}

export function fetchHealthSummary() {
  return apiJson("/api/health");
}

export function askBankingTutor(token, { prompt, topic, language }) {
  return apiJson("/api/gemini/ai", {
    method: "POST",
    token,
    body: { prompt, topic, language },
  });
}

export async function streamBankingTutor(
  token,
  { prompt, topic, language },
  { onChunk, onDone }
) {
  const resp = await fetch(`${API_BASE}/api/gemini/stream/ai`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ prompt, topic, language }),
  });

  if (!resp.ok) {
    const data = await resp.json().catch(() => null);
    throw new Error(parseApiError(data, resp.status));
  }
  if (!resp.body) {
    throw new Error("Streaming is not supported in this browser response.");
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line.startsWith("data:")) continue;
      const jsonStr = line.slice(5).trim();
      if (!jsonStr) continue;
      const evt = JSON.parse(jsonStr);
      if (evt.type === "chunk" && evt.text) {
        onChunk?.(evt.text);
      } else if (evt.type === "done") {
        onDone?.(evt);
      } else if (evt.type === "error") {
        throw new Error(evt.detail || "Streaming interrupted.");
      }
    }
  }
}

export async function analyzeDocumentImage(
  token,
  { file, documentType, question, language, provider }
) {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", documentType);
  form.append("question", question || "");
  form.append("language", language);
  form.append("provider", provider);

  const resp = await fetch(`${API_BASE}/api/gemini/image`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    throw new Error(parseApiError(data, resp.status));
  }
  return data;
}

export async function askVoiceTutor(
  token,
  { audioBlob, filename = "voice-question.webm", topic, language }
) {
  const form = new FormData();
  form.append("audio", audioBlob, filename);
  form.append("topic", topic);
  form.append("language", language);

  const resp = await fetch(`${API_BASE}/api/gemini/voice`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    throw new Error(parseApiError(data, resp.status));
  }
  return data;
}

export function tokenizeText(token, text) {
  return apiJson("/api/gemini/tokenize", {
    method: "POST",
    token,
    body: { text },
  });
}

export function fetchTokenEconomics(token, scope = "me") {
  return apiJson(`/api/gemini/tokenEconomics?scope=${encodeURIComponent(scope)}`, {
    method: "GET",
    token,
  });
}

export async function uploadRagDocument(
  token,
  { file, documentType, title = "", scope = "private", visionProvider = "gemini" }
) {
  const form = new FormData();
  form.append("file", file);
  form.append("document_type", documentType);
  form.append("title", title);
  form.append("scope", scope);
  form.append("vision_provider", visionProvider);

  const resp = await fetch(`${API_BASE}/rag/documentupload`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    throw new Error(parseApiError(data, resp.status));
  }
  return data;
}

export function ingestRagDocuments(
  token,
  { documentId = null, chunkSize = 800, chunkOverlap = 150, reingest = false } = {}
) {
  const body = {
    chunk_size: Number(chunkSize),
    chunk_overlap: Number(chunkOverlap),
    reingest: Boolean(reingest),
  };
  if (documentId && documentId.trim()) {
    body.document_id = documentId.trim();
  }
  return apiJson("/rag/documentingestion", {
    method: "POST",
    token,
    body,
  });
}

export function queryRagTutor(
  token,
  { query, topic = "general", language = "en", documentIds = null, documentType = null, topK = 4 }
) {
  const body = {
    query,
    topic,
    language,
    top_k: Number(topK),
  };
  if (Array.isArray(documentIds) && documentIds.length > 0) {
    body.document_ids = documentIds;
  }
  if (documentType) {
    body.document_type = documentType;
  }
  return apiJson("/rag/rag", {
    method: "POST",
    token,
    body,
  });
}

export async function generateWithOllama(
  token,
  {
    prompt = "",
    topic = "general",
    documentType = "statement",
    language = "en",
    useRag = false,
    temperature = 0.3,
    file = null,
  }
) {
  const form = new FormData();
  form.append("prompt", prompt);
  form.append("topic", topic);
  form.append("document_type", documentType);
  form.append("language", language);
  form.append("use_rag", String(Boolean(useRag)));
  form.append("temperature", String(temperature));
  if (file) {
    form.append("file", file);
  }

  const resp = await fetch(`${API_BASE}/ollama/generate`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: form,
  });
  const data = await resp.json().catch(() => null);
  if (!resp.ok) {
    throw new Error(parseApiError(data, resp.status));
  }
  return data;
}
