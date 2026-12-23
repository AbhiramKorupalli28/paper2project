import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, Layers, Target, Wrench, Cpu, ListChecks } from 'lucide-react';
import { usePipeline } from '../context/PipelineContext';
import { EmptyAnalysisNotice, FallbackNotice, ScoreBadge } from '../components/Common';
import { MagneticButton, Reveal } from '../components/MotionPrimitives';

const CARDS = [
  { key: 'problem_statement', code: 'P', title: 'Problem Statement', icon: Layers, accent: 'bg-[#f6ebe7] border-[#e3c7be] text-[#b44a2f]' },
  { key: 'objectives', code: 'O', title: 'Objectives', icon: Target, accent: 'bg-[#e9f0ec] border-[#c4d6cc] text-[#1f4e3d]' },
  { key: 'methodology', code: 'M', title: 'Methodology', icon: Wrench, accent: 'bg-[#f0f3f7] border-[#d3dce6] text-[#22344d]' },
  { key: 'technical_concepts', code: 'T', title: 'Technical Concepts', icon: Cpu, accent: 'bg-[#f8f0df] border-[#e6d2a7] text-[#7a5414]' },
  { key: 'implementation_features', code: 'F', title: 'Implementation Features', icon: ListChecks, accent: 'bg-[#f2eef4] border-[#d8cddc] text-[#4c3556]' },
];

export default function DecompositionPage() {
  const { analysis } = usePipeline();
  if (!analysis) return <EmptyAnalysisNotice />;
  const dec = analysis.decomposition;

  return (
    <div className="space-y-6 pb-10">
      <Reveal className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
            Stage 01 · Structured Extraction
          </div>
          <h1 className="page-title font-bold text-[#141413] mt-1">Idea Decomposition</h1>
          <p className="text-sm text-[#4f4d47] mt-1">
            Five-component representation for <span className="text-[#141413] font-semibold">{analysis.title}</span>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <ScoreBadge label="Domain" value={dec.domain_estimate} color="teal" />
          <ScoreBadge
            label="Engine"
            value={dec.generation_mode}
            color={dec.generation_mode === 'nlp_fallback' ? 'amber' : 'emerald'}
          />
        </div>
      </Reveal>

      <FallbackNotice warnings={dec.warnings} />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {CARDS.map(({ key, code, title, icon: Icon, accent }, i) => (
          <motion.div
            key={key}
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.38, delay: i * 0.055, ease: [0.22, 1, 0.36, 1] }}
            className={`glass-panel glass-panel-hover rounded-2xl p-6 ${i === 4 ? 'md:col-span-2' : ''}`}
          >
            <div className="flex items-center gap-3 mb-3">
              <div className={`w-9 h-9 rounded-lg border flex items-center justify-center font-mono font-bold text-xs ${accent}`}>
                {code}
              </div>
              <Icon className="w-4 h-4 text-[#64625b]" />
              <h2 className="text-base font-bold text-[#141413]">{title}</h2>
            </div>
            <p className="text-sm text-[#373632] leading-relaxed whitespace-pre-wrap">{dec[key]}</p>
          </motion.div>
        ))}
      </div>

      {dec.keywords?.length > 0 && (
        <Reveal delay={0.28} className="glass-panel rounded-2xl p-6">
          <h3 className="text-[11px] font-mono uppercase tracking-[0.2em] text-[#64625b] mb-3">
            Extracted Technical Concepts &amp; Query Keywords
          </h3>
          <div className="flex flex-wrap gap-2">
            {dec.keywords.map((kw, idx) => (
              <span
                key={idx}
                className="px-3 py-1 rounded-full bg-[#efede8] text-[#373632] text-xs font-mono border border-[#dcd9d0]"
              >
                {kw}
              </span>
            ))}
          </div>
        </Reveal>
      )}

      <div className="flex justify-end pt-2">
        <MagneticButton>
          <Link
            to="/retrieval"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] text-sm font-semibold transition-colors"
          >
            Explore Literature &amp; Anchors <ArrowRight className="w-4 h-4" />
          </Link>
        </MagneticButton>
      </div>
    </div>
  );
}
