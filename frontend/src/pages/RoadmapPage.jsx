import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, CheckCircle2, Cpu, Layers, Calendar, Target } from 'lucide-react';
import { usePipeline } from '../context/PipelineContext';
import { EmptyAnalysisNotice, FallbackNotice, ScoreBadge } from '../components/Common';
import { MagneticButton, Reveal } from '../components/MotionPrimitives';
import RoadmapDiagram from '../components/RoadmapDiagram';

export default function RoadmapPage() {
  const { analysis } = usePipeline();
  if (!analysis) return <EmptyAnalysisNotice />;
  const rm = analysis.roadmap;

  return (
    <div className="space-y-6 pb-10">
      <Reveal className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
            Stage 05 · Execution Blueprint
          </div>
          <h1 className="page-title font-bold text-[#141413] mt-1">Implementation Roadmap</h1>
          <p className="text-sm text-[#4f4d47] mt-1">
            Structured plan synthesized from retrieved literature, anchor papers, and ML novelty prediction.
          </p>
        </div>
        <ScoreBadge
          label="Engine"
          value={rm.generation_mode}
          color={rm.generation_mode === 'nlp_fallback' ? 'amber' : 'emerald'}
        />
      </Reveal>

      <FallbackNotice warnings={rm.warnings} />

      <Reveal delay={0.04}>
        <RoadmapDiagram
          title={analysis.title}
          stages={rm.development_stages || []}
          components={rm.system_components || []}
          techStack={rm.technology_stack || {}}
        />
      </Reveal>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Reveal delay={0.05} className="glass-panel rounded-2xl p-6">
          <h2 className="text-xs font-mono uppercase tracking-wider text-[#b44a2f] mb-3">
            A · Research Gap Analysis
          </h2>
          <p className="text-sm text-[#373632] leading-relaxed whitespace-pre-wrap">
            {rm.research_gap_analysis}
          </p>
        </Reveal>
        <Reveal delay={0.1} className="glass-panel rounded-2xl p-6">
          <h2 className="text-xs font-mono uppercase tracking-wider text-[#1f4e3d] mb-3">
            B · Suggested Research Approach
          </h2>
          <p className="text-sm text-[#373632] leading-relaxed whitespace-pre-wrap">
            {rm.suggested_approach}
          </p>
        </Reveal>
      </div>

      <Reveal delay={0.14} className="glass-panel rounded-2xl p-6">
        <div className="flex items-center gap-2 mb-4">
          <Cpu className="w-4 h-4 text-[#22344d]" />
          <h2 className="text-base font-bold text-[#141413]">C. Recommended Technology Stack</h2>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {Object.entries(rm.technology_stack || {}).map(([cat, items]) => (
            <div key={cat} className="bg-[#f8f7f4] border border-[#e4e1d9] rounded-xl p-4">
              <div className="text-xs font-mono uppercase tracking-wider text-[#373632] mb-2.5">{cat}</div>
              <div className="flex flex-wrap gap-1.5">
                {(items || []).map((item, idx) => (
                  <span
                    key={idx}
                    className="px-2.5 py-1 rounded-md bg-white border border-[#dcd9d0] text-[11px] font-mono text-[#373632]"
                  >
                    {item}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </Reveal>

      <Reveal delay={0.18} className="glass-panel rounded-2xl p-6">
        <div className="flex items-center gap-2 mb-4">
          <Layers className="w-4 h-4 text-[#1f4e3d]" />
          <h2 className="text-base font-bold text-[#141413]">D. System Components</h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(rm.system_components || []).map((c, idx) => (
            <div key={idx} className="border border-[#e4e1d9] rounded-xl p-4 bg-[#f8f7f4]">
              <div className="text-sm font-bold text-[#141413]">{c.name}</div>
              <div className="text-xs text-[#4f4d47] mt-1.5 leading-relaxed">{c.responsibility}</div>
            </div>
          ))}
        </div>
      </Reveal>

      <Reveal delay={0.22} className="glass-panel rounded-2xl p-6">
        <div className="flex items-center gap-2 mb-5">
          <Calendar className="w-4 h-4 text-[#b44a2f]" />
          <h2 className="text-base font-bold text-[#141413]">E. Development Stages</h2>
        </div>
        <div className="space-y-4">
          {(rm.development_stages || []).map((st, idx) => (
            <motion.div
              key={idx}
              initial={{ opacity: 0, x: -10 }}
              whileInView={{ opacity: 1, x: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.35, delay: idx * 0.05 }}
              className="border-l-2 border-[#b44a2f] pl-5 py-3 bg-[#f8f7f4] rounded-r-xl pr-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-[#141413]">{st.stage}</h3>
                {st.duration && (
                  <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-[#efede8] text-[#373632] border border-[#dcd9d0]">
                    {st.duration}
                  </span>
                )}
              </div>
              <ul className="list-disc list-inside text-xs text-[#373632] mt-2.5 space-y-1">
                {(st.tasks || []).map((t, ti) => (
                  <li key={ti}>{t}</li>
                ))}
              </ul>
              {st.deliverable && (
                <div className="text-[11px] font-mono text-[#1f4e3d] mt-2.5">
                  Deliverable → {st.deliverable}
                </div>
              )}
            </motion.div>
          ))}
        </div>
      </Reveal>

      <Reveal delay={0.26} className="glass-panel rounded-2xl p-6">
        <div className="flex items-center gap-2 mb-4">
          <Target className="w-4 h-4 text-[#1f4e3d]" />
          <h2 className="text-base font-bold text-[#141413]">F. Expected Outcomes</h2>
        </div>
        <ul className="space-y-2.5">
          {(rm.expected_outcomes || []).map((o, idx) => (
            <li key={idx} className="flex items-start gap-2.5 text-xs text-[#373632]">
              <CheckCircle2 className="w-4 h-4 text-[#1f4e3d] shrink-0 mt-0.5" />
              <span className="leading-relaxed">{o}</span>
            </li>
          ))}
        </ul>
      </Reveal>

      <div className="flex justify-end pt-2">
        <MagneticButton>
          <Link
            to="/report"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] text-sm font-semibold transition-colors"
          >
            Open Final Consolidated Report <ArrowRight className="w-4 h-4" />
          </Link>
        </MagneticButton>
      </div>
    </div>
  );
}
