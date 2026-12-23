import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { ArrowRight, ExternalLink, Anchor, GitBranch, Sparkles } from 'lucide-react';
import { usePipeline } from '../context/PipelineContext';
import { EmptyAnalysisNotice, FallbackNotice, ScoreBadge } from '../components/Common';
import { MagneticButton, Reveal } from '../components/MotionPrimitives';

function PaperCard({ paper, rank, index }) {
  const [expanded, setExpanded] = useState(false);
  const originStyle = {
    anchor: 'bg-[#f8f0df] text-[#7a5414] border-[#e6d2a7]',
    citation_expansion: 'bg-[#f2eef4] text-[#4c3556] border-[#d8cddc]',
    reference_expansion: 'bg-[#e9f0ec] text-[#1f4e3d] border-[#c4d6cc]',
    initial_retrieval: 'bg-[#efede8] text-[#4a4842] border-[#dcd9d0]',
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.32, delay: Math.min(index * 0.035, 0.28), ease: [0.22, 1, 0.36, 1] }}
      className="glass-panel glass-panel-hover rounded-2xl p-5"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          <div className="flex items-center flex-wrap gap-2 mb-1.5">
            {rank != null && (
              <span className="font-mono text-xs font-bold text-[#b44a2f]">#{String(rank).padStart(2, '0')}</span>
            )}
            <span
              className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border text-[10px] font-mono uppercase tracking-wider font-semibold ${
                originStyle[paper.origin] || originStyle.initial_retrieval
              }`}
            >
              {paper.is_anchor && <Anchor className="w-3 h-3" />}
              {paper.origin.replace(/_/g, ' ')}
            </span>
            {paper.domain && (
              <span className="text-[11px] font-mono text-[#64625b]">{paper.domain}</span>
            )}
            <span className="text-[10px] font-mono text-[#8a8880] uppercase">{paper.source}</span>
          </div>
          <h3 className="text-base font-bold text-[#141413] leading-snug">{paper.title}</h3>
          <div className="text-xs text-[#64625b] mt-1.5">
            {paper.authors?.length > 0 ? paper.authors.slice(0, 4).join(', ') : 'Authors unavailable'}
            {paper.authors?.length > 4 ? ' et al.' : ''}
            {paper.year ? ` · ${paper.year}` : ''}
            {paper.venue ? ` · ${paper.venue}` : ''}
          </div>
        </div>
        {paper.source_url && (
          <a
            href={paper.source_url}
            target="_blank"
            rel="noreferrer"
            className="shrink-0 p-2 rounded-xl bg-[#f8f7f4] border border-[#dcd9d0] text-[#64625b] hover:text-[#b44a2f] hover:border-[#b44a2f]/40 transition-colors"
            title="Open source paper"
          >
            <ExternalLink className="w-4 h-4" />
          </a>
        )}
      </div>

      <div className="flex flex-wrap gap-2 mt-4">
        <ScoreBadge label="S_sem" value={paper.semantic_score?.toFixed(3)} color="blue" />
        <ScoreBadge label="S_cit" value={paper.citation_score?.toFixed(3)} color="teal" />
        <ScoreBadge label="S_hybrid" value={paper.hybrid_score?.toFixed(3)} color="purple" />
        {paper.cocitation_score > 0 && (
          <ScoreBadge label="Co-cit" value={paper.cocitation_score?.toFixed(3)} color="amber" />
        )}
        <ScoreBadge label="Final" value={paper.final_score?.toFixed(3)} color="emerald" />
        <ScoreBadge
          label="Cites"
          value={paper.citation_count != null ? paper.citation_count : 'N/A'}
          color="slate"
        />
        {paper.doi && (
          <span className="text-[11px] font-mono text-[#64625b] self-center">DOI: {paper.doi}</span>
        )}
      </div>

      {paper.abstract && (
        <div className="mt-3 pt-3 border-t border-[#efede8]">
          <p className={`text-xs text-[#4f4d47] leading-relaxed ${expanded ? '' : 'line-clamp-2'}`}>
            {paper.abstract}
          </p>
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            className="text-[11px] font-mono font-semibold text-[#b44a2f] hover:underline mt-1"
          >
            {expanded ? 'Collapse abstract' : 'Read full abstract →'}
          </button>
        </div>
      )}
    </motion.div>
  );
}

export default function RetrievalPage() {
  const { analysis } = usePipeline();
  const [tab, setTab] = useState('final');

  if (!analysis) return <EmptyAnalysisNotice />;
  const ret = analysis.retrieval;
  const anc = analysis.anchor_exploration;

  const tabs = [
    { id: 'final', label: `Final Re-Ranked (${anc.final_ranked_papers?.length || 0})` },
    { id: 'initial', label: `Initial Retrieval (${ret.top_papers?.length || 0})` },
    { id: 'anchors', label: `Anchor Papers (${anc.anchor_papers?.length || 0})` },
    { id: 'discovered', label: `1-Hop Discovered (${anc.discovered_papers?.length || 0})` },
  ];

  const listMap = {
    final: anc.final_ranked_papers || [],
    initial: ret.top_papers || [],
    anchors: anc.anchor_papers || [],
    discovered: anc.discovered_papers || [],
  };
  const currentList = listMap[tab] || [];

  return (
    <div className="space-y-6 pb-10">
      <Reveal>
        <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
          Stages 02B &amp; 03 · Hybrid Retrieval &amp; Citation Graph
        </div>
        <h1 className="page-title font-bold text-[#141413] mt-1">
          Literature Retrieval &amp; Anchor Exploration
        </h1>
        <p className="text-sm text-[#4f4d47] mt-1.5 flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs bg-[#efede8] border border-[#dcd9d0] text-[#141413] px-2.5 py-1 rounded-lg">
            S_hybrid = {ret.alpha}·S_sem + {(1 - ret.alpha).toFixed(2)}·S_cit
          </span>
          <span>
            Searched <strong className="text-[#141413]">{ret.corpus_size_searched.toLocaleString()}</strong> papers
            {ret.live_api_added > 0 && ` (+${ret.live_api_added} live API candidates)`}
          </span>
        </p>
      </Reveal>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b]">Initial Pool</div>
          <div className="font-display text-2xl font-bold text-[#141413] mt-1">{ret.initial_candidates?.length || 0}</div>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b] flex items-center gap-1.5">
            <Anchor className="w-3.5 h-3.5 text-[#7a5414]" /> Anchors
          </div>
          <div className="font-display text-2xl font-bold text-[#7a5414] mt-1">{anc.anchor_papers?.length || 0}</div>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b] flex items-center gap-1.5">
            <GitBranch className="w-3.5 h-3.5 text-[#4c3556]" /> 1-Hop Discovered
          </div>
          <div className="font-display text-2xl font-bold text-[#4c3556] mt-1">{anc.discovered_papers?.length || 0}</div>
        </div>
        <div className="glass-panel rounded-2xl p-4">
          <div className="text-[11px] font-mono uppercase text-[#64625b]">Co-Citation Pairs</div>
          <div className="font-display text-2xl font-bold text-[#1f4e3d] mt-1">{anc.cocitation_pairs_count}</div>
        </div>
      </div>

      <FallbackNotice warnings={anc.limitations} />

      <div className="flex flex-wrap gap-2 border-b border-[#e4e1d9] pb-3">
        {tabs.map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 rounded-xl text-xs font-mono transition-colors ${
              tab === t.id
                ? 'bg-[#141413] text-[#f8f7f4]'
                : 'glass-panel text-[#4f4d47] hover:text-[#141413]'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="space-y-3">
        {currentList.length === 0 ? (
          <div className="glass-panel rounded-2xl p-10 text-center text-sm text-[#64625b]">
            No papers in this category for the current query.
          </div>
        ) : (
          currentList.map((paper, idx) => (
            <PaperCard key={`${tab}-${paper.paper_id}`} paper={paper} rank={idx + 1} index={idx} />
          ))
        )}
      </div>

      <div className="flex justify-end pt-2">
        <MagneticButton>
          <Link
            to="/novelty"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] text-sm font-semibold transition-colors"
          >
            <Sparkles className="w-4 h-4 text-[#f3a68f]" /> Inspect Novelty Analysis <ArrowRight className="w-4 h-4" />
          </Link>
        </MagneticButton>
      </div>
    </div>
  );
}
