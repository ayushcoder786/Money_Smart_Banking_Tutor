import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  BarChart3,
  Calculator,
  Cpu,
  Database,
  FileImage,
  FileSearch,
  Landmark,
  Layers,
  LogOut,
  MessageSquareText,
  Mic,
  Network,
  Send,
  Shield,
  Square,
  Trash2,
  Upload,
  UserCheck,
  Volume2,
  VolumeX,
} from "lucide-react";
import {
  analyzeDocumentImage,
  askBankingTutor,
  askVoiceTutor,
  fetchHealthSummary,
  fetchTokenEconomics,
  fetchTransformerArchitecture,
  generateWithOllama,
  ingestRagDocuments,
  inspectTransformerPass,
  queryRagTutor,
  streamBankingTutor,
  tokenizeText,
  uploadRagDocument,
} from "../api/tutorApi";
import { LANGUAGE_OPTIONS as LANGUAGES, getSpeechLocale } from "../constants/languages";
import { useAuth } from "../context/AuthContext";

const TABS = [
  { id: "ask", label: "Ask Tutor", icon: MessageSquareText },
  { id: "image", label: "Document Image", icon: FileImage },
  { id: "voice", label: "Voice Tutor", icon: Mic },
  { id: "rag", label: "Document RAG", icon: FileSearch },
  { id: "ollama", label: "Local AI (Ollama)", icon: Cpu },
  { id: "transformer", label: "Transformer", icon: Network },
  { id: "tokenize", label: "Token Counter", icon: Calculator },
  { id: "economics", label: "Token Economics", icon: BarChart3 },
];

const TOPICS = [
  { value: "statements", label: "Bank Statements" },
  { value: "loans", label: "Loans & EMIs" },
  { value: "upi_safety", label: "UPI Safety" },
  { value: "general", label: "General Banking" },
];

const DOC_TYPES = [
  { value: "statement", label: "Bank Statement" },
  { value: "loan", label: "Loan / EMI Sheet" },
  { value: "upi", label: "UPI Screenshot / QR" },
  { value: "general", label: "Other Financial Doc" },
];

const SAMPLE_PROMPTS = [
  {
    topic: "statements",
    text: "What do 'NACH debit', 'IMPS', and 'AMB non-maintenance charge' mean on my bank statement?",
  },
  {
    topic: "loans",
    text: "Explain the difference between a 10% flat interest rate and a 10% reducing balance loan.",
  },
  {
    topic: "upi_safety",
    text: "Someone sent a UPI collect request saying I must enter my UPI PIN to receive cashback. Is this safe?",
  },
];

export default function TutorPage() {
  const { user, token, logout } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = searchParams.get("tab") || "ask";
  const initialTopic = searchParams.get("topic") || "statements";
  const initialPrompt = searchParams.get("q") || "";

  const [activeTab, setActiveTab] = useState(
    TABS.some((t) => t.id === initialTab) ? initialTab : "ask"
  );
  const [healthInfo, setHealthInfo] = useState(null);
  const [speaking, setSpeaking] = useState(false);

  // Ask / Stream state
  const [topic, setTopic] = useState(
    TOPICS.some((t) => t.value === initialTopic) ? initialTopic : "statements"
  );
  const [language, setLanguage] = useState(user?.preferred_language || "en");
  const [prompt, setPrompt] = useState(initialPrompt);
  const [useStream, setUseStream] = useState(true);
  const [askLoading, setAskLoading] = useState(false);
  const [askError, setAskError] = useState("");
  const [askAnswer, setAskAnswer] = useState("");
  const [askMeta, setAskMeta] = useState(null);

  // Document Image state
  const [docType, setDocType] = useState("statement");
  const [visionProvider, setVisionProvider] = useState("gemini");
  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState("");
  const [imageQuestion, setImageQuestion] = useState("");
  const [imageLoading, setImageLoading] = useState(false);
  const [imageError, setImageError] = useState("");
  const [imageResult, setImageResult] = useState(null);

  // Voice Tutor state
  const [voiceTopic, setVoiceTopic] = useState("upi_safety");
  const [recording, setRecording] = useState(false);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioFilename, setAudioFilename] = useState("voice-question.webm");
  const [audioUrl, setAudioUrl] = useState("");
  const [voiceLoading, setVoiceLoading] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  const [voiceResult, setVoiceResult] = useState(null);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const audioInputRef = useRef(null);

  // Tokenize state
  const [tokText, setTokText] = useState("");
  const [tokLoading, setTokLoading] = useState(false);
  const [tokError, setTokError] = useState("");
  const [tokResult, setTokResult] = useState(null);

  // Token Economics state
  const [econScope, setEconScope] = useState("me");
  const [econLoading, setEconLoading] = useState(false);
  const [econError, setEconError] = useState("");
  const [econData, setEconData] = useState(null);

  // Document RAG state
  const [ragFile, setRagFile] = useState(null);
  const [ragDocType, setRagDocType] = useState("statement");
  const [ragTitle, setRagTitle] = useState("");
  const [ragScope, setRagScope] = useState("private");
  const [ragVisionProvider, setRagVisionProvider] = useState("gemini");
  const [ragUploadLoading, setRagUploadLoading] = useState(false);
  const [ragUploadError, setRagUploadError] = useState("");
  const [ragUploadResult, setRagUploadResult] = useState(null);

  const [ragDocId, setRagDocId] = useState("");
  const [ragChunkSize, setRagChunkSize] = useState(800);
  const [ragChunkOverlap, setRagChunkOverlap] = useState(150);
  const [ragIngestLoading, setRagIngestLoading] = useState(false);
  const [ragIngestError, setRagIngestError] = useState("");
  const [ragIngestResult, setRagIngestResult] = useState(null);

  const [ragQuery, setRagQuery] = useState("");
  const [ragTopic, setRagTopic] = useState("statements");
  const [ragFilterDocOnly, setRagFilterDocOnly] = useState(false);
  const [ragQueryLoading, setRagQueryLoading] = useState(false);
  const [ragQueryError, setRagQueryError] = useState("");
  const [ragResult, setRagResult] = useState(null);

  // Local AI (Ollama) state
  const [ollamaPrompt, setOllamaPrompt] = useState("");
  const [ollamaTopic, setOllamaTopic] = useState("statements");
  const [ollamaDocType, setOllamaDocType] = useState("statement");
  const [ollamaUseRag, setOllamaUseRag] = useState(false);
  const [ollamaFile, setOllamaFile] = useState(null);
  const [ollamaPreview, setOllamaPreview] = useState("");
  const [ollamaLoading, setOllamaLoading] = useState(false);
  const [ollamaError, setOllamaError] = useState("");
  const [ollamaResult, setOllamaResult] = useState(null);

  // Transformer Architecture Lab state
  const [tfArch, setTfArch] = useState(null);
  const [tfText, setTfText] = useState(
    "02-Oct NACH debit charge INR 250 due to low balance"
  );
  const [tfDim, setTfDim] = useState(16);
  const [tfHeads, setTfHeads] = useState(4);
  const [tfCausal, setTfCausal] = useState(false);
  const [tfHeadIdx, setTfHeadIdx] = useState(0);
  const [tfLoading, setTfLoading] = useState(false);
  const [tfError, setTfError] = useState("");
  const [tfResult, setTfResult] = useState(null);

  const isAdmin = user?.role === "admin";

  useEffect(() => {
    if (user?.preferred_language) {
      setLanguage(user.preferred_language);
    }
  }, [user?.preferred_language]);

  useEffect(() => {
    fetchHealthSummary()
      .then(setHealthInfo)
      .catch(() => {});
    return () => {
      window.speechSynthesis?.cancel();
    };
  }, []);

  useEffect(() => {
    if (!imageFile) {
      setImagePreview("");
      return;
    }
    const url = URL.createObjectURL(imageFile);
    setImagePreview(url);
    return () => URL.revokeObjectURL(url);
  }, [imageFile]);

  useEffect(() => {
    if (!audioBlob) {
      setAudioUrl("");
      return;
    }
    const url = URL.createObjectURL(audioBlob);
    setAudioUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [audioBlob]);

  useEffect(() => {
    if (!ollamaFile) {
      setOllamaPreview("");
      return;
    }
    const url = URL.createObjectURL(ollamaFile);
    setOllamaPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [ollamaFile]);

  useEffect(() => {
    if (activeTab === "economics" && token) {
      loadEconomics(econScope);
    }
    if (activeTab === "transformer" && token && !tfArch) {
      fetchTransformerArchitecture(token)
        .then(setTfArch)
        .catch(() => {});
    }
  }, [activeTab, econScope, token, tfArch]);

  function selectTab(id) {
    setActiveTab(id);
    setSearchParams({ tab: id });
  }

  function toggleSpeak(text) {
    if (!window.speechSynthesis || !text) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = getSpeechLocale(language);
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utter);
  }

  async function handleAskSubmit(e) {
    e.preventDefault();
    if (!prompt.trim()) {
      setAskError("Please enter a banking question first.");
      return;
    }
    setAskError("");
    setAskAnswer("");
    setAskMeta(null);
    setAskLoading(true);
    try {
      if (useStream) {
        let accumulated = "";
        await streamBankingTutor(
          token,
          { prompt, topic, language },
          {
            onChunk: (chunk) => {
              accumulated += chunk;
              setAskAnswer(accumulated);
            },
            onDone: (doneEvt) => {
              setAskMeta({
                model: doneEvt.model,
                usage: doneEvt.usage,
                cost: doneEvt.estimated_cost_usd,
                streamed: true,
              });
            },
          }
        );
      } else {
        const res = await askBankingTutor(token, { prompt, topic, language });
        setAskAnswer(res.answer);
        setAskMeta({
          model: res.model,
          usage: res.usage,
          cost: res.estimated_cost_usd,
          streamed: false,
        });
      }
    } catch (err) {
      setAskError(err.message || "Could not generate an explanation.");
    } finally {
      setAskLoading(false);
    }
  }

  async function handleImageSubmit(e) {
    e.preventDefault();
    if (!imageFile) {
      setImageError("Please choose a statement, loan, or UPI image first.");
      return;
    }
    setImageError("");
    setImageResult(null);
    setImageLoading(true);
    try {
      const res = await analyzeDocumentImage(token, {
        file: imageFile,
        documentType: docType,
        question: imageQuestion,
        language,
        provider: visionProvider,
      });
      setImageResult(res);
    } catch (err) {
      setImageError(err.message || "Failed to analyze document image.");
    } finally {
      setImageLoading(false);
    }
  }

  async function startRecording() {
    setVoiceError("");
    if (!navigator.mediaDevices?.getUserMedia) {
      setVoiceError("Microphone recording is not supported in this browser. Upload an audio file instead.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      audioChunksRef.current = [];
      recorder.ondataavailable = (evt) => {
        if (evt.data.size > 0) audioChunksRef.current.push(evt.data);
      };
      recorder.onstop = () => {
        const mime = recorder.mimeType || "audio/webm";
        const blob = new Blob(audioChunksRef.current, { type: mime });
        setAudioBlob(blob);
        setAudioFilename("recorded-question.webm");
        stream.getTracks().forEach((t) => t.stop());
      };
      mediaRecorderRef.current = recorder;
      setAudioBlob(null);
      setVoiceResult(null);
      if (audioInputRef.current) {
        audioInputRef.current.value = "";
      }
      recorder.start();
      setRecording(true);
    } catch {
      setVoiceError("Microphone permission denied. Please allow mic access or upload an audio file.");
    }
  }

  function stopRecording() {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  }

  function clearAudio() {
    setAudioBlob(null);
    setAudioFilename("voice-question.webm");
    setVoiceError("");
    setVoiceResult(null);
    if (audioInputRef.current) {
      audioInputRef.current.value = "";
    }
  }

  async function handleVoiceSubmit(e) {
    e.preventDefault();
    if (!audioBlob) {
      setVoiceError("Please record your voice question or upload an audio file first.");
      return;
    }
    setVoiceError("");
    setVoiceResult(null);
    setVoiceLoading(true);
    try {
      const res = await askVoiceTutor(token, {
        audioBlob,
        filename: audioFilename,
        topic: voiceTopic,
        language,
      });
      setVoiceResult(res);
    } catch (err) {
      setVoiceError(err.message || "Failed to process voice question.");
    } finally {
      setVoiceLoading(false);
    }
  }

  async function handleTokenizeSubmit(e) {
    e.preventDefault();
    if (!tokText.trim()) {
      setTokError("Please paste banking text to count tokens.");
      return;
    }
    setTokError("");
    setTokLoading(true);
    try {
      const res = await tokenizeText(token, tokText);
      setTokResult(res);
    } catch (err) {
      setTokError(err.message || "Token count failed.");
    } finally {
      setTokLoading(false);
    }
  }

  async function loadEconomics(targetScope) {
    setEconLoading(true);
    setEconError("");
    try {
      const data = await fetchTokenEconomics(token, targetScope);
      setEconData(data);
    } catch (err) {
      setEconError(err.message || "Failed to fetch token economics.");
    } finally {
      setEconLoading(false);
    }
  }

  async function handleRagUpload(e) {
    e.preventDefault();
    if (!ragFile) {
      setRagUploadError("Please choose a PDF, TXT, CSV, JSON, or image banking document.");
      return;
    }
    setRagUploadError("");
    setRagUploadResult(null);
    setRagUploadLoading(true);
    try {
      const res = await uploadRagDocument(token, {
        file: ragFile,
        documentType: ragDocType,
        title: ragTitle,
        scope: isAdmin ? ragScope : "private",
        visionProvider: ragVisionProvider,
      });
      setRagUploadResult(res);
      setRagDocId(res.document_id);
    } catch (err) {
      setRagUploadError(err.message || "Document upload failed.");
    } finally {
      setRagUploadLoading(false);
    }
  }

  async function handleRagIngest(e) {
    e.preventDefault();
    setRagIngestError("");
    setRagIngestResult(null);
    setRagIngestLoading(true);
    try {
      const res = await ingestRagDocuments(token, {
        documentId: ragDocId || null,
        chunkSize: ragChunkSize,
        chunkOverlap: ragChunkOverlap,
        reingest: Boolean(ragDocId),
      });
      setRagIngestResult(res);
    } catch (err) {
      setRagIngestError(err.message || "Document ingestion failed.");
    } finally {
      setRagIngestLoading(false);
    }
  }

  async function handleRagQuerySubmit(e) {
    e.preventDefault();
    if (!ragQuery.trim()) {
      setRagQueryError("Please enter a banking question to query ingested documents.");
      return;
    }
    setRagQueryError("");
    setRagResult(null);
    setRagQueryLoading(true);
    try {
      const res = await queryRagTutor(token, {
        query: ragQuery,
        topic: ragTopic,
        language,
        documentIds: ragFilterDocOnly && ragDocId.trim() ? [ragDocId.trim()] : null,
        topK: 4,
      });
      setRagResult(res);
    } catch (err) {
      setRagQueryError(err.message || "RAG query failed.");
    } finally {
      setRagQueryLoading(false);
    }
  }

  async function handleOllamaSubmit(e) {
    e.preventDefault();
    if (!ollamaPrompt.trim() && !ollamaFile) {
      setOllamaError("Please enter a banking question or attach a statement, loan, or UPI image.");
      return;
    }
    setOllamaError("");
    setOllamaResult(null);
    setOllamaLoading(true);
    try {
      const res = await generateWithOllama(token, {
        prompt: ollamaPrompt,
        topic: ollamaTopic,
        documentType: ollamaDocType,
        language,
        useRag: ollamaUseRag,
        file: ollamaFile,
      });
      setOllamaResult(res);
    } catch (err) {
      setOllamaError(err.message || "Local Ollama generation failed.");
    } finally {
      setOllamaLoading(false);
    }
  }

  async function handleTransformerSubmit(e) {
    e.preventDefault();
    if (!tfText.trim()) {
      setTfError("Please enter a banking sentence to inspect.");
      return;
    }
    setTfError("");
    setTfLoading(true);
    try {
      const res = await inspectTransformerPass(token, {
        text: tfText,
        dModel: tfDim,
        numHeads: tfHeads,
        causalMask: tfCausal,
      });
      setTfResult(res);
      setTfHeadIdx(0);
    } catch (err) {
      setTfError(err.message || "Transformer inspection failed.");
    } finally {
      setTfLoading(false);
    }
  }

  const geminiMissing = healthInfo?.ai?.gemini?.configured === false;

  return (
    <div className="dashboard-shell">
      <header className="topbar">
        <div className="topbar-brand">
          <div className="brand-mark small" aria-hidden="true">
            <Landmark size={18} />
          </div>
          <div>
            <strong>Money-Smart Banking Tutor</strong>
            <span>Statements, Loans &amp; UPI Safety • Voice &amp; Document Images</span>
          </div>
        </div>

        <div className="topbar-actions">
          <span className={`role-pill ${isAdmin ? "role-admin" : "role-user"}`}>
            {isAdmin ? <Shield size={13} /> : <UserCheck size={13} />}
            <span>Role: {isAdmin ? "Admin" : "User"}</span>
          </span>
          <Link to="/dashboard" className="secondary-btn link-reset">
            <ArrowLeft size={15} />
            <span>Profile</span>
          </Link>
          {isAdmin && (
            <Link to="/admin" className="admin-nav-btn">
              <Shield size={15} />
              <span>Admin</span>
            </Link>
          )}
          <button type="button" className="secondary-btn" onClick={logout}>
            <LogOut size={16} />
            <span>Sign out</span>
          </button>
        </div>
      </header>

      <main className="dashboard-content">
        {geminiMissing && (
          <div className="alert alert-info" role="status">
            <AlertCircle size={18} />
            <span>
              <strong>Gemini API key needed for live Gemini calls:</strong>{" "}
              <code>gemini_apikey</code> in <code>backend/.env</code> is still a placeholder. Add
              your key to use Ask, Stream, Voice, and Gemini Vision—meanwhile{" "}
              <strong>Local AI (Ollama)</strong>, <strong>Token Counter</strong>, and{" "}
              <strong>Token Economics</strong> work without a cloud Gemini key.
            </span>
          </div>
        )}

        <nav className="tutor-tabs" role="tablist" aria-label="Banking Tutor Tools">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.id}
                className={`tutor-tab ${activeTab === tab.id ? "active" : ""}`}
                onClick={() => selectTab(tab.id)}
              >
                <Icon size={16} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </nav>

        {/* TAB 1: ASK / STREAM TUTOR */}
        {activeTab === "ask" && (
          <section className="info-card">
            <div className="tutor-section-head">
              <div>
                <h2>Ask Money-Smart Banking Tutor</h2>
                <p>
                  Clear explanations for bank statement charges, loan EMIs, and UPI safety
                  (backed by <code>/api/gemini/ai</code> &amp; <code>/api/gemini/stream/ai</code>).
                </p>
              </div>
              <div className="lang-select-inline">
                <label htmlFor="ask-language">Language</label>
                <select
                  id="ask-language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                >
                  {LANGUAGES.map((l) => (
                    <option key={l.value} value={l.value}>
                      {l.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="pill-row">
              {TOPICS.map((t) => (
                <button
                  key={t.value}
                  type="button"
                  className={`topic-pill ${topic === t.value ? "active" : ""}`}
                  onClick={() => setTopic(t.value)}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="starter-row">
              {SAMPLE_PROMPTS.map((sample) => (
                <button
                  key={sample.topic}
                  type="button"
                  className="starter-chip"
                  onClick={() => {
                    setTopic(sample.topic);
                    setPrompt(sample.text);
                  }}
                >
                  {sample.text}
                </button>
              ))}
            </div>

            {askError && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={18} />
                <span>{askError}</span>
              </div>
            )}

            <form className="tutor-form" onSubmit={handleAskSubmit}>
              <textarea
                rows={4}
                placeholder="Ask about a debit entry, loan processing fee, or suspicious UPI request..."
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                disabled={askLoading}
              />
              <div className="tutor-form-actions">
                <label className="stream-toggle">
                  <input
                    type="checkbox"
                    checked={useStream}
                    onChange={(e) => setUseStream(e.target.checked)}
                  />
                  <span>Stream response live (SSE)</span>
                </label>

                <button type="submit" className="primary-btn compact-btn" disabled={askLoading}>
                  <Send size={15} />
                  <span>{askLoading ? "Explaining..." : "Explain Clearly"}</span>
                </button>
              </div>
            </form>

            {askAnswer && (
              <div className="answer-box">
                <div className="answer-toolbar">
                  <strong>Tutor Explanation</strong>
                  <button
                    type="button"
                    className="outline-btn"
                    onClick={() => toggleSpeak(askAnswer)}
                  >
                    {speaking ? <VolumeX size={15} /> : <Volume2 size={15} />}
                    <span>{speaking ? "Stop Voice" : "Listen Aloud"}</span>
                  </button>
                </div>
                <div className="answer-text">{askAnswer}</div>
                {askMeta && (
                  <div className="usage-footer mono">
                    Model: {askMeta.model} • {askMeta.streamed ? "Streamed" : "Standard"} •{" "}
                    {askMeta.usage?.total_tokens ?? 0} tokens • $
                    {Number(askMeta.cost ?? 0).toFixed(6)}
                  </div>
                )}
              </div>
            )}
          </section>
        )}

        {/* TAB 2: DOCUMENT IMAGE ANALYZER */}
        {activeTab === "image" && (
          <section className="info-card">
            <div className="tutor-section-head">
              <div>
                <h2>Document Image Explainer</h2>
                <p>
                  Upload a bank statement photo, loan sheet, or UPI payment screenshot (
                  <code>/api/gemini/image</code>).
                </p>
              </div>
              <div className="lang-select-inline">
                <label htmlFor="img-provider">Vision Model</label>
                <select
                  id="img-provider"
                  value={visionProvider}
                  onChange={(e) => setVisionProvider(e.target.value)}
                >
                  <option value="gemini">
                    Gemini ({healthInfo?.ai?.gemini?.model ?? "gemini-3.5-flash-lite"})
                  </option>
                  <option value="ollama">
                    Ollama Local ({healthInfo?.ai?.ollama?.model ?? "qwen3-vl:2b-instruct"})
                  </option>
                </select>
              </div>
            </div>

            <div className="pill-row">
              {DOC_TYPES.map((d) => (
                <button
                  key={d.value}
                  type="button"
                  className={`topic-pill ${docType === d.value ? "active" : ""}`}
                  onClick={() => setDocType(d.value)}
                >
                  {d.label}
                </button>
              ))}
            </div>

            {imageError && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={18} />
                <span>{imageError}</span>
              </div>
            )}

            <form className="tutor-form" onSubmit={handleImageSubmit}>
              <label className="upload-dropzone">
                <Upload size={22} />
                <span>
                  {imageFile
                    ? `Selected: ${imageFile.name} (${Math.round(imageFile.size / 1024)} KB)`
                    : "Click to choose a PNG, JPG, or WEBP document image (max 10 MB)"}
                </span>
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={(e) => setImageFile(e.target.files?.[0] ?? null)}
                />
              </label>

              {imagePreview && (
                <div className="preview-frame">
                  <img src={imagePreview} alt="Uploaded banking document preview" />
                </div>
              )}

              <input
                type="text"
                className="plain-input"
                placeholder="Optional: specific question (e.g. Are there any hidden fees or UPI scam signs?)"
                value={imageQuestion}
                onChange={(e) => setImageQuestion(e.target.value)}
                disabled={imageLoading}
              />

              <div className="tutor-form-actions right">
                <button type="submit" className="primary-btn compact-btn" disabled={imageLoading}>
                  <FileImage size={15} />
                  <span>{imageLoading ? "Analyzing Image..." : "Analyze Document Image"}</span>
                </button>
              </div>
            </form>

            {imageResult && (
              <div className="answer-box">
                <div className="answer-toolbar">
                  <strong>
                    Document Breakdown ({imageResult.provider} • {imageResult.model})
                  </strong>
                  <button
                    type="button"
                    className="outline-btn"
                    onClick={() => toggleSpeak(imageResult.analysis)}
                  >
                    {speaking ? <VolumeX size={15} /> : <Volume2 size={15} />}
                    <span>{speaking ? "Stop Voice" : "Listen Aloud"}</span>
                  </button>
                </div>
                <div className="answer-text">{imageResult.analysis}</div>
                <div className="usage-footer mono">
                  File: {imageResult.filename} • {imageResult.usage.total_tokens} tokens • $
                  {Number(imageResult.estimated_cost_usd).toFixed(6)}
                </div>
              </div>
            )}
          </section>
        )}

        {/* TAB 3: VOICE TUTOR */}
        {activeTab === "voice" && (
          <section className="info-card">
            <div className="tutor-section-head">
              <div>
                <h2>Voice Banking Tutor</h2>
                <p>
                  Record a spoken question or upload an audio clip to transcribe and get a plain
                  explanation (<code>/api/gemini/voice</code>).
                </p>
              </div>
            </div>

            <div className="pill-row">
              {TOPICS.map((t) => (
                <button
                  key={t.value}
                  type="button"
                  className={`topic-pill ${voiceTopic === t.value ? "active" : ""}`}
                  onClick={() => setVoiceTopic(t.value)}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {voiceError && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={18} />
                <span>{voiceError}</span>
              </div>
            )}

            <form className="tutor-form" onSubmit={handleVoiceSubmit}>
              <div className="voice-controls">
                {!recording ? (
                  <button
                    type="button"
                    className="outline-btn"
                    onClick={startRecording}
                    disabled={voiceLoading}
                  >
                    <Mic size={16} />
                    <span>{audioUrl ? "Re-record Voice" : "Record Voice Question"}</span>
                  </button>
                ) : (
                  <button type="button" className="danger-btn" onClick={stopRecording}>
                    <Square size={15} />
                    <span>Stop Recording</span>
                  </button>
                )}

                <label className="outline-btn file-btn">
                  <Upload size={15} />
                  <span>{audioUrl ? "Choose Another Audio" : "Upload Audio File"}</span>
                  <input
                    ref={audioInputRef}
                    type="file"
                    accept="audio/*"
                    disabled={recording || voiceLoading}
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) {
                        setAudioBlob(f);
                        setAudioFilename(f.name);
                        setVoiceError("");
                        setVoiceResult(null);
                      }
                      e.target.value = "";
                    }}
                  />
                </label>

                {audioUrl && !recording && (
                  <button
                    type="button"
                    className="danger-btn"
                    onClick={clearAudio}
                    disabled={voiceLoading}
                  >
                    <Trash2 size={15} />
                    <span>Remove Audio</span>
                  </button>
                )}
              </div>

              {audioUrl && (
                <div className="audio-preview">
                  <div className="audio-preview-header">
                    <span className="mono">{audioFilename}</span>
                    <button
                      type="button"
                      className="table-action-btn"
                      onClick={clearAudio}
                      disabled={voiceLoading}
                    >
                      Remove
                    </button>
                  </div>
                  <audio controls src={audioUrl} />
                </div>
              )}

              <div className="tutor-form-actions right">
                <button type="submit" className="primary-btn compact-btn" disabled={voiceLoading}>
                  <Mic size={15} />
                  <span>{voiceLoading ? "Processing Voice..." : "Transcribe & Explain"}</span>
                </button>
              </div>
            </form>

            {voiceResult && (
              <div className="answer-box">
                <div className="answer-toolbar">
                  <strong>Voice Response</strong>
                  <button
                    type="button"
                    className="outline-btn"
                    onClick={() => toggleSpeak(voiceResult.explanation)}
                  >
                    {speaking ? <VolumeX size={15} /> : <Volume2 size={15} />}
                    <span>{speaking ? "Stop Voice" : "Play Spoken Explanation"}</span>
                  </button>
                </div>
                <p className="voice-transcript">
                  <strong>Transcript:</strong> {voiceResult.transcript}
                </p>
                <div className="answer-text">{voiceResult.explanation}</div>
                {voiceResult.key_takeaways?.length > 0 && (
                  <ul className="takeaway-list">
                    {voiceResult.key_takeaways.map((item, idx) => (
                      <li key={idx}>{item}</li>
                    ))}
                  </ul>
                )}
                <div className="safety-callout">
                  <strong>Safety Reminder:</strong> {voiceResult.safety_tip}
                </div>
                <div className="usage-footer mono">
                  Model: {voiceResult.model} • {voiceResult.usage.total_tokens} tokens • $
                  {Number(voiceResult.estimated_cost_usd).toFixed(6)}
                </div>
              </div>
            )}
          </section>
        )}

        {/* TAB 4: DOCUMENT RAG */}
        {activeTab === "rag" && (
          <div className="rag-stack">
            <section className="info-card">
              <div className="tutor-section-head">
                <div>
                  <h2>1. Upload Banking Document</h2>
                  <p>
                    Extract text from PDF, TXT, CSV, JSON, or statement/loan/UPI screenshots (
                    <code>POST /rag/documentupload</code>).
                  </p>
                </div>
                {isAdmin && (
                  <div className="lang-select-inline">
                    <label htmlFor="rag-scope">Visibility</label>
                    <select
                      id="rag-scope"
                      value={ragScope}
                      onChange={(e) => setRagScope(e.target.value)}
                    >
                      <option value="private">Private (My Docs)</option>
                      <option value="global">Global KB (All Users)</option>
                    </select>
                  </div>
                )}
              </div>

              <div className="pill-row">
                {DOC_TYPES.map((d) => (
                  <button
                    key={d.value}
                    type="button"
                    className={`topic-pill ${ragDocType === d.value ? "active" : ""}`}
                    onClick={() => setRagDocType(d.value)}
                  >
                    {d.label}
                  </button>
                ))}
              </div>

              {ragUploadError && (
                <div className="alert alert-error" role="alert">
                  <AlertCircle size={18} />
                  <span>{ragUploadError}</span>
                </div>
              )}

              <form className="tutor-form" onSubmit={handleRagUpload}>
                <div className="rag-inline-fields">
                  <input
                    type="text"
                    className="plain-input"
                    placeholder="Optional document title (e.g. HDFC Savings Statement Oct 2026)"
                    value={ragTitle}
                    onChange={(e) => setRagTitle(e.target.value)}
                    disabled={ragUploadLoading}
                  />
                  <select
                    className="plain-select"
                    value={ragVisionProvider}
                    onChange={(e) => setRagVisionProvider(e.target.value)}
                    title="Vision OCR engine used when uploading an image"
                  >
                    <option value="gemini">Image OCR: Gemini</option>
                    <option value="ollama">Image OCR: Ollama</option>
                  </select>
                </div>

                <label className="upload-dropzone">
                  <Upload size={22} />
                  <span>
                    {ragFile
                      ? `Selected: ${ragFile.name} (${Math.round(ragFile.size / 1024)} KB)`
                      : "Choose PDF, TXT, MD, CSV, JSON, or PNG/JPG/WEBP document (max 15 MB)"}
                  </span>
                  <input
                    type="file"
                    accept=".pdf,.txt,.md,.csv,.json,image/png,image/jpeg,image/webp"
                    onChange={(e) => setRagFile(e.target.files?.[0] ?? null)}
                  />
                </label>

                <div className="tutor-form-actions right">
                  <button
                    type="submit"
                    className="primary-btn compact-btn"
                    disabled={ragUploadLoading}
                  >
                    <Upload size={15} />
                    <span>{ragUploadLoading ? "Uploading..." : "Upload & Extract Text"}</span>
                  </button>
                </div>
              </form>

              {ragUploadResult && (
                <div className="answer-box">
                  <div className="answer-toolbar">
                    <strong>
                      Uploaded: {ragUploadResult.title} ({ragUploadResult.extraction_method})
                    </strong>
                    <span className="event-pill">{ragUploadResult.status}</span>
                  </div>
                  <div className="usage-footer mono">
                    ID: {ragUploadResult.document_id} • {ragUploadResult.char_count} chars • ~
                    {ragUploadResult.estimated_tokens} tokens • Scope: {ragUploadResult.scope}
                  </div>
                  <div className="rag-preview-snippet">{ragUploadResult.preview}</div>
                </div>
              )}
            </section>

            <section className="info-card">
              <div className="tutor-section-head">
                <div>
                  <h2>2. Ingest &amp; Vectorize Chunks</h2>
                  <p>
                    Chunk extracted text and index embeddings in MongoDB Atlas (
                    <code>POST /rag/documentingestion</code>).
                  </p>
                </div>
              </div>

              {ragIngestError && (
                <div className="alert alert-error" role="alert">
                  <AlertCircle size={18} />
                  <span>{ragIngestError}</span>
                </div>
              )}

              <form className="tutor-form" onSubmit={handleRagIngest}>
                <div className="rag-ingest-grid">
                  <div>
                    <label className="rag-field-label" htmlFor="rag-doc-id">
                      Document ID (leave blank for all pending)
                    </label>
                    <input
                      id="rag-doc-id"
                      type="text"
                      className="plain-input mono"
                      placeholder="Auto-filled after upload"
                      value={ragDocId}
                      onChange={(e) => setRagDocId(e.target.value)}
                      disabled={ragIngestLoading}
                    />
                  </div>
                  <div>
                    <label className="rag-field-label" htmlFor="rag-chunk-size">
                      Chunk Size (chars)
                    </label>
                    <input
                      id="rag-chunk-size"
                      type="number"
                      min={200}
                      max={3000}
                      className="plain-input mono"
                      value={ragChunkSize}
                      onChange={(e) => setRagChunkSize(e.target.value)}
                      disabled={ragIngestLoading}
                    />
                  </div>
                  <div>
                    <label className="rag-field-label" htmlFor="rag-chunk-overlap">
                      Overlap (chars)
                    </label>
                    <input
                      id="rag-chunk-overlap"
                      type="number"
                      min={0}
                      max={600}
                      className="plain-input mono"
                      value={ragChunkOverlap}
                      onChange={(e) => setRagChunkOverlap(e.target.value)}
                      disabled={ragIngestLoading}
                    />
                  </div>
                </div>

                <div className="tutor-form-actions right">
                  <button
                    type="submit"
                    className="primary-btn compact-btn"
                    disabled={ragIngestLoading}
                  >
                    <Layers size={15} />
                    <span>{ragIngestLoading ? "Ingesting..." : "Ingest Document Chunks"}</span>
                  </button>
                </div>
              </form>

              {ragIngestResult && (
                <div className="answer-box">
                  <div className="answer-toolbar">
                    <strong>
                      <Database size={15} /> {ragIngestResult.total_documents_ingested} document(s)
                      indexed into {ragIngestResult.total_chunks_created} chunks
                    </strong>
                    <span className="event-pill">{ragIngestResult.embedding_source}</span>
                  </div>
                  <div className="usage-footer mono">
                    Embedding Model: {ragIngestResult.embedding_model} • Est. Cost: $
                    {Number(ragIngestResult.estimated_cost_usd).toFixed(6)}
                  </div>
                </div>
              )}
            </section>

            <section className="info-card">
              <div className="tutor-section-head">
                <div>
                  <h2>3. Ask Grounded Banking RAG Question</h2>
                  <p>
                    Retrieve matching chunks and get citation-backed explanations (
                    <code>POST /rag/rag</code>).
                  </p>
                </div>
                <div className="lang-select-inline">
                  <label htmlFor="rag-language">Language</label>
                  <select
                    id="rag-language"
                    value={language}
                    onChange={(e) => setLanguage(e.target.value)}
                  >
                    {LANGUAGES.map((l) => (
                      <option key={l.value} value={l.value}>
                        {l.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="pill-row">
                {TOPICS.map((t) => (
                  <button
                    key={t.value}
                    type="button"
                    className={`topic-pill ${ragTopic === t.value ? "active" : ""}`}
                    onClick={() => setRagTopic(t.value)}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              {ragQueryError && (
                <div className="alert alert-error" role="alert">
                  <AlertCircle size={18} />
                  <span>{ragQueryError}</span>
                </div>
              )}

              <form className="tutor-form" onSubmit={handleRagQuerySubmit}>
                <textarea
                  rows={3}
                  placeholder="Ask a question grounded in your uploaded statement, loan sheet, or UPI document..."
                  value={ragQuery}
                  onChange={(e) => setRagQuery(e.target.value)}
                  disabled={ragQueryLoading}
                />
                <div className="tutor-form-actions">
                  <label className="stream-toggle">
                    <input
                      type="checkbox"
                      checked={ragFilterDocOnly}
                      onChange={(e) => setRagFilterDocOnly(e.target.checked)}
                      disabled={!ragDocId.trim()}
                    />
                    <span>Restrict search to current Document ID only</span>
                  </label>

                  <button
                    type="submit"
                    className="primary-btn compact-btn"
                    disabled={ragQueryLoading}
                  >
                    <FileSearch size={15} />
                    <span>{ragQueryLoading ? "Searching & Answering..." : "Ask Document RAG"}</span>
                  </button>
                </div>
              </form>

              {ragResult && (
                <div className="answer-box">
                  <div className="answer-toolbar">
                    <strong>Grounded RAG Answer ({ragResult.retrieved_chunks} sources cited)</strong>
                    <button
                      type="button"
                      className="outline-btn"
                      onClick={() => toggleSpeak(ragResult.answer)}
                    >
                      {speaking ? <VolumeX size={15} /> : <Volume2 size={15} />}
                      <span>{speaking ? "Stop Voice" : "Listen Aloud"}</span>
                    </button>
                  </div>
                  <div className="answer-text">{ragResult.answer}</div>

                  {ragResult.sources?.length > 0 && (
                    <div className="rag-sources-list">
                      <strong>Retrieved Sources</strong>
                      {ragResult.sources.map((src) => (
                        <div key={`${src.document_id}-${src.chunk_index}`} className="rag-source-card">
                          <div className="rag-source-meta">
                            <span>
                              <strong>[{src.citation}] {src.title}</strong> ({src.document_type} •{" "}
                              {src.scope})
                            </span>
                            <span className="mono">
                              chunk #{src.chunk_index} • score {src.score}
                            </span>
                          </div>
                          <p>{src.excerpt}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="usage-footer mono">
                    LLM: {ragResult.model} • Embed: {ragResult.embedding_model} (
                    {ragResult.embedding_source}) • {ragResult.usage.total_tokens} tokens • $
                    {Number(ragResult.estimated_cost_usd).toFixed(6)}
                  </div>
                </div>
              )}
            </section>
          </div>
        )}

        {/* TAB 5: LOCAL AI (OLLAMA) */}
        {activeTab === "ollama" && (
          <section className="info-card">
            <div className="tutor-section-head">
              <div>
                <h2>
                  Local AI Banking Tutor (
                  <code>{healthInfo?.ai?.ollama?.model ?? "qwen3-vl:2b-instruct"}</code>)
                </h2>
                <p>
                  Private, offline-capable banking explanations &amp; document image analysis running
                  on your PC via <code>POST /ollama/generate</code> ($0.00 cloud cost).
                </p>
              </div>
              <div className="lang-select-inline">
                <label htmlFor="ollama-language">Language</label>
                <select
                  id="ollama-language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                >
                  {LANGUAGES.map((l) => (
                    <option key={l.value} value={l.value}>
                      {l.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="stack-strip no-border">
              <span className="stack-chip mono">
                Endpoint: {healthInfo?.ai?.ollama?.baseurl ?? "http://localhost:11434"}
              </span>
              <span className="stack-chip mono">
                Model: {healthInfo?.ai?.ollama?.model ?? "qwen3-vl:2b-instruct"}
              </span>
              <span className="stack-chip">Multimodal Text + Vision + Optional RAG</span>
            </div>

            <div className="pill-row">
              {TOPICS.map((t) => (
                <button
                  key={t.value}
                  type="button"
                  className={`topic-pill ${ollamaTopic === t.value ? "active" : ""}`}
                  onClick={() => setOllamaTopic(t.value)}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="starter-row">
              {SAMPLE_PROMPTS.map((sample) => (
                <button
                  key={sample.topic}
                  type="button"
                  className="starter-chip"
                  onClick={() => {
                    setOllamaTopic(sample.topic);
                    setOllamaPrompt(sample.text);
                  }}
                >
                  {sample.text}
                </button>
              ))}
            </div>

            {ollamaError && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={18} />
                <span>{ollamaError}</span>
              </div>
            )}

            <form className="tutor-form" onSubmit={handleOllamaSubmit}>
              <textarea
                rows={4}
                placeholder="Ask a banking question locally with qwen3-vl:2b-instruct (or attach a statement, loan, or UPI screenshot below)..."
                value={ollamaPrompt}
                onChange={(e) => setOllamaPrompt(e.target.value)}
                disabled={ollamaLoading}
              />

              <div className="pill-row">
                {DOC_TYPES.map((d) => (
                  <button
                    key={d.value}
                    type="button"
                    className={`topic-pill ${ollamaDocType === d.value ? "active" : ""}`}
                    onClick={() => setOllamaDocType(d.value)}
                  >
                    Image Type: {d.label}
                  </button>
                ))}
              </div>

              <label className="upload-dropzone">
                <Upload size={22} />
                <span>
                  {ollamaFile
                    ? `Attached image: ${ollamaFile.name} (${Math.round(ollamaFile.size / 1024)} KB)`
                    : "Optional: attach PNG, JPG, or WEBP document screenshot for local Qwen3-VL vision"}
                </span>
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={(e) => setOllamaFile(e.target.files?.[0] ?? null)}
                />
              </label>

              {ollamaPreview && (
                <div className="preview-frame">
                  <img src={ollamaPreview} alt="Attached document preview for local Ollama" />
                </div>
              )}

              <div className="tutor-form-actions">
                <div className="voice-controls">
                  <label className="stream-toggle">
                    <input
                      type="checkbox"
                      checked={ollamaUseRag}
                      onChange={(e) => setOllamaUseRag(e.target.checked)}
                    />
                    <span>Ground answer in my ingested RAG documents</span>
                  </label>
                  {ollamaFile && (
                    <button
                      type="button"
                      className="outline-btn"
                      onClick={() => setOllamaFile(null)}
                    >
                      Clear Image
                    </button>
                  )}
                </div>

                <button type="submit" className="primary-btn compact-btn" disabled={ollamaLoading}>
                  <Cpu size={15} />
                  <span>{ollamaLoading ? "Generating Locally..." : "Generate Local Response"}</span>
                </button>
              </div>
            </form>

            {ollamaResult && (
              <div className="answer-box">
                <div className="answer-toolbar">
                  <strong>
                    Local AI Response ({ollamaResult.model} • {ollamaResult.mode})
                  </strong>
                  <button
                    type="button"
                    className="outline-btn"
                    onClick={() => toggleSpeak(ollamaResult.answer)}
                  >
                    {speaking ? <VolumeX size={15} /> : <Volume2 size={15} />}
                    <span>{speaking ? "Stop Voice" : "Listen Aloud"}</span>
                  </button>
                </div>
                <div className="answer-text">{ollamaResult.answer}</div>

                {ollamaResult.sources?.length > 0 && (
                  <div className="rag-sources-list">
                    <strong>Retrieved Local RAG Sources</strong>
                    {ollamaResult.sources.map((src) => (
                      <div key={`${src.document_id}-${src.chunk_index}`} className="rag-source-card">
                        <div className="rag-source-meta">
                          <span>
                            <strong>[{src.citation}] {src.title}</strong> ({src.document_type})
                          </span>
                          <span className="mono">
                            chunk #{src.chunk_index} • score {src.score}
                          </span>
                        </div>
                        <p>{src.excerpt}</p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="usage-footer mono">
                  Model: {ollamaResult.model} • Mode: {ollamaResult.mode} •{" "}
                  {ollamaResult.usage.total_tokens} tokens • {ollamaResult.latency_ms} ms • $0.000000
                </div>
              </div>
            )}
          </section>
        )}

        {/* TAB 6: TRANSFORMER ARCHITECTURE */}
        {activeTab === "transformer" && (
          <div className="rag-stack">
            <section className="info-card">
              <div className="tutor-section-head">
                <div>
                  <h2>Transformer Architecture Blueprint (Module 2)</h2>
                  <p>
                    From-scratch Transformer pipeline (`GET /transformer/architecture` &amp;{" "}
                    <code>POST /transformer/inspect</code>) mapped to Money-Smart Banking Tutor.
                  </p>
                </div>
              </div>

              {tfArch && (
                <>
                  <div className="stack-strip no-border">
                    <span className="stack-chip mono">{tfArch.equation_attention}</span>
                    <span className="stack-chip mono">{tfArch.equation_positional_encoding}</span>
                  </div>

                  <div className="tf-stage-grid">
                    {tfArch.stages.map((st) => (
                      <div key={st.stage} className="tf-stage-card">
                        <div className="tf-stage-num">Stage {st.stage}</div>
                        <strong>{st.component}</strong>
                        <code className="tf-formula">{st.formula}</code>
                        <p>{st.purpose_in_banking_tutor}</p>
                      </div>
                    ))}
                  </div>

                  <div className="tf-model-grid">
                    {tfArch.project_models.map((m) => (
                      <div key={m.name} className="tf-stage-card">
                        <span className="event-pill">{m.model_id}</span>
                        <strong>{m.name}</strong>
                        <p>{m.architecture_role}</p>
                        <small className="mono">{m.context_or_dim}</small>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </section>

            <section className="info-card">
              <div className="tutor-section-head">
                <div>
                  <h2>Interactive Self-Attention &amp; Layer Inspector</h2>
                  <p>
                    Run a live forward pass (`E + PE` → `Multi-Head Attention` → `LayerNorm` →{" "}
                    `GELU FFN` → `Banking Topic Head`) on any banking text.
                  </p>
                </div>
              </div>

              <div className="starter-row">
                {SAMPLE_PROMPTS.map((sample) => (
                  <button
                    key={sample.topic}
                    type="button"
                    className="starter-chip"
                    onClick={() => setTfText(sample.text)}
                  >
                    {sample.text}
                  </button>
                ))}
              </div>

              {tfError && (
                <div className="alert alert-error" role="alert">
                  <AlertCircle size={18} />
                  <span>{tfError}</span>
                </div>
              )}

              <form className="tutor-form" onSubmit={handleTransformerSubmit}>
                <textarea
                  rows={2}
                  value={tfText}
                  onChange={(e) => setTfText(e.target.value)}
                  placeholder="Enter a bank statement line, loan term, or UPI request..."
                  disabled={tfLoading}
                />

                <div className="rag-ingest-grid">
                  <div>
                    <label className="rag-field-label" htmlFor="tf-dmodel">
                      Embedding Dim (d_model)
                    </label>
                    <select
                      id="tf-dmodel"
                      className="plain-select"
                      style={{ width: "100%" }}
                      value={tfDim}
                      onChange={(e) => setTfDim(Number(e.target.value))}
                    >
                      <option value={8}>8</option>
                      <option value={16}>16</option>
                      <option value={32}>32</option>
                    </select>
                  </div>
                  <div>
                    <label className="rag-field-label" htmlFor="tf-heads">
                      Attention Heads (h)
                    </label>
                    <select
                      id="tf-heads"
                      className="plain-select"
                      style={{ width: "100%" }}
                      value={tfHeads}
                      onChange={(e) => setTfHeads(Number(e.target.value))}
                    >
                      <option value={2}>2 heads</option>
                      <option value={4}>4 heads</option>
                    </select>
                  </div>
                  <div>
                    <label className="rag-field-label" htmlFor="tf-mask">
                      Attention Mask
                    </label>
                    <select
                      id="tf-mask"
                      className="plain-select"
                      style={{ width: "100%" }}
                      value={tfCausal ? "causal" : "bidirectional"}
                      onChange={(e) => setTfCausal(e.target.value === "causal")}
                    >
                      <option value="bidirectional">Encoder (Bidirectional)</option>
                      <option value="causal">Decoder (Causal Mask)</option>
                    </select>
                  </div>
                </div>

                <div className="tutor-form-actions right">
                  <button type="submit" className="primary-btn compact-btn" disabled={tfLoading}>
                    <Network size={15} />
                    <span>{tfLoading ? "Running Forward Pass..." : "Run Transformer Block"}</span>
                  </button>
                </div>
              </form>

              {tfResult && (
                <div className="answer-box">
                  <div className="answer-toolbar">
                    <strong>
                      Forward Pass Complete ({tfResult.seq_len} tokens • d_model={tfResult.d_model} •{" "}
                      d_k={tfResult.d_k} • d_ff={tfResult.d_ff})
                    </strong>
                    <div className="pill-row">
                      {tfResult.attention_heads.map((h, idx) => (
                        <button
                          key={h.head}
                          type="button"
                          className={`topic-pill ${tfHeadIdx === idx ? "active" : ""}`}
                          onClick={() => setTfHeadIdx(idx)}
                        >
                          Head {h.head}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Attention Heatmap Matrix */}
                  <div className="tf-heatmap-wrap">
                    <table className="tf-heatmap-table">
                      <thead>
                        <tr>
                          <th>Query \ Key</th>
                          {tfResult.tokens.map((tok, idx) => (
                            <th key={`k-${idx}`} className="mono">
                              {tok}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {(tfResult.attention_heads[tfHeadIdx]?.weights || []).map((row, rIdx) => (
                          <tr key={`q-${rIdx}`}>
                            <th className="mono">{tfResult.tokens[rIdx]}</th>
                            {row.map((val, cIdx) => {
                              const alpha = Math.min(0.85, Math.max(0.04, val * 1.4));
                              return (
                                <td
                                  key={`c-${rIdx}-${cIdx}`}
                                  className="mono"
                                  style={{
                                    backgroundColor: `rgba(19, 97, 74, ${alpha})`,
                                    color: alpha > 0.45 ? "#ffffff" : "var(--text)",
                                  }}
                                  title={`${tfResult.tokens[rIdx]} -> ${tfResult.tokens[cIdx]}: ${val}`}
                                >
                                  {val.toFixed(2)}
                                </td>
                              );
                            })}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {/* Layer Trace + Intent Head */}
                  <div className="tf-two-col">
                    <div className="rag-sources-list">
                      <strong>Layer-by-Layer Tensor Trace</strong>
                      {tfResult.layers.map((layer) => (
                        <div key={layer.step} className="rag-source-card">
                          <div className="rag-source-meta">
                            <strong>
                              {layer.step}. {layer.name}
                            </strong>
                            <span className="mono">{layer.shape}</span>
                          </div>
                          <p>
                            {layer.detail} (norm: <span className="mono">{layer.sample_norm}</span>)
                          </p>
                        </div>
                      ))}
                    </div>

                    <div className="rag-sources-list">
                      <strong>Banking Intent Classification Head</strong>
                      {tfResult.domain_predictions.map((pred) => {
                        const pct = Math.round(pred.probability * 100);
                        return (
                          <div key={pred.topic} className="rag-source-card">
                            <div className="rag-source-meta">
                              <strong>{pred.topic}</strong>
                              <span className="mono">{pct}%</span>
                            </div>
                            <div className="tf-prob-track">
                              <div className="tf-prob-fill" style={{ width: `${pct}%` }} />
                            </div>
                          </div>
                        );
                      })}

                      <strong>Strongest Self-Attention Links</strong>
                      {tfResult.top_attention_links.slice(0, 5).map((link, idx) => (
                        <div key={idx} className="rag-source-card">
                          <div className="rag-source-meta">
                            <span className="mono">
                              H{link.head}: {link.from_token} → {link.to_token}
                            </span>
                            <span className="mono">{link.weight.toFixed(3)}</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
            </section>
          </div>
        )}

        {/* TAB 7: TOKENIZER */}
        {activeTab === "tokenize" && (
          <section className="info-card">
            <div className="tutor-section-head">
              <div>
                <h2>Token Counter &amp; Context Window</h2>
                <p>
                  Estimate tokens and input cost for bank statement excerpts or loan text (
                  <code>/api/gemini/tokenize</code>).
                </p>
              </div>
            </div>

            {tokError && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={18} />
                <span>{tokError}</span>
              </div>
            )}

            <form className="tutor-form" onSubmit={handleTokenizeSubmit}>
              <textarea
                rows={5}
                placeholder="Paste loan terms, statement rows, or your prompt to measure tokens..."
                value={tokText}
                onChange={(e) => setTokText(e.target.value)}
                disabled={tokLoading}
              />
              <div className="tutor-form-actions right">
                <button type="submit" className="primary-btn compact-btn" disabled={tokLoading}>
                  <Calculator size={15} />
                  <span>{tokLoading ? "Counting..." : "Count Tokens"}</span>
                </button>
              </div>
            </form>

            {tokResult && (
              <div className="kpi-grid">
                <div className="kpi-card">
                  <span className="kpi-label">Token Count ({tokResult.source})</span>
                  <strong className="kpi-value">{tokResult.token_count.toLocaleString()}</strong>
                </div>
                <div className="kpi-card">
                  <span className="kpi-label">
                    Context Window ({tokResult.context_window.toLocaleString()})
                  </span>
                  <strong className="kpi-value">{tokResult.context_utilization_percent}%</strong>
                </div>
                <div className="kpi-card">
                  <span className="kpi-label">Estimated Input Cost</span>
                  <strong className="kpi-value">
                    ${Number(tokResult.estimated_input_cost_usd).toFixed(6)}
                  </strong>
                </div>
              </div>
            )}
          </section>
        )}

        {/* TAB 5: TOKEN ECONOMICS */}
        {activeTab === "economics" && (
          <section className="info-card">
            <div className="tutor-section-head">
              <div>
                <h2>Token Economics &amp; Usage Ledger</h2>
                <p>
                  Cumulative Gemini &amp; Ollama usage tracked in MongoDB Atlas (
                  <code>/api/gemini/tokenEconomics</code>).
                </p>
              </div>
              {isAdmin && (
                <div className="pill-row">
                  <button
                    type="button"
                    className={`topic-pill ${econScope === "me" ? "active" : ""}`}
                    onClick={() => setEconScope("me")}
                  >
                    My Usage
                  </button>
                  <button
                    type="button"
                    className={`topic-pill ${econScope === "all" ? "active" : ""}`}
                    onClick={() => setEconScope("all")}
                  >
                    All Learners (Admin)
                  </button>
                </div>
              )}
            </div>

            {econError && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={18} />
                <span>{econError}</span>
              </div>
            )}

            {econLoading && <p className="muted-copy">Loading token economics...</p>}

            {econData && (
              <>
                <div className="kpi-grid">
                  <div className="kpi-card">
                    <span className="kpi-label">Total AI Requests</span>
                    <strong className="kpi-value">{econData.total_requests}</strong>
                  </div>
                  <div className="kpi-card">
                    <span className="kpi-label">Total Tokens Used</span>
                    <strong className="kpi-value">{econData.total_tokens.toLocaleString()}</strong>
                  </div>
                  <div className="kpi-card">
                    <span className="kpi-label">Total Estimated Cost</span>
                    <strong className="kpi-value">
                      ${Number(econData.total_estimated_cost_usd).toFixed(6)}
                    </strong>
                  </div>
                </div>

                <div className="stack-strip">
                  <span className="stack-chip mono">Model: {econData.model}</span>
                  <span className="stack-chip mono">Vision: {econData.ollama_model}</span>
                  <span className="stack-chip mono">
                    Rates: ${econData.input_price_per_million} in / $
                    {econData.output_price_per_million} out per 1M
                  </span>
                </div>

                {econData.recent_usage.length > 0 ? (
                  <div className="table-wrap">
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Feature</th>
                          <th>Provider / Model</th>
                          <th>Input</th>
                          <th>Output</th>
                          <th>Cost (USD)</th>
                          <th>Time</th>
                        </tr>
                      </thead>
                      <tbody>
                        {econData.recent_usage.map((item) => (
                          <tr key={item.id}>
                            <td>
                              <span className="event-pill">{item.feature}</span>
                            </td>
                            <td className="mono">
                              {item.provider} / {item.model}
                            </td>
                            <td className="mono">{item.input_tokens}</td>
                            <td className="mono">{item.output_tokens}</td>
                            <td className="mono">${Number(item.estimated_cost_usd).toFixed(6)}</td>
                            <td>{new Date(item.timestamp).toLocaleString()}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="muted-copy">
                    No AI requests logged yet. Try Ask Tutor, Document Image, or Voice Tutor above.
                  </p>
                )}
              </>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
