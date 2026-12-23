import React, { createContext, useContext, useState } from 'react';

const PipelineContext = createContext(null);

export function PipelineProvider({ children }) {
  const [analysis, setAnalysis] = useState(() => {
    try {
      const saved = sessionStorage.getItem('p2p_latest_analysis');
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const saveAnalysis = (data) => {
    setAnalysis(data);
    try {
      if (data) {
        sessionStorage.setItem('p2p_latest_analysis', JSON.stringify(data));
      } else {
        sessionStorage.removeItem('p2p_latest_analysis');
      }
    } catch {
      // ignore storage quota errors
    }
  };

  return (
    <PipelineContext.Provider
      value={{ analysis, setAnalysis: saveAnalysis, loading, setLoading, error, setError }}
    >
      {children}
    </PipelineContext.Provider>
  );
}

export function usePipeline() {
  const ctx = useContext(PipelineContext);
  if (!ctx) throw new Error('usePipeline must be used inside PipelineProvider');
  return ctx;
}
