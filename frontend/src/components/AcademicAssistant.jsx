import React, { useEffect, useState } from "react";
import {
  askAcademicAssistant,
  deleteAcademicDocument,
  listAcademicDocuments,
  uploadAcademicDocument,
} from "../api/client.js";
import FormattedText from "./FormattedText.jsx";
import { UploadIcon } from "./Icons.jsx";

const STARTER_PROMPTS = [
  "Summarize the main topics in my uploaded notes",
  "Explain the key concepts in simple words",
  "List the important terms and definitions",
];

function formatFileSize(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function AcademicAssistant({ studentId, onDocumentsChanged }) {
  const [documents, setDocuments] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [asking, setAsking] = useState(false);
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState([]);
  const [interactionId, setInteractionId] = useState(null);
  const [error, setError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");

  async function refreshDocuments() {
    try {
      const docs = await listAcademicDocuments(studentId);
      setDocuments(docs);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refreshDocuments();
  }, [studentId]);

  async function handleUpload(e) {
    e.preventDefault();
    if (!selectedFile) return;
    setError("");
    setStatusMessage("");
    setUploading(true);
    try {
      const res = await uploadAcademicDocument(selectedFile, studentId);
      setStatusMessage(res.message);
      setSelectedFile(null);
      e.target.reset();
      await refreshDocuments();
      if (onDocumentsChanged) onDocumentsChanged();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(docId) {
    setError("");
    setStatusMessage("");
    try {
      await deleteAcademicDocument(docId);
      await refreshDocuments();
      if (onDocumentsChanged) onDocumentsChanged();
    } catch (err) {
      setError(err.message);
    }
  }

  async function submitQuestion(text) {
    const trimmed = text.trim();
    if (!trimmed || asking) return;
    setError("");
    setAsking(true);

    const turnIndex = turns.length;
    setTurns((prev) => [...prev, { question: trimmed, answer: null, citations: [], covered: true }]);
    setQuestion("");

    try {
      const res = await askAcademicAssistant({
        question: trimmed,
        studentId,
        topK: 5,
        previousInteractionId: interactionId,
      });
      if (res.interaction_id) {
        setInteractionId(res.interaction_id);
      }
      setTurns((prev) =>
        prev.map((item, idx) =>
          idx === turnIndex
            ? {
                ...item,
                answer: res.answer,
                citations: res.citations || [],
                covered: res.covered_in_materials,
              }
            : item
        )
      );
    } catch (err) {
      setTurns((prev) => prev.filter((_, idx) => idx !== turnIndex));
      setQuestion(trimmed);
      setError(err.message);
    } finally {
      setAsking(false);
    }
  }

  function handleAsk(e) {
    e.preventDefault();
    submitQuestion(question);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submitQuestion(question);
    }
  }

  function handleResetConversation() {
    setTurns([]);
    setInteractionId(null);
    setError("");
  }

  return (
    <div className="two-pane">
      <aside className="panel stack" aria-label="Study Materials">
        <div className="between">
          <h2 className="section-title">Your Study Files</h2>
          <span className="tag">{documents.length}</span>
        </div>

        <form className="stack-sm" onSubmit={handleUpload}>
          <label
            htmlFor="academic-file-input"
            className={`dropzone ${dragging ? "dragging" : ""} ${selectedFile ? "has-file" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              const file = e.dataTransfer.files?.[0];
              if (file) setSelectedFile(file);
            }}
          >
            <UploadIcon size={20} />
            <span className="dropzone-title">
              {selectedFile ? selectedFile.name : "Choose or drop a study file"}
            </span>
            <span className="dropzone-sub">
              {selectedFile
                ? `${formatFileSize(selectedFile.size)} · Ready to upload`
                : "PDF, DOCX, TXT, or Markdown (.md)"}
            </span>
            <input
              id="academic-file-input"
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
            />
          </label>

          <button className="btn btn-primary" type="submit" disabled={!selectedFile || uploading}>
            {uploading ? "Reading & Indexing..." : "Upload & Index"}
          </button>
        </form>

        {statusMessage && <div className="notice">{statusMessage}</div>}

        <hr className="divider" />

        {documents.length === 0 ? (
          <p className="muted" style={{ margin: 0 }}>
            No files uploaded yet. Upload your notes above so the assistant can answer from them.
          </p>
        ) : (
          <ul className="flat-list">
            {documents.map((doc) => (
              <li key={doc.id}>
                <div className="file-row">
                  <span className="file-name" title={doc.filename}>
                    {doc.filename}
                  </span>
                  <button
                    type="button"
                    className="btn-link danger"
                    onClick={() => handleDelete(doc.id)}
                  >
                    Remove
                  </button>
                </div>
                <div className="muted">
                  {doc.file_type.toUpperCase()} · {doc.chunk_count} sections indexed
                </div>
              </li>
            ))}
          </ul>
        )}
      </aside>

      <section className="panel thread-wrap stack" aria-label="Study Q&A">
        <div className="between">
          <div>
            <h1 className="page-heading">Study Assistant</h1>
            <p className="muted" style={{ margin: "0.15rem 0 0" }}>
              Answers are grounded strictly in your uploaded files and include page citations.
            </p>
          </div>
          {turns.length > 0 && (
            <button type="button" className="btn btn-sm" onClick={handleResetConversation}>
              New Thread
            </button>
          )}
        </div>

        {error && (
          <div className="notice error" role="alert">
            {error}
          </div>
        )}

        <div aria-live="polite">
          {turns.length === 0 ? (
            <div className="stack-sm" style={{ paddingBlock: "0.5rem" }}>
              <p className="muted" style={{ margin: 0 }}>
                {documents.length === 0
                  ? "Step 1: Upload a PDF, Word doc, or Markdown note on the left, then ask any question below."
                  : "Try asking a question, or pick one of these quick prompts:"}
              </p>
              {documents.length > 0 && (
                <div className="prompt-chips">
                  {STARTER_PROMPTS.map((promptText) => (
                    <button
                      key={promptText}
                      type="button"
                      className="chip-btn"
                      onClick={() => submitQuestion(promptText)}
                    >
                      {promptText}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            turns.map((turn, idx) => (
              <article key={idx} className="qa-entry">
                <p className="qa-question">{turn.question}</p>

                {turn.answer === null ? (
                  <p className="muted" style={{ margin: 0 }}>
                    Searching your uploaded files and drafting an answer...
                  </p>
                ) : (
                  <>
                    {turn.covered === false && (
                      <div className="notice warn" style={{ marginBottom: "0.75rem" }}>
                        Part or all of this question wasn&apos;t found in your uploaded notes.
                      </div>
                    )}

                    <FormattedText text={turn.answer} />

                    {turn.citations && turn.citations.length > 0 && (
                      <details className="citations-drawer">
                        <summary>View Sources ({turn.citations.length})</summary>
                        <div className="citation-list">
                          {turn.citations.map((cit, cIdx) => (
                            <div key={cIdx} className="citation-item">
                              <strong>
                                {cit.filename} ({cit.page_or_section})
                              </strong>{" "}
                              <span className="muted">· relevance {(cit.score * 100).toFixed(0)}%</span>
                              <div className="muted">{cit.excerpt}</div>
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                  </>
                )}
              </article>
            ))
          )}
        </div>

        <form className="stack-sm" onSubmit={handleAsk}>
          <div className="field">
            <label htmlFor="academic-question-input">Ask a question</label>
            <textarea
              id="academic-question-input"
              className="textarea"
              style={{ minHeight: "88px" }}
              placeholder="Type your question about your notes... (Press Enter to send, Shift+Enter for new line)"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={handleKeyDown}
            />
          </div>
          <div className="between">
            <span className="muted">
              {interactionId ? "Follow-up context active" : "Ready for your question"}
            </span>
            <button
              className="btn btn-primary"
              type="submit"
              disabled={!question.trim() || asking}
            >
              {asking ? "Answering..." : "Ask Question"}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
