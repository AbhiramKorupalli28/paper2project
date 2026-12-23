import React from 'react';
import { Download, Printer } from 'lucide-react';
import { usePipeline } from '../context/PipelineContext';
import { api } from '../services/api';
import { EmptyAnalysisNotice, ScoreBadge } from '../components/Common';
import { MagneticButton, Reveal } from '../components/MotionPrimitives';

export default function FinalReportPage() {
  const { analysis } = usePipeline();
  if (!analysis) return <EmptyAnalysisNotice />;

  const { decomposition: dec, retrieval: ret, anchor_exploration: anc, novelty_analysis: nov, roadmap: rm } = analysis;
  const pred = nov.prediction;
  const ranked = anc.final_ranked_papers || ret.top_papers || [];

  return (
    <div className="space-y-6 max-w-5xl mx-auto pb-12">
      <Reveal className="flex flex-wrap items-center justify-between gap-4 no-print">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
            Consolidated Output · Exportable Dossier
          </div>
          <h1 className="page-title font-bold text-[#141413] mt-1">Final Research Report</h1>
          <p className="text-xs font-mono text-[#64625b] mt-1">
            ID: {analysis.analysis_id} · {new Date(analysis.created_at).toLocaleString()}
          </p>
        </div>
        <div className="flex gap-2.5">
          <MagneticButton>
            <a
              href={api.pdfReportUrl(analysis.analysis_id)}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] text-xs font-semibold transition-colors"
            >
              <Download className="w-4 h-4" /> Export PDF
            </a>
          </MagneticButton>
          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl glass-panel hover:border-[#b44a2f]/40 text-[#141413] text-xs font-semibold transition-colors"
          >
            <Printer className="w-4 h-4" /> Print
          </button>
        </div>
      </Reveal>

      <article className="glass-panel rounded-2xl p-8 md:p-10 space-y-8">
        <header className="border-b border-[#e4e1d9] pb-6">
          <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f] mb-2">
            Paper2Project Consolidated Report
          </div>
          <h2 className="font-display text-2xl md:text-3xl font-bold text-[#141413]">{analysis.title}</h2>
          <p className="text-sm text-[#373632] mt-3 leading-relaxed">{analysis.idea_text}</p>
          <div className="flex flex-wrap gap-2 mt-5">
            <ScoreBadge label="ML Novelty" value={pred.predicted_label} color="teal" />
            <ScoreBadge label="Score" value={`${pred.novelty_score.toFixed(1)}/100`} color="blue" />
            <ScoreBadge label="Model" value={pred.model_name} color="purple" />
            <ScoreBadge label="Domain" value={dec.domain_estimate} color="slate" />
          </div>
        </header>

        <section>
          <h3 className="text-base font-bold text-[#141413] mb-3">1. Idea Decomposition (P, O, M, T, F)</h3>
          <dl className="space-y-2.5 text-xs text-[#373632] leading-relaxed">
            <div><dt className="font-mono font-semibold text-[#b44a2f] inline">P · Problem Statement: </dt><dd className="inline">{dec.problem_statement}</dd></div>
            <div><dt className="font-mono font-semibold text-[#1f4e3d] inline">O · Objectives: </dt><dd className="inline">{dec.objectives}</dd></div>
            <div><dt className="font-mono font-semibold text-[#22344d] inline">M · Methodology: </dt><dd className="inline">{dec.methodology}</dd></div>
            <div><dt className="font-mono font-semibold text-[#7a5414] inline">T · Technical Concepts: </dt><dd className="inline">{dec.technical_concepts}</dd></div>
            <div><dt className="font-mono font-semibold text-[#4c3556] inline">F · Implementation Features: </dt><dd className="inline">{dec.implementation_features}</dd></div>
          </dl>
        </section>

        <section>
          <h3 className="text-base font-bold text-[#141413] mb-2">2. Literature &amp; Anchor-Paper Analysis</h3>
          <p className="text-xs text-[#64625b] mb-4 font-mono">
            Corpus: {ret.corpus_size_searched.toLocaleString()} papers (α={ret.alpha}) · Anchors: {anc.anchor_papers?.length || 0} · 1-Hop: {anc.discovered_papers?.length || 0} · Co-citation pairs: {anc.cocitation_pairs_count}
          </p>
          <div className="overflow-x-auto rounded-xl border border-[#e4e1d9]">
            <table className="w-full text-xs">
              <thead className="bg-[#f8f7f4] text-[#373632] font-mono">
                <tr>
                  <th className="text-left p-2.5 border-b border-[#e4e1d9]">#</th>
                  <th className="text-left p-2.5 border-b border-[#e4e1d9]">Title</th>
                  <th className="text-left p-2.5 border-b border-[#e4e1d9]">Year</th>
                  <th className="text-right p-2.5 border-b border-[#e4e1d9]">Cites</th>
                  <th className="text-right p-2.5 border-b border-[#e4e1d9]">S_sem</th>
                  <th className="text-right p-2.5 border-b border-[#e4e1d9]">S_cit</th>
                  <th className="text-right p-2.5 border-b border-[#e4e1d9]">Final</th>
                  <th className="text-left p-2.5 border-b border-[#e4e1d9]">Origin</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#efede8]">
                {ranked.slice(0, 10).map((p, i) => (
                  <tr key={p.paper_id} className="hover:bg-[#f8f7f4]">
                    <td className="p-2.5 font-mono text-[#b44a2f]">{i + 1}</td>
                    <td className="p-2.5 font-medium text-[#141413]">{p.title}</td>
                    <td className="p-2.5 font-mono text-[#64625b]">{p.year || '-'}</td>
                    <td className="p-2.5 text-right font-mono text-[#373632]">{p.citation_count ?? '-'}</td>
                    <td className="p-2.5 text-right font-mono text-[#22344d]">{p.semantic_score?.toFixed(2)}</td>
                    <td className="p-2.5 text-right font-mono text-[#1f4e3d]">{p.citation_score?.toFixed(2)}</td>
                    <td className="p-2.5 text-right font-mono font-bold text-[#141413]">{p.final_score?.toFixed(2)}</td>
                    <td className="p-2.5 capitalize text-[#64625b]">{p.origin.replace(/_/g, ' ')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section>
          <h3 className="text-base font-bold text-[#141413] mb-2">3. Novelty Assessment &amp; Research Gaps</h3>
          <p className="text-xs text-[#373632] mb-3">
            <strong className="text-[#141413]">{pred.predicted_label}</strong> (calibrated score{' '}
            <span className="font-mono text-[#b44a2f]">{pred.novelty_score.toFixed(1)}/100</span>) from trained{' '}
            {pred.model_name} on {pred.dataset_source}. Citation density:{' '}
            <span className="font-mono text-[#141413]">{nov.features.citation_density.toFixed(1)}</span> citations/neighbor.
          </p>
          <ul className="space-y-1.5 text-xs text-[#373632] list-disc list-inside">
            {(nov.research_gaps || []).map((g, i) => (
              <li key={i}>
                <strong className="text-[#141413]">{g.component}</strong> [{g.severity}]: {g.description}
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h3 className="text-base font-bold text-[#141413] mb-2">4. Implementation Roadmap</h3>
          <p className="text-xs text-[#373632] mb-2">
            <strong className="text-[#b44a2f]">Gap Analysis:</strong> {rm.research_gap_analysis}
          </p>
          <p className="text-xs text-[#373632] mb-4">
            <strong className="text-[#1f4e3d]">Suggested Approach:</strong> {rm.suggested_approach}
          </p>
          <div className="space-y-2.5 text-xs text-[#373632]">
            {(rm.development_stages || []).map((st, i) => (
              <div key={i} className="bg-[#f8f7f4] border border-[#e4e1d9] rounded-xl p-3.5">
                <div className="font-bold text-[#141413]">
                  {st.stage} <span className="font-mono text-[#64625b] font-normal">({st.duration})</span>
                </div>
                <div className="mt-1 text-[#4f4d47]">{(st.tasks || []).join(' · ')}</div>
              </div>
            ))}
          </div>
        </section>

        <footer className="border-t border-[#e4e1d9] pt-4 text-[11px] font-mono text-[#64625b]">
          {pred.disclaimer}
        </footer>
      </article>
    </div>
  );
}
