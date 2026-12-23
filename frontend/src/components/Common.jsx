import React from 'react';
import { Link } from 'react-router-dom';
import { AlertCircle, AlertTriangle, ArrowRight } from 'lucide-react';
import { motion } from 'framer-motion';

export function EmptyAnalysisNotice() {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.97 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
      className="glass-panel rounded-2xl p-10 text-center max-w-xl mx-auto mt-12"
    >
      <div className="w-12 h-12 rounded-2xl bg-[#f6ebe7] border border-[#e3c7be] flex items-center justify-center mx-auto mb-4">
        <AlertCircle className="w-6 h-6 text-[#b44a2f]" />
      </div>
      <h2 className="text-xl font-bold text-[#141413]">No Active Research Analysis</h2>
      <p className="text-sm text-[#64625b] mt-2 mb-6 leading-relaxed">
        Submit a research idea to run all five stages of the Paper2Project pipeline — from Gemini
        decomposition through ML novelty prediction and roadmap generation.
      </p>
      <Link
        to="/input"
        className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] font-semibold text-sm transition-colors"
      >
        Start Research Idea <ArrowRight className="w-4 h-4" />
      </Link>
    </motion.div>
  );
}

export function ScoreBadge({ label, value, color = 'blue' }) {
  const palette = {
    blue: 'bg-[#f0f3f7] text-[#22344d] border-[#d3dce6]',
    teal: 'bg-[#e9f0ec] text-[#1f4e3d] border-[#c4d6cc]',
    amber: 'bg-[#f8f0df] text-[#7a5414] border-[#e6d2a7]',
    purple: 'bg-[#f2eef4] text-[#4c3556] border-[#d8cddc]',
    emerald: 'bg-[#e9f0ec] text-[#1f4e3d] border-[#c4d6cc]',
    rose: 'bg-[#f6ebe7] text-[#993d25] border-[#e3c7be]',
    slate: 'bg-[#efede8] text-[#4a4842] border-[#dcd9d0]',
  };
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md border text-[11px] font-mono ${
        palette[color] || palette.slate
      }`}
    >
      <span className="opacity-70">{label}:</span>
      <span className="font-semibold">{value}</span>
    </span>
  );
}

export function FallbackNotice({ warnings }) {
  if (!warnings || warnings.length === 0) return null;
  return (
    <div className="rounded-xl bg-[#fbf5e8] border border-[#e6d2a7] p-4 mb-5 text-xs text-[#6e4c11]">
      <div className="font-semibold flex items-center gap-2 mb-1.5 text-[#7a5414]">
        <AlertTriangle className="w-4 h-4 shrink-0" />
        System Notes &amp; Limitations
      </div>
      <ul className="list-disc list-inside space-y-1 leading-relaxed">
        {warnings.map((w, i) => (
          <li key={i}>{w}</li>
        ))}
      </ul>
    </div>
  );
}
