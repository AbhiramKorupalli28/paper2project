import React, { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Sparkles,
  Loader2,
  SlidersHorizontal,
  AlertCircle,
  UploadCloud,
  FileText,
  CheckCircle2,
  X,
  KeyRound,
} from 'lucide-react';
import { api, getAccessToken, setAccessToken } from '../services/api';
import { usePipeline } from '../context/PipelineContext';
import { MagneticButton, Reveal } from '../components/MotionPrimitives';

export default function IdeaInputPage() {
  const [title, setTitle] = useState('');
  const [ideaText, setIdeaText] = useState('');
  const [alpha, setAlpha] = useState(0.65);
  const [initialTopK, setInitialTopK] = useState(30);
  const [finalTopK, setFinalTopK] = useState(10);
  const [anchorCount, setAnchorCount] = useState(3);
  const [domainFilter, setDomainFilter] = useState('');
  const [enableLiveApis, setEnableLiveApis] = useState(true);
  const [showParams, setShowParams] = useState(false);

  const [pdfUploading, setPdfUploading] = useState(false);
  const [pdfMeta, setPdfMeta] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [tokenInput, setTokenInput] = useState(() => getAccessToken());
  const [showTokenBox, setShowTokenBox] = useState(() => Boolean(getAccessToken()));
  const fileInputRef = useRef(null);

  const { setAnalysis, loading, setLoading, error, setError } = usePipeline();
  const navigate = useNavigate();

  const processPdfFile = async (file) => {
    if (!file) return;
    setError('');
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Please upload a valid .pdf file.');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError('PDF file exceeds the 10 MB size limit.');
      return;
    }

    setPdfUploading(true);
    try {
      const extracted = await api.extractIdeaPdf(file);
      if (extracted.title) {
        setTitle(extracted.title);
      }
      setIdeaText(extracted.idea_text || '');
      setPdfMeta({
        filename: extracted.filename || file.name,
        page_count: extracted.page_count,
        word_count: extracted.word_count,
        truncated: extracted.truncated,
        warnings: extracted.warnings || [],
      });
    } catch (err) {
      if (err.status === 401 || /access token/i.test(err.message || '')) {
        setShowTokenBox(true);
      }
      setError(err.message || 'Could not extract text from PDF.');
    } finally {
      setPdfUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) processPdfFile(file);
  };

  const clearPdf = () => {
    setPdfMeta(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (ideaText.trim().length < 15) {
      setError('Please enter a research idea description of at least 15 characters (or upload a PDF).');
      return;
    }
    setLoading(true);
    try {
      const result = await api.runFullPipeline({
        title: title.trim(),
        idea_text: ideaText.trim(),
        alpha: Number(alpha),
        initial_top_k: Number(initialTopK),
        final_top_k: Number(finalTopK),
        anchor_count: Number(anchorCount),
        domain_filter: domainFilter || null,
        enable_live_apis: enableLiveApis,
      });
      setAnalysis(result);
      navigate('/decomposition');
    } catch (err) {
      if (err.status === 401 || /access token/i.test(err.message || '')) {
        setShowTokenBox(true);
      }
      setError(err.message || 'Pipeline execution failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto pb-12">
      <Reveal className="mb-7">
        <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
          Stage 0 · Pipeline Input
        </div>
        <h1 className="page-title font-bold text-[#141413] mt-1">Submit Your Research Idea</h1>
        <p className="text-sm text-[#4f4d47] mt-2 max-w-2xl">
          Type your idea directly or upload a <strong className="text-[#141413]">PDF proposal / abstract</strong> to
          extract it automatically. Review or edit the text before running all five stages.
        </p>
      </Reveal>

      <Reveal delay={0.08}>
        <form onSubmit={handleSubmit} className="glass-panel rounded-2xl p-6 md:p-8 space-y-6">
          {/* PDF Upload Dropzone */}
          <div>
            <label className="block text-xs font-mono uppercase tracking-wider text-[#373632] mb-2">
              Upload Idea as PDF <span className="text-[#8a8880] normal-case">(optional · max 10 MB)</span>
            </label>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              onChange={(e) => processPdfFile(e.target.files?.[0])}
              className="hidden"
            />
            <div
              role="button"
              tabIndex={0}
              onClick={() => !pdfUploading && fileInputRef.current?.click()}
              onKeyDown={(e) => {
                if ((e.key === 'Enter' || e.key === ' ') && !pdfUploading) {
                  e.preventDefault();
                  fileInputRef.current?.click();
                }
              }}
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
              className={`rounded-xl border-2 border-dashed px-5 py-6 text-center transition-colors cursor-pointer ${
                dragActive
                  ? 'border-[#b44a2f] bg-[#f6ebe7]/70'
                  : 'border-[#dcd9d0] bg-[#fcfbf9] hover:border-[#b44a2f]/60 hover:bg-[#f8f7f4]'
              }`}
            >
              {pdfUploading ? (
                <div className="flex flex-col items-center gap-2 text-sm text-[#373632]">
                  <Loader2 className="w-6 h-6 animate-spin text-[#b44a2f]" />
                  <span>Extracting text from PDF…</span>
                </div>
              ) : (
                <div className="flex flex-col items-center gap-1.5">
                  <div className="w-10 h-10 rounded-xl bg-[#efede8] border border-[#dcd9d0] flex items-center justify-center mb-1">
                    <UploadCloud className="w-5 h-5 text-[#b44a2f]" />
                  </div>
                  <div className="text-sm font-medium text-[#141413]">
                    Drop your research idea PDF here, or <span className="text-[#b44a2f] underline">browse</span>
                  </div>
                  <div className="text-[11px] font-mono text-[#64625b]">
                    Automatically extracts title &amp; text into the editable fields below
                  </div>
                </div>
              )}
            </div>

            {pdfMeta && (
              <div className="mt-3 rounded-xl bg-[#e9f0ec] border border-[#c4d6cc] p-3.5 text-xs text-[#1f4e3d]">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <CheckCircle2 className="w-4 h-4 shrink-0" />
                    <FileText className="w-4 h-4 shrink-0 opacity-75" />
                    <span className="font-semibold truncate">{pdfMeta.filename}</span>
                    <span className="font-mono text-[11px] opacity-80 shrink-0">
                      · {pdfMeta.page_count} {pdfMeta.page_count === 1 ? 'page' : 'pages'} · {pdfMeta.word_count} words
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={clearPdf}
                    className="p-0.5 rounded hover:bg-black/10 transition-colors shrink-0"
                    title="Dismiss PDF notice"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
                {pdfMeta.warnings?.length > 0 && (
                  <ul className="mt-2 list-disc list-inside space-y-0.5 text-[#6e4c11]">
                    {pdfMeta.warnings.map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>

          <div className="flex items-center gap-3 text-[11px] font-mono uppercase tracking-widest text-[#8a8880]">
            <div className="h-px flex-1 bg-[#e4e1d9]" />
            <span>or type / edit below</span>
            <div className="h-px flex-1 bg-[#e4e1d9]" />
          </div>

          <div>
            <label className="block text-xs font-mono uppercase tracking-wider text-[#373632] mb-2">
              Research Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Hybrid Graph-Transformer Framework for Early Sepsis Risk Prediction"
              className="w-full px-4 py-3 rounded-xl bg-[#fcfbf9] border border-[#dcd9d0] text-[#141413] placeholder:text-[#8a8880] text-sm focus:outline-none focus:border-[#b44a2f] focus:ring-2 focus:ring-[#b44a2f]/15 transition-all"
            />
          </div>

          <div>
            <label className="block text-xs font-mono uppercase tracking-wider text-[#373632] mb-2">
              Detailed Research Idea <span className="text-[#b44a2f]">*</span>
            </label>
            <textarea
              rows={8}
              required
              value={ideaText}
              onChange={(e) => setIdeaText(e.target.value)}
              placeholder="Describe the research problem, objectives, methodology/models, technical concepts, datasets, and expected implementation features..."
              className="w-full px-4 py-3 rounded-xl bg-[#fcfbf9] border border-[#dcd9d0] text-[#141413] placeholder:text-[#8a8880] text-sm leading-relaxed focus:outline-none focus:border-[#b44a2f] focus:ring-2 focus:ring-[#b44a2f]/15 transition-all"
            />
            <div className="flex justify-between text-[11px] font-mono text-[#64625b] mt-1.5">
              <span>More technical detail yields sharper P/O/M/T/F decomposition.</span>
              <span>{ideaText.trim().split(/\s+/).filter(Boolean).length} words · {ideaText.length}/6000 chars</span>
            </div>
          </div>

          <div className="border-t border-[#e4e1d9] pt-4">
            <button
              type="button"
              onClick={() => setShowParams(!showParams)}
              className="flex items-center gap-2 text-xs font-mono text-[#373632] hover:text-[#b44a2f] transition-colors"
            >
              <SlidersHorizontal className="w-4 h-4 text-[#b44a2f]" />
              {showParams ? 'Hide' : 'Configure'} Hybrid Retrieval &amp; Anchor Parameters
            </button>

            <AnimatePresence>
              {showParams && (
                <motion.div
                  initial={{ opacity: 0, y: -8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.22 }}
                  className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4 bg-[#f8f7f4] p-5 rounded-xl border border-[#e4e1d9]"
                >
                  <div>
                    <label className="flex justify-between text-xs font-medium text-[#373632] mb-1.5">
                      <span>Weight α (Semantic vs Citation)</span>
                      <span className="font-mono font-bold text-[#b44a2f]">{alpha.toFixed(2)}</span>
                    </label>
                    <input
                      type="range"
                      min="0"
                      max="1"
                      step="0.05"
                      value={alpha}
                      onChange={(e) => setAlpha(parseFloat(e.target.value))}
                      className="w-full accent-[#b44a2f]"
                    />
                    <p className="text-[11px] font-mono text-[#64625b] mt-1">
                      S_hybrid = {alpha.toFixed(2)}·S_sem + {(1 - alpha).toFixed(2)}·S_cit
                    </p>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#373632] mb-1.5">
                      Domain Filter
                    </label>
                    <select
                      value={domainFilter}
                      onChange={(e) => setDomainFilter(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-white border border-[#dcd9d0] text-[#141413] text-xs focus:outline-none focus:border-[#b44a2f]"
                    >
                      <option value="">All Domains</option>
                      <option value="Physical Sciences">Physical Sciences</option>
                      <option value="Health Sciences">Health Sciences</option>
                      <option value="Life Sciences">Life Sciences</option>
                      <option value="Social Sciences">Social Sciences</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#373632] mb-1.5">
                      Initial Candidate Pool (Top-K)
                    </label>
                    <input
                      type="number"
                      min={10}
                      max={100}
                      value={initialTopK}
                      onChange={(e) => setInitialTopK(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-white border border-[#dcd9d0] text-[#141413] text-xs focus:outline-none focus:border-[#b44a2f]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#373632] mb-1.5">
                      Final Displayed Papers
                    </label>
                    <input
                      type="number"
                      min={3}
                      max={30}
                      value={finalTopK}
                      onChange={(e) => setFinalTopK(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-white border border-[#dcd9d0] text-[#141413] text-xs focus:outline-none focus:border-[#b44a2f]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-[#373632] mb-1.5">
                      Anchor Papers (1-Hop Expansion)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={5}
                      value={anchorCount}
                      onChange={(e) => setAnchorCount(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-white border border-[#dcd9d0] text-[#141413] text-xs focus:outline-none focus:border-[#b44a2f]"
                    />
                  </div>

                  <div className="flex items-center gap-2.5 pt-5">
                    <input
                      id="liveApis"
                      type="checkbox"
                      checked={enableLiveApis}
                      onChange={(e) => setEnableLiveApis(e.target.checked)}
                      className="rounded accent-[#b44a2f] w-4 h-4"
                    />
                    <label htmlFor="liveApis" className="text-xs text-[#373632]">
                      Enable live OpenAlex / arXiv / Semantic Scholar expansion
                    </label>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {showTokenBox && (
            <div className="rounded-xl bg-[#fbf5e8] border border-[#e6d2a7] p-4 space-y-2">
              <label className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-[#7a5414]">
                <KeyRound className="w-3.5 h-3.5" />
                Backend Access Token (P2P_ACCESS_TOKEN)
              </label>
              <div className="flex gap-2">
                <input
                  type="password"
                  value={tokenInput}
                  onChange={(e) => {
                    setTokenInput(e.target.value);
                    setAccessToken(e.target.value);
                  }}
                  placeholder="Paste P2P_ACCESS_TOKEN here (saved in browser)"
                  className="flex-1 px-3 py-2 rounded-lg bg-white border border-[#dcd9d0] text-xs font-mono text-[#141413] focus:outline-none focus:border-[#b44a2f]"
                />
                {tokenInput && (
                  <button
                    type="button"
                    onClick={() => {
                      setTokenInput('');
                      setAccessToken('');
                    }}
                    className="px-3 py-2 rounded-lg bg-[#efede8] text-xs font-mono text-[#4a4842] hover:bg-[#e2dfd7]"
                  >
                    Clear
                  </button>
                )}
              </div>
              <p className="text-[11px] text-[#6e4c11]">
                Sent as <code className="font-mono">Authorization: Bearer</code> &amp;{' '}
                <code className="font-mono">X-Access-Token</code>. You can also open this page with{' '}
                <code className="font-mono">?token=YOUR_TOKEN</code>.
              </p>
            </div>
          )}

          {error && (
            <div className="bg-[#f6ebe7] border border-[#e3c7be] rounded-xl p-3.5 text-xs text-[#993d25] flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-[#b44a2f]" />
              <span>{error}</span>
            </div>
          )}

          <div className="flex justify-end pt-2">
            <MagneticButton>
              <button
                type="submit"
                disabled={loading || pdfUploading}
                className="inline-flex items-center gap-2.5 px-7 py-3 rounded-xl bg-[#141413] hover:bg-[#2a2926] disabled:opacity-60 text-[#f8f7f4] text-sm font-semibold transition-colors"
              >
                {loading ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Executing 5-Stage Pipeline...
                  </>
                ) : (
                  <>
                    <Sparkles className="w-4 h-4 text-[#f3a68f]" />
                    Submit &amp; Analyze Idea
                  </>
                )}
              </button>
            </MagneticButton>
          </div>
        </form>
      </Reveal>
    </div>
  );
}
