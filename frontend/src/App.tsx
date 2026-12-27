import { useRef, useState } from "react";
import {
  ScanText,
  Upload,
  FileText,
  FileSearch,
  File,
  Check,
  ArrowRight,
  X,
  ShieldCheck,
  BookOpen,
  Download,
  RotateCcw,
  CheckCircle2,
  Volume2,
  Languages,
  Mic,
  Headphones,
} from "lucide-react";

const OUTPUT_FORMATS = [
  {
    id: "searchable_pdf",
    title: "Searchable PDF",
    description: "Preserve the original pages while adding selectable, searchable text.",
    icon: FileSearch,
    recommended: true,
  },
  {
    id: "simple_pdf",
    title: "Simple PDF",
    description: "Create a clean document using the extracted text only.",
    icon: File,
    recommended: false,
  },
  {
    id: "text",
    title: "Text document",
    description: "Download the extracted content as an editable TXT file.",
    icon: FileText,
    recommended: false,
  },
];

const DOWNLOAD_FORMATS = [
  { id: "searchable", title: "Searchable PDF", extension: "searchable.pdf" },
  { id: "clean", title: "Simple PDF", extension: "simple.pdf" },
  { id: "text", title: "Text document", extension: "txt" },
];

const STAGE2_FEATURES = [
  {
    id: "translate",
    title: "Translate",
    description: "Translate extracted text to another language.",
    icon: Languages,
  },
  {
    id: "tts",
    title: "Text-to-Speech",
    description: "Generate audio from the extracted text.",
    icon: Volume2,
  },
  {
    id: "interactive",
    title: "Interactive Reading",
    description: "Synchronized highlighting with audio playback.",
    icon: Headphones,
  },
];

function normalizeReadingToken(value: string) {
  return value
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, "");
}

function findSentenceForWord(
  wordIndex: number,
  words: any[],
  sentences: any[]
) {
  let cursor = 0;

  for (const sentence of sentences) {
    const sentenceTokens = (sentence.source_text || "")
      .split(/\s+/)
      .map(normalizeReadingToken)
      .filter(Boolean);

    if (!sentenceTokens.length) continue;

    let matchStart = -1;

    for (
      let start = cursor;
      start <= words.length - sentenceTokens.length;
      start++
    ) {
      const matches = sentenceTokens.every(
        (token: string, offset: number) =>
          normalizeReadingToken(words[start + offset]?.text || "") === token
      );

      if (matches) {
        matchStart = start;
        break;
      }
    }

    if (matchStart !== -1) {
      const matchEnd = matchStart + sentenceTokens.length - 1;

      if (wordIndex >= matchStart && wordIndex <= matchEnd) {
        return sentence.index;
      }

      cursor = matchEnd + 1;
    }
  }

  return null;
}

function findSentenceWordRanges(words: any[], sentences: any[]) {
  let cursor = 0;

  return sentences.map((sentence: any) => {
    const tokens = (sentence.source_text || "")
      .split(/\s+/)
      .map(normalizeReadingToken)
      .filter(Boolean);

    if (!tokens.length) {
      return { index: sentence.index, start: -1, end: -1 };
    }

    for (
      let start = cursor;
      start <= words.length - tokens.length;
      start++
    ) {
      const matches = tokens.every(
        (token: string, offset: number) =>
          normalizeReadingToken(words[start + offset]?.text || "") === token
      );

      if (matches) {
        const end = start + tokens.length - 1;
        cursor = end + 1;

        return {
          index: sentence.index,
          start,
          end,
        };
      }
    }

    return { index: sentence.index, start: -1, end: -1 };
  });
}

function App() {
  const fileInput = useRef<HTMLInputElement>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [outputFormat, setOutputFormat] = useState("searchable_pdf");
  const [language, setLanguage] = useState("eng");
  const [isDragging, setIsDragging] = useState(false);
  const [message, setMessage] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const [progress, setProgress] = useState("");

  const [documentData, setDocumentData] = useState<any>(null);
  const [correctionData, setCorrectionData] = useState<any>(null);
  const [isReviewing, setIsReviewing] = useState(false);
  const [reviewMessage, setReviewMessage] = useState("");

  // Stage 2 state
  const [stage2Mode, setStage2Mode] = useState<"translate" | "tts" | "interactive" | null>(null);
  const [targetLanguage, setTargetLanguage] = useState("kin");
  const [translationResult, setTranslationResult] = useState<any>(null);
  const [audioResult, setAudioResult] = useState<any>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const [activeSentenceIndex, setActiveSentenceIndex] = useState<number | null>(null);
  const [interactivePageIndex, setInteractivePageIndex] = useState(0);
  const [selectedWord, setSelectedWord] = useState<any>(null);
  const [interactiveNotice, setInteractiveNotice] = useState("");
  const [isStage2Processing, setIsStage2Processing] = useState(false);
  const [stage2Progress, setStage2Progress] = useState("");

  async function getErrorMessage(response: Response) {
    try {
      const data = await response.json();
      return data.detail || "Something went wrong.";
    } catch {
      return "Something went wrong.";
    }
  }

  async function waitForJob(jobId: string) {
    const maxAttempts = 600; // 30 minutes, polling every 3 seconds

    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      const response = await fetch(`/api/jobs/${jobId}`);

      if (!response.ok) {
        throw new Error(await getErrorMessage(response));
      }

      const job = await response.json();

      if (job.status === "finished") {
        return job.result;
      }

      if (job.status === "failed") {
        throw new Error(job.error || "Document processing failed.");
      }

      await new Promise((resolve) => setTimeout(resolve, 3000));
    }

    throw new Error(
      "Processing took longer than 30 minutes. Your document may still be processing."
    );
  }

  async function fetchDocumentResults(documentId: string, includeCorrections = true) {
    const jsonPromise = fetch(
      `/api/documents/${documentId}/download?type=json`
    );

    const correctionsPromise = includeCorrections
      ? fetch(`/api/documents/${documentId}/corrections`)
      : Promise.resolve(null);

    const [jsonResponse, correctionsResponse] = await Promise.all([
      jsonPromise,
      correctionsPromise,
    ]);

    if (!jsonResponse.ok) {
      throw new Error(await getErrorMessage(jsonResponse));
    }

    if (includeCorrections && correctionsResponse && !correctionsResponse.ok) {
      throw new Error(await getErrorMessage(correctionsResponse));
    }

    const ocrJson = await jsonResponse.json();
    console.log("OCR JSON keys:", Object.keys(ocrJson));
    console.log("OCR pages:", ocrJson.pages?.length);
    console.log("First page:", ocrJson.pages?.[0]);

    const corrections = includeCorrections && correctionsResponse
      ? await correctionsResponse.json()
      : null;

    setDocumentData(ocrJson);
    setCorrectionData(corrections);
  }

  function downloadFile(blob: Blob, filename: string) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = filename;

    document.body.appendChild(link);
    link.click();
    link.remove();

    URL.revokeObjectURL(url);
  }

  async function downloadOutput(type: string, extension: string) {
    if (!documentData?.document_id) return;

    try {
      setReviewMessage(`Preparing ${extension}...`);

      const response = await fetch(
        `/api/documents/${documentData.document_id}/download?type=${type}`
      );

      if (!response.ok) {
        throw new Error(await getErrorMessage(response));
      }

      const blob = await response.blob();

      downloadFile(
        blob,
        `readable-${documentData.document_id}.${extension}`
      );

      setReviewMessage("Your download is ready.");
    } catch (error: any) {
      setReviewMessage(error.message || "Download failed.");
    }
  }

  function handleFile(file: File) {
    setMessage("");

    if (!file) return;

    const allowedTypes = [
      "application/pdf",
      "image/png",
      "image/jpeg",
    ];

    if (!allowedTypes.includes(file.type)) {
      setMessage("Please select a PDF, PNG or JPG file.");
      return;
    }

    setSelectedFile(file);
  }

  function handleDrop(event: React.DragEvent) {
    event.preventDefault();
    setIsDragging(false);
    handleFile(event.dataTransfer.files[0]);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();

    if (!selectedFile) {
      setMessage("Please select a document first.");
      return;
    }

    if (
      outputFormat === "searchable_pdf" &&
      selectedFile.type !== "application/pdf"
    ) {
      setMessage(
        "Searchable PDF is currently available for PDF uploads only."
      );
      return;
    }

    try {
      setIsProcessing(true);
      setMessage("");
      setProgress("Uploading your document...");

      const formData = new FormData();
      formData.append("file", selectedFile);

      const uploadResponse = await fetch("/api/documents/upload", {
        method: "POST",
        body: formData,
      });

      if (!uploadResponse.ok) {
        throw new Error(await getErrorMessage(uploadResponse));
      }

      const uploadedDocument = await uploadResponse.json();
      const documentId = uploadedDocument.document_id;

      setProgress("Starting document processing...");

      const processResponse = await fetch(
        `/api/documents/${documentId}/process`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            output_format: outputFormat,
            language: language,
          }),
        }
      );

      if (!processResponse.ok) {
        throw new Error(await getErrorMessage(processResponse));
      }

      const processData = await processResponse.json();

      setProgress(
        outputFormat === "searchable_pdf"
          ? "Running OCR and adding a searchable text layer to your original PDF..."
          : "Extracting text from your document..."
      );

      await waitForJob(processData.job_id);

      setProgress(
        outputFormat === "searchable_pdf"
          ? "Preparing your searchable PDF and results..."
          : "Preparing your results..."
      );

      await fetchDocumentResults(
        documentId,
        outputFormat !== "searchable_pdf"
      );

      setDocumentData((current: any) => ({
        ...current,
        document_id: documentId,
        original_filename: selectedFile.name,
        original_type: selectedFile.type,
      }));
    } catch (error: any) {
      setProgress("");
      setMessage(error.message || "Something went wrong.");
    } finally {
      setIsProcessing(false);
      setProgress("");
    }
  }

  async function handleCorrection(correctionId: string, decision: string) {
    if (!documentData?.document_id || isReviewing) return;

    try {
      setIsReviewing(true);
      setReviewMessage(
        decision === "accepted"
          ? "Applying correction..."
          : "Saving your decision..."
      );

      const response = await fetch(
        `/api/documents/${documentData.document_id}/corrections/${correctionId}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ decision }),
        }
      );

      if (!response.ok) {
        throw new Error(await getErrorMessage(response));
      }

      const result = await response.json();

      if (result.job_id) {
        setReviewMessage("Rebuilding your corrected document...");
        await waitForJob(result.job_id);
      }

      await fetchDocumentResults(documentData.document_id);
      setReviewMessage("Your review decision has been saved.");
    } catch (error: any) {
      setReviewMessage(error.message || "Could not save your decision.");
    } finally {
      setIsReviewing(false);
    }
  }

  // Stage 2 handlers
  async function handleTranslate() {
    if (!documentData?.document_id) return;

    try {
      setIsStage2Processing(true);
      setStage2Progress("Starting translation...");
      setTranslationResult(null);

      const response = await fetch("/api/stage2/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: documentData.document_id,
          source_language: language,
          target_language: targetLanguage,
        }),
      });

      if (!response.ok) {
        throw new Error(await getErrorMessage(response));
      }

      const jobData = await response.json();

      setStage2Progress("Translation is processing...");
      await waitForJob(jobData.job_id);

      setStage2Progress("Loading translated sentences...");

      const params = new URLSearchParams({
        source_language: language,
        target_language: targetLanguage,
      });

      const resultResponse = await fetch(
        `/api/stage2/translations/${documentData.document_id}?${params}`
      );

      if (!resultResponse.ok) {
        throw new Error(await getErrorMessage(resultResponse));
      }

      const translation = await resultResponse.json();
      setTranslationResult(translation);
      setStage2Progress("Translation complete!");
    } catch (error: any) {
      setStage2Progress(`Translation failed: ${error.message}`);
    } finally {
      setIsStage2Processing(false);
    }
  }

  function handleAudioTimeUpdate() {
    const audio = audioRef.current;
    const segments = audioResult?.segments;

    if (!audio || !Array.isArray(segments)) return;

    const currentSegment = segments.find(
      (segment: any) =>
        audio.currentTime >= segment.start &&
        audio.currentTime < segment.end
    );

    setActiveSentenceIndex(currentSegment?.index ?? null);
  }

  function handleInteractiveWordSelect(word: any, allWords: any[]) {
    setSelectedWord({
      ...word,
      lineWords: allWords.filter(
        (item: any) =>
          item.page === word.page &&
          item.lineId === word.lineId
      ),
    });
    setInteractiveNotice("");

    const sentences = translationResult?.sentences || [];
    if (!sentences.length || !audioResult?.segments?.length) {
      setActiveSentenceIndex(null);
      setInteractiveNotice(
        "No audio yet. Translate and generate audio first."
      );
      return;
    }

    const sentenceIndex = findSentenceForWord(
      word.globalIndex,
      allWords,
      sentences
    );

    if (sentenceIndex === null) {
      audioRef.current?.pause();
      setActiveSentenceIndex(null);
      setInteractiveNotice(
        "This word is not part of a spoken sentence, for example a heading."
      );
      return;
    }

    const segment = audioResult.segments.find(
      (item: any) => item.index === sentenceIndex
    );

    const audio = audioRef.current;
    if (!segment || !audio) {
      audioRef.current?.pause();
      setActiveSentenceIndex(null);
      setInteractiveNotice("Audio is unavailable for this sentence.");
      return;
    }

    audio.currentTime = segment.start;
    audio.play().catch(console.error);
  }

  async function handleTTS() {
    if (!documentData?.document_id) return;

    try {
      setIsStage2Processing(true);
      setAudioResult(null);
      setActiveSentenceIndex(null);
      setStage2Progress("Queuing audio generation...");

      const response = await fetch("/api/stage2/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: documentData.document_id,
          language: targetLanguage,
          text: translationResult?.translated_text || documentData.text,
          sentences: translationResult?.sentences?.length
            ? translationResult.sentences.map((sentence: any) => ({
                index: sentence.index,
                text: sentence.translated_text,
              }))
            : undefined,
        }),
      });

      if (!response.ok) {
        throw new Error(await getErrorMessage(response));
      }

      const jobData = await response.json();

      setStage2Progress("Audio generation is processing...");

      const result = await waitForJob(jobData.job_id);

      if (!result?.audio_url) {
        throw new Error("TTS finished without returning an audio URL.");
      }

      console.log("TTS result received by frontend:", result);
      setAudioResult(result);
      setStage2Progress("Audio generated successfully!");
    } catch (error: any) {
      setStage2Progress(`TTS failed: ${error.message}`);
    } finally {
      setIsStage2Processing(false);
    }
  }

  function startNewDocument() {
    setDocumentData(null);
    setCorrectionData(null);
    setSelectedFile(null);
    setMessage("");
    setReviewMessage("");
    setProgress("");
    setOutputFormat("searchable_pdf");
    setLanguage("eng");
    setStage2Mode(null);
    setTranslationResult(null);
    setAudioResult(null);
    setInteractivePageIndex(0);
    setSelectedWord(null);
    setInteractiveNotice("");
    setStage2Progress("");

    if (fileInput.current) {
      fileInput.current.value = "";
    }
  }

  const isPdf = documentData?.original_type === "application/pdf";

  if (documentData) {
    const statistics = correctionData?.correction_statistics || {};
    const corrections = correctionData?.corrections || [];
    const pages = documentData.pages || [];
    const interactivePage = pages[interactivePageIndex];

    const allOcrWords = pages
      .flatMap((page: any) =>
        (page.blocks || []).flatMap((block: any) =>
          (block.paragraphs || []).flatMap((paragraph: any) =>
            (paragraph.lines || []).flatMap((line: any) =>
              (line.words || []).map((word: any) => ({
                ...word,
                page: page.page,
                lineId: line.id,
              }))
            )
          )
        )
      )
      .map((word: any, globalIndex: number) => ({
        ...word,
        globalIndex,
      }));

    const interactiveWords = allOcrWords.filter(
      (word: any) => word.page === interactivePage?.page
    );

    const lineBounds = new Map<string, { top: number; bottom: number }>();

    for (const word of interactiveWords) {
      if (!word.bbox || word.bbox.length !== 4) continue;

      const key = `${word.page}:${word.lineId}`;
      const [, y1, , y2] = word.bbox;
      const bounds = lineBounds.get(key);

      lineBounds.set(key, {
        top: Math.min(bounds?.top ?? y1, y1),
        bottom: Math.max(bounds?.bottom ?? y2, y2),
      });
    }

    const sentenceRanges = findSentenceWordRanges(
      allOcrWords,
      translationResult?.sentences || []
    );

    const activeSentenceRange = sentenceRanges.find(
      (range: any) => range.index === activeSentenceIndex
    );

    return (
      <div className="home-shell">
        <header className="site-header">
          <a href="/" className="brand" onClick={(event) => {
            event.preventDefault();
            startNewDocument();
          }}>
            <span className="brand-mark">
              <ScanText size={22} />
            </span>
            <span>readablePDF</span>
          </a>

          <div className="header-note">
            <ShieldCheck size={16} />
            <span>Searchable PDF OCR</span>
          </div>
        </header>

        <main className="results-main">
          <div className="results-topline">
            <button className="back-button" onClick={startNewDocument}>
              <RotateCcw size={16} />
              New document
            </button>
            <span className="eyebrow">PROCESSING COMPLETE</span>
          </div>

          <section className="results-heading">
            <div className="success-mark">
              <CheckCircle2 size={27} />
            </div>
            <h1>
              {isPdf ? (
                <>Your scanned PDF is <span>searchable again.</span></>
              ) : (
                <>Your extracted text is <span>ready.</span></>
              )}
            </h1>
            <p>
              {isPdf
                ? "The original pages are preserved with a selectable, searchable OCR text layer. Download the searchable PDF, then review the extracted text or suggested corrections."
                : "Review the extracted content and suggested corrections, or download it as a Simple PDF or editable text document."}
            </p>
            <div className="document-name">
              <FileText size={17} />
              <span>
                {documentData.original_filename || documentData.document_id}
              </span>
            </div>
          </section>

          <section className="results-section download-section">
            <div className="results-section-heading">
              <div>
                <span className="step-number">01</span>
                <h2>{isPdf ? "Your searchable PDF" : "Download your document"}</h2>
              </div>
              {isPdf && <span className="section-note">Main output</span>}
            </div>

            <div className="download-list">
              {DOWNLOAD_FORMATS
                .filter((format) => {
                  if (outputFormat === "searchable_pdf") {
                    return format.id === "searchable";
                  }
                  if (outputFormat === "simple_pdf") {
                    return format.id === "clean";
                  }
                  return format.id === "text";
                })
                .map((format) => {
                const unavailable = format.id === "searchable" && !isPdf;
                const isPrimary = format.id === "searchable";
                const Icon =
                  isPrimary
                    ? FileSearch
                    : format.id === "clean"
                    ? File
                    : FileText;

                return (
                  <div
                    className={`download-option ${isPrimary ? "primary-download-option" : ""}`}
                    key={format.id}
                  >
                    <div className="download-icon">
                      <Icon size={21} />
                    </div>
                    <div className="download-info">
                      <strong>{format.title}</strong>
                      <span>
                        {unavailable
                          ? "Only available for PDF uploads"
                          : isPrimary
                          ? "Preserves the original pages with selectable, searchable text."
                          : format.id === "clean"
                          ? "A clean document made from the extracted text only."
                          : "Editable extracted text in TXT format."}
                      </span>
                    </div>
                    <button
                      className={`download-button ${isPrimary ? "primary-download-button" : ""}`}
                      disabled={unavailable}
                      onClick={() =>
                        downloadOutput(format.id, format.extension)
                      }
                      aria-label={`Download ${format.title}`}
                    >
                      <Download size={17} />
                      {isPrimary && <span>Download PDF</span>}
                    </button>
                  </div>
                );
              })}
            </div>
            {isPdf && (
              <p className="highlight-note">
                You can select, copy, and search text in the PDF. Highlighting
                depends on the PDF viewer.
              </p>
            )}
          </section>

          {outputFormat !== "searchable_pdf" && (
            <section className="statistics-grid">
              <div className="stat-card">
                <span className="stat-label">Pages processed</span>
                <strong>{pages.length}</strong>
              </div>
              <div className="stat-card">
                <span className="stat-label">Corrections found</span>
                <strong>{statistics.total ?? corrections.length}</strong>
              </div>
              <div className="stat-card">
                <span className="stat-label">Accepted</span>
                <strong>{statistics.accepted ?? 0}</strong>
              </div>
              <div className="stat-card">
                <span className="stat-label">Pending review</span>
                <strong>{statistics.pending_review ?? 0}</strong>
              </div>
            </section>
          )}

          {outputFormat !== "searchable_pdf" && (
            <section className="results-section">
              <div className="results-section-heading">
                <div>
                  <span className="step-number">03</span>
                  <h2>Correction review</h2>
                </div>
                <span className="section-note">
                  {corrections.length} suggestions
                </span>
              </div>

              {corrections.length === 0 ? (
                <div className="empty-review">
                  <CheckCircle2 size={22} />
                  <div>
                    <strong>No correction suggestions</strong>
                    <p>
                      The OCR engine did not identify any words that need
                      manual review.
                    </p>
                  </div>
                </div>
              ) : (
                <div className="correction-list">
                  {corrections.map((correction: any) => {
                    const pending = !correction.decision;
                    const accepted = correction.decision === "accepted";
                    const rejected = correction.decision === "rejected";

                    return (
                      <article
                        className="correction-card"
                        key={correction.id}
                      >
                        <div className="correction-card-top">
                          <span className="correction-location">
                            Page {correction.page}
                          </span>
                          <span
                            className={`correction-status ${
                              accepted
                                ? "accepted"
                                : rejected
                                ? "rejected"
                                : "pending"
                            }`}
                          >
                            {accepted
                              ? "Accepted"
                              : rejected
                              ? "Rejected"
                              : "Needs review"}
                          </span>
                        </div>

                        <div className="correction-comparison">
                          <div>
                            <span>Original</span>
                            <strong>{correction.original}</strong>
                          </div>
                          <ArrowRight size={17} />
                          <div>
                            <span>Suggested</span>
                            <strong>{correction.corrected}</strong>
                          </div>
                        </div>

                        {(correction.previous || correction.following) && (
                          <p className="correction-context">
                            Context:{" "}
                            {[correction.previous, correction.original, correction.following]
                              .filter(Boolean)
                              .join(" ")}
                          </p>
                        )}

                        {pending && (
                          <div className="correction-actions">
                            <button
                              className="accept-button"
                              disabled={isReviewing}
                              onClick={() =>
                                handleCorrection(correction.id, "accepted")
                              }
                            >
                              <Check size={15} />
                              Accept
                            </button>
                            <button
                              className="reject-button"
                              disabled={isReviewing}
                              onClick={() =>
                                handleCorrection(correction.id, "rejected")
                              }
                            >
                              <X size={15} />
                              Reject
                            </button>
                          </div>
                        )}
                      </article>
                    );
                  })}
                </div>
              )}

              {reviewMessage && (
                <p className="review-message" role="status">
                  {reviewMessage}
                </p>
              )}
            </section>
          )}

          {/* Stage 2 Features */}
          <section className="results-section stage2-section">
              <div className="results-section-heading">
                <div>
                  <span className="step-number">04</span>
                  <h2>Stage 2: Enhanced Features</h2>
                </div>
              </div>

              <div className="stage2-features">
                {STAGE2_FEATURES.map((feature) => (
                  <button
                    key={feature.id}
                    className={`stage2-feature-card ${stage2Mode === feature.id ? "active" : ""}`}
                    onClick={() =>
                      setStage2Mode(
                        stage2Mode === feature.id
                          ? null
                          : feature.id as "translate" | "tts" | "interactive"
                      )
                    }
                    disabled={isStage2Processing}
                  >
                    <div className="stage2-feature-icon">
                      <feature.icon size={24} />
                    </div>
                    <div className="stage2-feature-info">
                      <strong>{feature.title}</strong>
                      <span>{feature.description}</span>
                    </div>
                    {stage2Mode === feature.id && (
                      <Check size={20} className="feature-active-check" />
                    )}
                  </button>
                ))}
              </div>

              {/* Translation Panel */}
              {stage2Mode === "translate" && (
                <div className="stage2-panel">
                  <div className="stage2-panel-header">
                    <h3>Translate Document</h3>
                    <button
                      className="close-panel"
                      onClick={() => setStage2Mode(null)}
                    >
                      <X size={18} />
                    </button>
                  </div>
                  <div className="stage2-panel-content">
                    <div className="form-group">
                      <label>Target Language</label>
                      <select
                        value={targetLanguage}
                        onChange={(e) => setTargetLanguage(e.target.value)}
                      >
                        <option value="kin">Kinyarwanda</option>
                        <option value="ara">Arabic</option>
                        <option value="fr">French</option>
                        <option value="es">Spanish</option>
                        <option value="sw">Swahili</option>
                      </select>
                    </div>
                    <button
                      className="process-button"
                      onClick={handleTranslate}
                      disabled={isStage2Processing}
                    >
                      {isStage2Processing ? (
                        <>
                          <span className="spinner" />
                          Translating...
                        </>
                      ) : (
                        <>
                          <Languages size={17} />
                          Translate
                        </>
                      )}
                    </button>
                    {stage2Progress && (
                      <p className="stage2-progress">{stage2Progress}</p>
                    )}
                    {translationResult && (
                      <div className="translation-result">
                        <h4>Translation Result</h4>
                        {audioResult && (
                          <audio
                            ref={audioRef}
                            controls
                            src={audioResult.audio_url}
                            onTimeUpdate={handleAudioTimeUpdate}
                            onEnded={() => setActiveSentenceIndex(null)}
                          />
                        )}
                        <div className="translation-sentences">
                          {translationResult.sentences?.map((sentence: any) => (
                            <article
                              className={
                                activeSentenceIndex === sentence.index
                                  ? "translation-sentence active"
                                  : "translation-sentence"
                              }
                              key={sentence.index}
                            >
                              <p className="translation-source">
                                {sentence.source_text}
                              </p>
                              <p className="translation-output">
                                {sentence.translated_text}
                              </p>
                            </article>
                          ))}
                        </div>
                        <button
                          className="process-button secondary"
                          onClick={handleTTS}
                        >
                          <Volume2 size={17} />
                          Generate Audio
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* TTS Panel */}
              {stage2Mode === "tts" && (
                <div className="stage2-panel">
                  <div className="stage2-panel-header">
                    <h3>Text-to-Speech</h3>
                    <button
                      className="close-panel"
                      onClick={() => setStage2Mode(null)}
                    >
                      <X size={18} />
                    </button>
                  </div>
                  <div className="stage2-panel-content">
                    <div className="form-group">
                      <label>Language</label>
                      <select
                        value={targetLanguage}
                        onChange={(e) => setTargetLanguage(e.target.value)}
                      >
                        <option value="kin">Kinyarwanda</option>
                        <option value="eng">English</option>
                        <option value="ara">Arabic</option>
                      </select>
                    </div>
                    <button
                      className="process-button"
                      onClick={handleTTS}
                      disabled={isStage2Processing}
                    >
                      {isStage2Processing ? (
                        <>
                          <span className="spinner" />
                          Generating...
                        </>
                      ) : (
                        <>
                          <Mic size={17} />
                          Generate Audio
                        </>
                      )}
                    </button>
                    {stage2Progress && (
                      <p className="stage2-progress">{stage2Progress}</p>
                    )}
                    {audioResult && (
                      <div className="audio-result">
                        <h4>Audio Generated</h4>
                        <audio controls src={audioResult.audio_url} />
                        <a
                          href={audioResult.audio_url}
                          download
                          className="download-button"
                        >
                          <Download size={17} />
                          Download Audio
                        </a>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Interactive Reading Panel */}
              {stage2Mode === "interactive" && (
                <div className="stage2-panel">
                  <div className="stage2-panel-header">
                    <h3>Interactive Reading</h3>
                    <button
                      className="close-panel"
                      onClick={() => setStage2Mode(null)}
                      aria-label="Close interactive reading"
                    >
                      <X size={18} />
                    </button>
                  </div>
                  <div className="stage2-panel-content">
                    {!pages.length ? (
                      <div className="interactive-empty">
                        <BookOpen size={36} />
                        <h4>Scanned page data unavailable</h4>
                        <p>
                          Interactive Reading requires the structured OCR page data.
                          This document does not currently contain it.
                        </p>
                      </div>
                    ) : (
                      <>
                        {audioResult?.audio_url && (
                          <div className="interactive-audio">
                            <h4>Audio Reading</h4>
                            <audio
                              ref={audioRef}
                              controls
                              src={audioResult.audio_url}
                              onTimeUpdate={handleAudioTimeUpdate}
                              onEnded={() => setActiveSentenceIndex(null)}
                            />
                          </div>
                        )}

                        <div className="interactive-toolbar">
                          <button
                            className="reader-page-button"
                            disabled={interactivePageIndex === 0}
                            onClick={() => {
                              setInteractivePageIndex((current) => current - 1);
                              setSelectedWord(null);
                              setInteractiveNotice("");
                            }}
                          >
                            Previous
                          </button>

                          <span>
                            Page {interactivePageIndex + 1} of {pages.length}
                          </span>

                          <button
                            className="reader-page-button"
                            disabled={interactivePageIndex >= pages.length - 1}
                            onClick={() => {
                              setInteractivePageIndex((current) => current + 1);
                              setSelectedWord(null);
                              setInteractiveNotice("");
                            }}
                          >
                            Next
                          </button>
                        </div>

                        <p className="reader-instruction">
                          Tap a word on the scanned page to select it.
                        </p>

                        <div className="interactive-page">
                          <img
                            className="interactive-page-image"
                            src={`/api/documents/${documentData.document_id}/pages/${interactivePage.page}/image`}
                            alt={`Scanned page ${interactivePage.page}`}
                          />

                          <div className="interactive-word-layer">
                            {interactiveWords.map((word: any) => {
                              if (
                                !word.bbox ||
                                word.bbox.length !== 4 ||
                                !word.text
                              ) {
                                return null;
                              }

                              const [x1, y1, x2, y2] = word.bbox;
                              const line = lineBounds.get(
                                `${word.page}:${word.lineId}`
                              );
                              const lineTop = line ? line.top : y1;
                              const lineBottom = line ? line.bottom : y2;
                              const padY = (lineBottom - lineTop) * 0.12;
                              const isSelected =
                                selectedWord?.id === word.id &&
                                selectedWord?.page === interactivePage.page;

                              return (
                                <button
                                  key={`${interactivePage.page}-${word.id}`}
                                  type="button"
                                  className={`interactive-word ${
                                    activeSentenceRange &&
                                    word.globalIndex >= activeSentenceRange.start &&
                                    word.globalIndex <= activeSentenceRange.end
                                      ? "active-sentence"
                                      : ""
                                  } ${isSelected ? "selected" : ""}`}
                                  style={{
                                    left: `${((x1 - 1) / interactivePage.width) * 100}%`,
                                    top: `${((lineTop - padY) / interactivePage.height) * 100}%`,
                                    width: `${((x2 - x1 + 2) / interactivePage.width) * 100}%`,
                                    height: `${((lineBottom - lineTop + padY * 2) / interactivePage.height) * 100}%`,
                                  }}
                                  onClick={() =>
                                    handleInteractiveWordSelect(
                                      word,
                                      allOcrWords
                                    )
                                  }
                                  aria-label={`Select word: ${word.text}`}
                                  title={word.text}
                                />
                              );
                            })}
                          </div>

                          {selectedWord?.page === interactivePage.page &&
                            selectedWord.bbox?.length === 4 &&
                            (() => {
                              const [x1, y1, x2, y2] = selectedWord.bbox;
                              const line = lineBounds.get(
                                `${selectedWord.page}:${selectedWord.lineId}`
                              );
                              const top = line ? line.top : y1;
                              const bottom = line ? line.bottom : y2;
                              const placeBelow =
                                top / interactivePage.height < 0.1 ||
                                bottom / interactivePage.height > 0.9;

                              return (
                                <div
                                  className={`word-bubble ${placeBelow ? "below" : "above"}`}
                                  style={{
                                    left: `${(((x1 + x2) / 2) / interactivePage.width) * 100}%`,
                                    top: `${((placeBelow ? bottom : top) / interactivePage.height) * 100}%`,
                                  }}
                                  aria-hidden="true"
                                >
                                  <div className="word-bubble-line">
                                    {(() => {
                                      const words = selectedWord.lineWords || [];
                                      if (!words.length) {
                                        return (
                                          <span
                                            className="word-bubble-word focused"
                                          >
                                            {selectedWord.text}
                                          </span>
                                        );
                                      }

                                      const index = words.findIndex(
                                        (word: any) =>
                                          word.globalIndex === selectedWord.globalIndex
                                      );
                                      const currentIndex = Math.max(0, index);
                                      const from = Math.max(0, currentIndex - 2);
                                      const to = Math.min(words.length, currentIndex + 3);

                                      return (
                                        <>
                                          {from > 0 && (
                                            <span className="word-bubble-more">…</span>
                                          )}

                                          {words.slice(from, to).map(
                                            (word: any, i: number) => (
                                              <span
                                                key={`${selectedWord.page}-${selectedWord.lineId}-${from + i}`}
                                                className={`word-bubble-word ${
                                                  from + i === currentIndex
                                                    ? "focused"
                                                    : ""
                                                }`}
                                              >
                                                {word.text}
                                              </span>
                                            )
                                          )}

                                          {to < words.length && (
                                            <span className="word-bubble-more">…</span>
                                          )}
                                        </>
                                      );
                                    })()}
                                  </div>
                                </div>
                              );
                            })()}
                        </div>

                        <div className="selected-word-panel" aria-live="polite">
                          {selectedWord ? (
                            <>
                              <span className="selected-word-label">
                                Selected word
                              </span>
                              <strong>{selectedWord.text}</strong>
                              <span className="selected-word-details">
                                Page {selectedWord.page}
                                {" · "}
                                OCR confidence: {
                                  typeof selectedWord.confidence === "number"
                                    ? `${selectedWord.confidence.toFixed(1)}%`
                                    : "Unavailable"
                                }
                              </span>
                            </>
                          ) : (
                            <p>Select a word to see it here.</p>
                          )}
                        </div>
                        {interactiveNotice && (
                          <p className="interactive-notice" role="status">
                            {interactiveNotice}
                          </p>
                        )}
                      </>
                    )}
                  </div>
                </div>
              )}
            </section>

          <div className="results-footer-note">
            <ShieldCheck size={16} />
            <span>Your original uploaded document remains unchanged.</span>
          </div>
        </main>

        <footer className="site-footer">
          <span>readablePDF</span>
          <span>Making scanned PDFs searchable.</span>
        </footer>
      </div>
    );
  }

  return (
    <div className="home-shell">
      <header className="site-header">
        <a href="/" className="brand">
          <span className="brand-mark">
            <ScanText size={22} />
          </span>
          <span>readablePDF</span>
        </a>

        <nav className="header-nav">
          <a href="#how-it-works">How it works</a>
          <a href="#about">About</a>
        </nav>

        <div className="header-note">
          <ShieldCheck size={16} />
          <span>Searchable PDF OCR</span>
        </div>
      </header>

      <main className="home-main">
        <section className="hero-section">
          <p className="eyebrow">OCR FOR SCANNED DOCUMENTS</p>

          <h1>
            Make scanned PDFs
            <br />
            <span>selectable again.</span>
          </h1>

          <p className="hero-description">
            Turn scanned pages into searchable PDFs. Select sentences, copy
            passages, and highlight text while keeping the original document&apos;s
            appearance.
          </p>
          <p className="hero-note">
            Highlighting is handled by your PDF viewer.
          </p>
        </section>

        <form className="upload-workspace" onSubmit={handleSubmit}>
          <div className="section-heading">
            <div>
              <span className="step-number">01</span>
              <h2>Upload your document</h2>
            </div>
            <span className="section-note">Scanned PDF recommended</span>
          </div>

          <div
            className={`drop-zone ${isDragging ? "dragging" : ""} ${
              selectedFile ? "has-file" : ""
            }`}
            onDragOver={(event) => {
              event.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            onClick={() => fileInput.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                fileInput.current?.click();
              }
            }}
          >
            <input
              ref={fileInput}
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              hidden
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) handleFile(file);
              }}
            />

            {selectedFile ? (
              <>
                <div className="upload-icon">
                  <FileText size={25} />
                </div>

                <div className="selected-file">
                  <strong>{selectedFile.name}</strong>
                  <span>
                    {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB
                  </span>
                </div>

                <button
                  type="button"
                  className="remove-file"
                  aria-label="Remove selected file"
                  onClick={(event) => {
                    event.stopPropagation();
                    setSelectedFile(null);
                    setMessage("");
                    if (fileInput.current) {
                      fileInput.current.value = "";
                    }
                  }}
                >
                  <X size={18} />
                </button>
              </>
            ) : (
              <>
                <div className="upload-icon">
                  <Upload size={25} strokeWidth={1.6} />
                </div>

                <h3>Drop your document here</h3>
                <p>or browse files from your device</p>

                <span className="browse-button">Choose a file</span>

                <span className="file-types">
                  Scanned PDF recommended · PNG/JPG also supported
                </span>
              </>
            )}
          </div>

          <div className="language-section">
            <div className="section-heading">
              <div>
                <span className="step-number">02</span>
                <h2>Choose document language</h2>
              </div>
            </div>

            <div className="language-options">
              <button
                type="button"
                className={`language-option ${
                  language === "eng" ? "selected" : ""
                }`}
                onClick={() => setLanguage("eng")}
              >
                English
              </button>

              <button
                type="button"
                className={`language-option ${
                  language === "kin" ? "selected" : ""
                }`}
                onClick={() => setLanguage("kin")}
              >
                Kinyarwanda
              </button>

              <button
                type="button"
                className={`language-option ${
                  language === "ara" ? "selected" : ""
                }`}
                onClick={() => setLanguage("ara")}
              >
                Arabic
              </button>
            </div>
          </div>

          <div className="format-section">
            <div className="section-heading">
              <div>
                <span className="step-number">03</span>
                <h2>Choose your output format</h2>
              </div>
            </div>

            <div className="format-list">
              {OUTPUT_FORMATS.map((format) => {
                const Icon = format.icon;
                const isSelected = outputFormat === format.id;

                return (
                  <button
                    type="button"
                    key={format.id}
                    className={`format-option ${
                      isSelected ? "selected" : ""
                    } ${
                      format.recommended ? "primary-format-option" : ""
                    }`}
                    onClick={() => setOutputFormat(format.id)}
                  >
                    <div className="format-icon">
                      <Icon size={23} strokeWidth={1.6} />
                    </div>

                    <div className="format-content">
                      <div className="format-title">
                        <strong>{format.title}</strong>
                        {format.recommended && (
                          <span className="recommended">
                            Main output
                          </span>
                        )}
                      </div>
                      <p>
                        {format.id === "searchable_pdf" &&
                        selectedFile &&
                        selectedFile.type !== "application/pdf"
                          ? "Available for PDF uploads only."
                          : format.description}
                      </p>
                    </div>

                    <span className="selection-indicator">
                      {isSelected && <Check size={14} />}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          {message && (
            <div className="form-message" role="status">
              {message}
            </div>
          )}

          {progress && (
            <div className="form-message" role="status">
              {progress}
            </div>
          )}

          <div className="submit-section">
            <div className="privacy-note">
              <ShieldCheck size={16} />
              <span>Your document is processed in your workspace.</span>
            </div>

            <button
              type="submit"
              className="process-button"
              disabled={!selectedFile || isProcessing}
            >
              {isProcessing
                ? "Processing..."
                : outputFormat === "searchable_pdf"
                ? "Create searchable PDF"
                : outputFormat === "simple_pdf"
                ? "Create Simple PDF"
                : "Extract text"}
              {!isProcessing && <ArrowRight size={17} />}
            </button>
          </div>
        </form>

        <section className="how-section" id="how-it-works">
          <div className="how-heading">
            <BookOpen size={19} />
            <h2>Simple by design.</h2>
          </div>

          <div className="how-grid">
            <div>
              <span>01</span>
              <h3>Upload</h3>
              <p>Choose a scanned PDF or image from your device.</p>
            </div>

            <div>
              <span>02</span>
              <h3>Add a text layer</h3>
              <p>
                OCR adds selectable, searchable text while preserving the
                original PDF pages.
              </p>
            </div>

            <div>
              <span>03</span>
              <h3>Use your PDF</h3>
              <p>
                Select, copy, and search text. Highlighting depends on your
                PDF viewer.
              </p>
            </div>
          </div>
        </section>

        <section className="about-section" id="about">
          <h2>Why searchable PDFs?</h2>
          <p>
            Scanned PDFs often contain images of text rather than actual text.
            readablePDF uses OCR to add a text layer, allowing you to select,
            copy, search and work with the original document without changing
            its appearance.
          </p>
        </section>
      </main>

      <footer className="site-footer">
        <span>readablePDF</span>
        <span>Making scanned PDFs searchable.</span>
      </footer>
    </div>
  );
}

export default App;