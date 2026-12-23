import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  Layers,
  Database,
  GitBranch,
  Brain,
  Map,
  CheckCircle2,
  AlertTriangle,
  History,
} from 'lucide-react';
import { api } from '../services/api';
import { usePipeline } from '../context/PipelineContext';
import { MagneticButton, Reveal, SplitWords } from '../components/MotionPrimitives';

const STAGES = [
  {
    num: '01',
    tag: 'LLM Decomposition',
    title: 'Idea Decomposition',
    desc: 'Breaks an unstructured research idea into Problem (P), Objectives (O), Methodology (M), Technical Concepts (T), and Implementation Features (F).',
    icon: Layers,
    accent: 'text-[#b44a2f] bg-[#f6ebe7] border-[#e3c7be]',
  },
  {
    num: '02',
    tag: 'Sentence-BERT + Hybrid',
    title: 'Hybrid Retrieval',
    desc: 'Encodes V_P..V_F and V_g, ranking OpenAlex, Semantic Scholar & arXiv via S_hybrid = α·S_sem + (1−α)·S_cit.',
    icon: Database,
    accent: 'text-[#22344d] bg-[#f0f3f7] border-[#d3dce6]',
  },
  {
    num: '03',
    tag: '1-Hop Citation Graph',
    title: 'Anchor Exploration',
    desc: 'Identifies top anchor papers, expands 1-hop references & citations, and computes co-citation overlap before re-ranking.',
    icon: GitBranch,
    accent: 'text-[#1f4e3d] bg-[#e9f0ec] border-[#c4d6cc]',
  },
  {
    num: '04',
    tag: 'RF / XGBoost ML',
    title: 'Novelty Prediction',
    desc: 'Extracts max/mean similarities (P, O, M, T, F) and citation density, predicting novelty with a trained supervised classifier.',
    icon: Brain,
    accent: 'text-[#7a5414] bg-[#f8f0df] border-[#e6d2a7]',
  },
  {
    num: '05',
    tag: 'Actionable Blueprint',
    title: 'Roadmap Generator',
    desc: 'Synthesizes research gap analysis, suggested approach, tech stack, system components, dev stages, and expected outcomes.',
    icon: Map,
    accent: 'text-[#4c3556] bg-[#f2eef4] border-[#d8cddc]',
  },
];

export default function HomePage() {
  const [health, setHealth] = useState(null);
  const [recent, setRecent] = useState([]);
  const { setAnalysis } = usePipeline();
  const navigate = useNavigate();

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
    api.listAnalyses(6).then(setRecent).catch(() => setRecent([]));
  }, []);

  const loadPrevious = async (id) => {
    try {
      const data = await api.getAnalysis(id);
      setAnalysis(data);
      navigate('/report');
    } catch {
      // ignore
    }
  };

  return (
    <div className="space-y-12 pb-12">
      {/* Editorial Hero */}
      <section className="pt-10 pb-8 md:pt-16 md:pb-12 border-b border-[#e4e1d9]">
        <div className="max-w-4xl">
          <Reveal delay={0.05}>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#efede8] border border-[#dcd9d0] text-[#4a4842] text-[11px] font-mono uppercase tracking-wider mb-6">
              <span className="w-1.5 h-1.5 rounded-full bg-[#b44a2f]" />
              Five-Stage Scholarly Research Pipeline
            </div>
          </Reveal>

          <h1 className="hero-title font-bold text-[#141413]">
            <SplitWords text="Turn raw research ideas into" delay={0.1} />{' '}
            <span className="font-serif italic font-normal text-[#b44a2f]">
              <SplitWords text="evidence-backed novelty & roadmaps." delay={0.32} />
            </span>
          </h1>

          <Reveal delay={0.5}>
            <p className="text-[#4f4d47] mt-6 text-base md:text-lg max-w-2xl leading-relaxed">
              Paper2Project decomposes unstructured research concepts, searches{' '}
              <span className="text-[#141413] font-semibold">10,000 indexed OpenAlex papers</span>{' '}
              using Sentence-BERT hybrid scoring, explores 1-hop citation relationships, predicts
              relative novelty via supervised ML, and drafts an implementation roadmap.
            </p>
          </Reveal>

          <Reveal delay={0.62} className="mt-8 flex flex-wrap items-center gap-3.5">
            <MagneticButton>
              <Link
                to="/input"
                className="inline-flex items-center gap-2.5 px-7 py-3.5 rounded-xl bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] font-semibold text-sm transition-colors"
              >
                Start Research Analysis <ArrowRight className="w-4 h-4" />
              </Link>
            </MagneticButton>
            <Link
              to="/report"
              className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl glass-panel hover:border-[#b44a2f]/40 text-[#141413] text-sm font-medium transition-colors"
            >
              Inspect Latest Report
            </Link>
          </Reveal>
        </div>
      </section>

      {/* Live System Telemetry */}
      <Reveal delay={0.18}>
        <section className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="glass-panel glass-panel-hover rounded-2xl p-5">
            <div className="text-[11px] font-mono uppercase tracking-wider text-[#64625b]">
              Scholarly Corpus
            </div>
            <div className="font-display text-3xl font-bold text-[#141413] mt-2">
              {health?.corpus?.total_papers != null
                ? health.corpus.total_papers.toLocaleString()
                : '—'}
            </div>
            <div className="text-xs text-[#64625b] mt-1">Unique papers · 4 domains</div>
          </div>

          <div className="glass-panel glass-panel-hover rounded-2xl p-5">
            <div className="text-[11px] font-mono uppercase tracking-wider text-[#64625b]">
              Vector Index
            </div>
            <div className="font-display text-3xl font-bold text-[#1f4e3d] mt-2">
              {health?.vector_index?.numpy_index_count != null
                ? health.vector_index.numpy_index_count.toLocaleString()
                : '—'}
            </div>
            <div className="text-xs text-[#64625b] mt-1">
              ChromaDB: {health?.vector_index?.chromadb_count ?? '—'} vectors (384-d)
            </div>
          </div>

          <div className="glass-panel glass-panel-hover rounded-2xl p-5">
            <div className="text-[11px] font-mono uppercase tracking-wider text-[#64625b]">
              ML Novelty Model
            </div>
            <div className="flex items-center gap-2 mt-2">
              {health?.novelty_model?.loaded ? (
                <CheckCircle2 className="w-5 h-5 text-[#1f4e3d] shrink-0" />
              ) : (
                <AlertTriangle className="w-5 h-5 text-[#b44a2f] shrink-0" />
              )}
              <span className="font-display text-2xl font-bold text-[#141413] truncate">
                {health?.novelty_model?.loaded ? health.novelty_model.model_name : 'Offline'}
              </span>
            </div>
            <div className="text-xs text-[#64625b] mt-1 font-mono">
              {health?.novelty_model?.test_macro_f1 != null
                ? `Test Macro-F1: ${(health.novelty_model.test_macro_f1 * 100).toFixed(1)}%`
                : 'Run train_novelty_models.py'}
            </div>
          </div>

          <div className="glass-panel glass-panel-hover rounded-2xl p-5">
            <div className="text-[11px] font-mono uppercase tracking-wider text-[#64625b]">
              LLM Engine
            </div>
            <div className="flex items-center gap-2 mt-2">
              <span
                className={`w-2 h-2 rounded-full ${
                  health?.llm?.configured ? 'bg-[#1f4e3d]' : 'bg-[#b44a2f]'
                }`}
              />
              <span className="font-display text-2xl font-bold text-[#141413] capitalize truncate">
                {health?.llm?.provider ? health.llm.provider.replace('_', ' ') : 'Checking'}
              </span>
            </div>
            <div className="text-xs text-[#64625b] mt-1 font-mono truncate">
              {health?.llm?.model || 'Configure in .env'}
            </div>
          </div>
        </section>
      </Reveal>

      {/* Architecture */}
      <section>
        <div className="mb-6">
          <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
            System Architecture
          </div>
          <h2 className="text-2xl md:text-3xl font-bold text-[#141413] mt-1">
            Five Connected Research Stages
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
          {STAGES.map((st, idx) => {
            const Icon = st.icon;
            return (
              <motion.div
                key={st.num}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true, amount: 0.2 }}
                transition={{ duration: 0.42, delay: idx * 0.06, ease: [0.22, 1, 0.36, 1] }}
                className="glass-panel glass-panel-hover rounded-2xl p-5 flex flex-col"
              >
                <div className="flex items-center justify-between mb-4">
                  <div className={`w-9 h-9 rounded-lg border flex items-center justify-center ${st.accent}`}>
                    <Icon className="w-4 h-4" />
                  </div>
                  <span className="font-mono text-xs font-semibold text-[#8a8880]">{st.num}</span>
                </div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-[#64625b]">
                  {st.tag}
                </div>
                <h3 className="text-base font-bold text-[#141413] mt-1">{st.title}</h3>
                <p className="text-xs text-[#4f4d47] mt-2 leading-relaxed">{st.desc}</p>
              </motion.div>
            );
          })}
        </div>
      </section>

      {/* Recent analyses */}
      {recent.length > 0 && (
        <section className="glass-panel rounded-2xl p-6">
          <div className="flex items-center gap-2 mb-4">
            <History className="w-4 h-4 text-[#b44a2f]" />
            <h2 className="text-base font-bold text-[#141413]">Recent Pipeline Runs</h2>
          </div>
          <div className="divide-y divide-[#efede8]">
            {recent.map((item) => (
              <button
                key={item.analysis_id}
                onClick={() => loadPrevious(item.analysis_id)}
                className="w-full py-3.5 flex items-center justify-between text-left hover:bg-[#f8f7f4] px-3 rounded-xl transition-colors group"
              >
                <div className="min-w-0 pr-4">
                  <div className="text-sm font-semibold text-[#141413] group-hover:text-[#b44a2f] transition-colors truncate">
                    {item.title || 'Untitled Research Idea'}
                  </div>
                  <div className="text-xs text-[#64625b] truncate mt-0.5">{item.idea_preview}</div>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  {item.novelty_label && (
                    <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-[#efede8] text-[#373632] border border-[#dcd9d0]">
                      {item.novelty_label} · {item.novelty_score}
                    </span>
                  )}
                  <ArrowRight className="w-4 h-4 text-[#8a8880] group-hover:text-[#b44a2f] group-hover:translate-x-0.5 transition-all" />
                </div>
              </button>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
