import React, { useRef } from 'react';
import { Download } from 'lucide-react';

/**
 * Dynamic, publication-grade SVG Roadmap & System Architecture Diagram
 * generated strictly from the active analysis's actual stages & components.
 * Supports one-click SVG and high-DPI PNG download.
 */
export default function RoadmapDiagram({ title, stages = [], components = [], techStack = {} }) {
  const svgRef = useRef(null);

  const stageCount = Math.max(stages.length, 1);
  const colW = 240;
  const gap = 36;
  const padX = 36;
  const width = Math.max(980, padX * 2 + stageCount * colW + (stageCount - 1) * gap);

  const compCount = components.length;
  const compRows = Math.ceil(Math.max(compCount, 1) / 3);
  const timelineY = 108;
  const stageCardH = 190;
  const archStartY = timelineY + stageCardH + 74;
  const compH = 74;
  const compGapY = 16;
  const height = archStartY + compRows * compH + Math.max(0, compRows - 1) * compGapY + 72;

  const techSummary = Object.entries(techStack || {})
    .slice(0, 4)
    .map(([k, v]) => `${k}: ${(Array.isArray(v) ? v.slice(0, 3) : [v]).join(', ')}`)
    .join('   •   ');

  const wrapText = (text, maxChars = 32, maxLines = 3) => {
    const words = String(text || '').split(/\s+/);
    const lines = [];
    let cur = '';
    for (const w of words) {
      if ((cur + ' ' + w).trim().length <= maxChars) {
        cur = (cur + ' ' + w).trim();
      } else {
        if (cur) lines.push(cur);
        cur = w;
        if (lines.length === maxLines - 1) break;
      }
    }
    if (cur && lines.length < maxLines) lines.push(cur);
    return lines;
  };

  const handleDownloadSvg = () => {
    const svgEl = svgRef.current;
    if (!svgEl) return;
    const serializer = new XMLSerializer();
    const src = serializer.serializeToString(svgEl);
    const blob = new Blob([src], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `roadmap_diagram_${(title || 'project').toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 32)}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleDownloadPng = () => {
    const svgEl = svgRef.current;
    if (!svgEl) return;
    const serializer = new XMLSerializer();
    const src = serializer.serializeToString(svgEl);
    const svgBlob = new Blob([src], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(svgBlob);
    const img = new Image();
    img.onload = () => {
      const scale = 2;
      const canvas = document.createElement('canvas');
      canvas.width = width * scale;
      canvas.height = height * scale;
      const ctx = canvas.getContext('2d');
      ctx.fillStyle = '#f8f7f4';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      canvas.toBlob((blob) => {
        if (!blob) return;
        const pUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = pUrl;
        a.download = `roadmap_diagram_${(title || 'project').toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 32)}.png`;
        a.click();
        URL.revokeObjectURL(pUrl);
      }, 'image/png');
    };
    img.src = url;
  };

  const accents = ['#b44a2f', '#22344d', '#1f4e3d', '#7a5414', '#4c3556'];

  return (
    <div className="glass-panel rounded-2xl p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="text-[11px] font-mono uppercase tracking-[0.22em] text-[#b44a2f]">
            Generated Blueprint Diagram
          </div>
          <h2 className="text-base font-bold text-[#141413] mt-0.5">
            Visual Implementation Roadmap &amp; Architecture
          </h2>
        </div>
        <div className="flex gap-2 no-print">
          <button
            type="button"
            onClick={handleDownloadPng}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#141413] hover:bg-[#2a2926] text-[#f8f7f4] text-xs font-mono transition-colors"
          >
            <Download className="w-3.5 h-3.5" /> Download PNG
          </button>
          <button
            type="button"
            onClick={handleDownloadSvg}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#efede8] hover:bg-[#e2dfd7] text-[#141413] border border-[#dcd9d0] text-xs font-mono transition-colors"
          >
            <Download className="w-3.5 h-3.5" /> SVG
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-[#e4e1d9] bg-[#fcfbf9] p-2">
        <svg
          ref={svgRef}
          xmlns="http://www.w3.org/2000/svg"
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto min-w-[780px] block"
        >
          <defs>
            <marker id="rm-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#b44a2f" />
            </marker>
          </defs>

          {/* Background */}
          <rect x="0" y="0" width={width} height={height} fill="#f8f7f4" rx="12" />

          {/* Header */}
          <text x={padX} y="38" fill="#b44a2f" fontFamily="monospace" fontSize="11" fontWeight="700" letterSpacing="2">
            PAPER2PROJECT · IMPLEMENTATION ROADMAP DIAGRAM
          </text>
          <text x={padX} y="66" fill="#141413" fontFamily="sans-serif" fontSize="20" fontWeight="700">
            {(title || 'Research Project').slice(0, 72)}
          </text>
          <line x1={padX} y1="82" x2={width - padX} y2="82" stroke="#dcd9d0" strokeWidth="1" />

          {/* Development Stage Cards + Arrows */}
          {stages.map((st, idx) => {
            const x = padX + idx * (colW + gap);
            const y = timelineY;
            const accent = accents[idx % accents.length];
            const titleLines = wrapText(st.stage || `Stage ${idx + 1}`, 26, 2);
            const delivLines = wrapText(st.deliverable || '', 30, 2);
            const taskLines = (st.tasks || []).slice(0, 3);

            return (
              <g key={idx}>
                <rect
                  x={x}
                  y={y}
                  width={colW}
                  height={stageCardH}
                  rx="10"
                  fill="#ffffff"
                  stroke="#dcd9d0"
                  strokeWidth="1.2"
                />
                <rect x={x} y={y} width={colW} height="6" rx="3" fill={accent} />

                {/* Phase tag & duration */}
                <text x={x + 14} y={y + 26} fill={accent} fontFamily="monospace" fontSize="10" fontWeight="700">
                  PHASE 0{idx + 1}
                </text>
                {st.duration && (
                  <text
                    x={x + colW - 14}
                    y={y + 26}
                    textAnchor="end"
                    fill="#64625b"
                    fontFamily="monospace"
                    fontSize="10"
                  >
                    {String(st.duration).slice(0, 16)}
                  </text>
                )}

                {/* Stage Title */}
                {titleLines.map((ln, li) => (
                  <text
                    key={li}
                    x={x + 14}
                    y={y + 48 + li * 16}
                    fill="#141413"
                    fontFamily="sans-serif"
                    fontSize="13"
                    fontWeight="700"
                  >
                    {ln}
                  </text>
                ))}

                {/* Tasks */}
                {taskLines.map((t, ti) => (
                  <text
                    key={ti}
                    x={x + 14}
                    y={y + 92 + ti * 16}
                    fill="#4f4d47"
                    fontFamily="sans-serif"
                    fontSize="10"
                  >
                    • {String(t).slice(0, 34)}{String(t).length > 34 ? '…' : ''}
                  </text>
                ))}

                {/* Deliverable bar */}
                <rect x={x + 10} y={y + stageCardH - 42} width={colW - 20} height="32" rx="6" fill="#f8f7f4" stroke="#e4e1d9" />
                {delivLines.map((ln, di) => (
                  <text
                    key={di}
                    x={x + 18}
                    y={y + stageCardH - 27 + di * 11}
                    fill="#1f4e3d"
                    fontFamily="monospace"
                    fontSize="8.8"
                    fontWeight="600"
                  >
                    {ln}
                  </text>
                ))}

                {/* Connector arrow */}
                {idx < stages.length - 1 && (
                  <line
                    x1={x + colW + 4}
                    y1={y + stageCardH / 2}
                    x2={x + colW + gap - 6}
                    y2={y + stageCardH / 2}
                    stroke="#b44a2f"
                    strokeWidth="2"
                    markerEnd="url(#rm-arrow)"
                  />
                )}
              </g>
            );
          })}

          {/* System Components Layer */}
          <text x={padX} y={archStartY - 18} fill="#1f4e3d" fontFamily="monospace" fontSize="11" fontWeight="700" letterSpacing="1.8">
            SYSTEM ARCHITECTURE COMPONENTS
          </text>
          <line x1={padX} y1={archStartY - 8} x2={width - padX} y2={archStartY - 8} stroke="#dcd9d0" strokeWidth="1" />

          {components.map((c, idx) => {
            const cols = 3;
            const cGapX = 18;
            const cW = (width - padX * 2 - cGapX * (cols - 1)) / cols;
            const col = idx % cols;
            const row = Math.floor(idx / cols);
            const cx = padX + col * (cW + cGapX);
            const cy = archStartY + 8 + row * (compH + compGapY);
            const rLines = wrapText(c.responsibility || '', 44, 2);

            return (
              <g key={idx}>
                <rect x={cx} y={cy} width={cW} height={compH} rx="8" fill="#ffffff" stroke="#d4d0c6" strokeWidth="1" />
                <text x={cx + 14} y={cy + 24} fill="#141413" fontFamily="sans-serif" fontSize="12" fontWeight="700">
                  {String(c.name || `Component ${idx + 1}`).slice(0, 38)}
                </text>
                {rLines.map((ln, li) => (
                  <text key={li} x={cx + 14} y={cy + 42 + li * 13} fill="#64625b" fontFamily="sans-serif" fontSize="9.8">
                    {ln}
                  </text>
                ))}
              </g>
            );
          })}

          {/* Tech stack footer strip */}
          <rect x={padX} y={height - 46} width={width - padX * 2} height="28" rx="6" fill="#efede8" stroke="#dcd9d0" />
          <text x={padX + 12} y={height - 28} fill="#373632" fontFamily="monospace" fontSize="9.5">
            {techSummary.slice(0, 140)}
          </text>
        </svg>
      </div>
    </div>
  );
}
