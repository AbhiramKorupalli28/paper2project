import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from 'recharts';
import { ArrowRight, Brain, AlertTriangle, ShieldAlert } from 'lucide-react';
import { usePipeline } from '../context/PipelineContext';
import { EmptyAnalysisNotice, ScoreBadge } from '../components/Common';
import { MagneticButton, Reveal } from '../components/MotionPrimitives';

export default function NoveltyPage() {
  const { analysis } = usePipeline();
  if (!analysis) return <EmptyAnalysisNotice />;
  const nov = analysis.novelty_analysis;
  const pred = nov.prediction;
  const feats = nov.features;

  const chartData = (nov.component_similarities || []).map((c) => ({
    name: `${c.component} (${c.label.split(' ')[0]})`,
    'Max Similarity': Number(c.max_similarity.toFixed(3)),
    'Mean Similarity': Number(c.mean_similarity.toFixed(3)),
    'Novelty Signal': Number(c.novelty_signal.toFixed(3)),
  }));

  const sevStyle = {
    high: 'bg-[#e9f0ec] border-[#c4d6cc] text-[#1f4e3d]',
    moderate: 'bg-[#fbf5e8] border-[#e6d2a7] text-[#6e4c11]',
    low: 'bg-[#f8f7f4] border-[#dcd9d0] text-[#373632]',
  };

  return (
    <div className="space-y-6 pb-10">
      <Reveal>
        <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
          Stages 04A &amp; 04B · Supervised ML Evaluation
        </div>
        <h1 className="page-title font-bold text-[#141413] mt-1">
          Component Similarity &amp; Novelty Prediction
        </h1>
        <p className="text-sm text-[#4f4d47] mt-1">
          Predicted directly by the trained <strong className="text-[#141413]">{pred.model_name}</strong> classifier
          using Sentence-BERT component similarities and citation density.
        </p>
      </Reveal>

      <Reveal delay={0.08} className="glass-panel rounded-2xl p-6 md:p-8 grid grid-cols-1 md:grid-cols-3 gap-8 items-center">
        <div className="md:col-span-2 space-y-3">
          <div className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-[#b44a2f]">
            <Brain className="w-4 h-4" /> Supervised ML Prediction
          </div>
          <div className="flex items-baseline gap-3 flex-wrap">
            <span className="font-display text-3xl md:text-4xl font-bold text-[#141413]">
              {pred.predicted_label}
            </span>
          </div>
          <div className="flex flex-wrap gap-2 pt-1">
            <ScoreBadge label="Score" value={`${pred.novelty_score.toFixed(1)} / 100`} color="teal" />
            <ScoreBadge label="Model" value={pred.model_name} color="purple" />
            <ScoreBadge label="Version" value={`v${pred.model_version}`} color="slate" />
          </div>
          <p className="text-xs text-[#4f4d47]">
            Benchmark: <strong className="text-[#141413]">{pred.dataset_source}</strong>
          </p>
          <p className="text-xs text-[#6e4c11] bg-[#fbf5e8] border border-[#e6d2a7] rounded-xl px-3.5 py-2 inline-flex items-center gap-2">
            <ShieldAlert className="w-4 h-4 shrink-0 text-[#7a5414]" />
            {pred.disclaimer}
          </p>
        </div>

        <div className="space-y-3">
          <div className="text-[11px] font-mono uppercase tracking-wider text-[#64625b]">
            Class Probability Distribution
          </div>
          {Object.entries(pred.probabilities || {}).map(([label, prob], idx) => (
            <div key={label} className="space-y-1">
              <div className="flex justify-between text-xs text-[#373632]">
                <span className="truncate pr-2">{label}</span>
                <span className="font-mono font-semibold text-[#141413]">{(Number(prob) * 100).toFixed(1)}%</span>
              </div>
              <div className="w-full h-2 bg-[#efede8] rounded-full overflow-hidden">
                <motion.div
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: Math.min(1, Math.max(0, Number(prob))) }}
                  transition={{ duration: 0.65, delay: 0.12 + idx * 0.07, ease: [0.22, 1, 0.36, 1] }}
                  style={{ transformOrigin: 'left' }}
                  className="h-full w-full bg-[#b44a2f] rounded-full"
                />
              </div>
            </div>
          ))}
        </div>
      </Reveal>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b]">Citation Density</div>
          <div className="font-display text-2xl font-bold text-[#141413] mt-1">{feats.citation_density.toFixed(1)}</div>
          <div className="text-[11px] text-[#64625b]">avg citations / neighbor</div>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b]">Overall Max Sim</div>
          <div className="font-display text-2xl font-bold text-[#22344d] mt-1">{feats.overall_max_sim.toFixed(3)}</div>
          <div className="text-[11px] text-[#64625b] font-mono">mean: {feats.overall_mean_sim.toFixed(3)}</div>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b]">Mean Pub Year</div>
          <div className="font-display text-2xl font-bold text-[#141413] mt-1">{feats.avg_year.toFixed(1)}</div>
          <div className="text-[11px] text-[#64625b] font-mono">spread: {feats.year_spread.toFixed(0)} yrs</div>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b]">Neighbors Analyzed</div>
          <div className="font-display text-2xl font-bold text-[#1f4e3d] mt-1">{feats.corpus_neighbor_count}</div>
          <div className="text-[11px] text-[#64625b]">from Stages 2B &amp; 3</div>
        </div>
      </div>

      <Reveal delay={0.14} className="glass-panel rounded-2xl p-6">
        <h2 className="text-base font-bold text-[#141413] mb-5">
          Component-Level Similarity vs Novelty Signal (P, O, M, T, F)
        </h2>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 10, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e4e1d9" />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#4f4d47' }} axisLine={{ stroke: '#dcd9d0' }} />
              <YAxis domain={[0, 1]} tick={{ fontSize: 11, fill: '#4f4d47' }} axisLine={{ stroke: '#dcd9d0' }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#ffffff',
                  border: '1px solid #dcd9d0',
                  borderRadius: '10px',
                  fontSize: '12px',
                  color: '#141413',
                }}
              />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="Max Similarity" fill="#141413" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Mean Similarity" fill="#8a8880" radius={[4, 4, 0, 0]} />
              <Bar dataKey="Novelty Signal" fill="#b44a2f" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Reveal>

      <Reveal delay={0.18} className="glass-panel rounded-2xl p-6 space-y-4">
        <div className="flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-[#b44a2f]" />
          <h2 className="text-base font-bold text-[#141413]">Identified Research Gaps</h2>
        </div>
        <div className="space-y-3">
          {(nov.research_gaps || []).map((gap, i) => (
            <div key={i} className={`border rounded-xl p-4 text-xs ${sevStyle[gap.severity] || sevStyle.low}`}>
              <div className="flex items-center justify-between gap-2 mb-1.5">
                <span className="font-bold text-sm">{gap.component}</span>
                <span className="font-mono uppercase font-semibold text-[10px] px-2.5 py-0.5 rounded-full bg-white/70 border border-current/20">
                  {gap.severity} differentiation
                </span>
              </div>
              <p className="leading-relaxed">{gap.description}</p>
              <p className="mt-1.5 opacity-75 italic">{gap.evidence}</p>
            </div>
          ))}
        </div>
      </Reveal>

      <div className="flex justify-end pt-2">
        <MagneticButton>
          <Link
            to="/roadmap"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] text-sm font-semibold transition-colors"
          >
            View Implementation Roadmap <ArrowRight className="w-4 h-4" />
          </Link>
        </MagneticButton>
      </div>
    </div>
  );
}
