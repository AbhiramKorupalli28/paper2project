import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { Sparkles, Loader2, SlidersHorizontal, AlertCircle } from 'lucide-react';
import { api } from '../services/api';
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

  const { setAnalysis, loading, setLoading, error, setError } = usePipeline();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (ideaText.trim().length < 15) {
      setError('Please enter a research idea description of at least 15 characters.');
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
          Describe your problem, proposed methodology, technical concepts, and desired features. All
          five stages execute sequentially against real scholarly literature and the trained ML model.
        </p>
      </Reveal>

      <Reveal delay={0.08}>
        <form onSubmit={handleSubmit} className="glass-panel rounded-2xl p-6 md:p-8 space-y-6">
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
              <span>{ideaText.trim().split(/\s+/).filter(Boolean).length} words</span>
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
                disabled={loading}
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
