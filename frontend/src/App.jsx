import React from 'react';
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AnimatePresence } from 'framer-motion';
import { PipelineProvider } from './context/PipelineContext';
import Layout from './components/Layout';
import { PageTransition } from './components/MotionPrimitives';
import HomePage from './pages/HomePage';
import IdeaInputPage from './pages/IdeaInputPage';
import DecompositionPage from './pages/DecompositionPage';
import RetrievalPage from './pages/RetrievalPage';
import NoveltyPage from './pages/NoveltyPage';
import RoadmapPage from './pages/RoadmapPage';
import FinalReportPage from './pages/FinalReportPage';

function AnimatedRoutes() {
  const location = useLocation();
  return (
    <AnimatePresence mode="wait">
      <Routes location={location} key={location.pathname}>
        <Route path="/" element={<PageTransition><HomePage /></PageTransition>} />
        <Route path="/input" element={<PageTransition><IdeaInputPage /></PageTransition>} />
        <Route path="/decomposition" element={<PageTransition><DecompositionPage /></PageTransition>} />
        <Route path="/retrieval" element={<PageTransition><RetrievalPage /></PageTransition>} />
        <Route path="/novelty" element={<PageTransition><NoveltyPage /></PageTransition>} />
        <Route path="/roadmap" element={<PageTransition><RoadmapPage /></PageTransition>} />
        <Route path="/report" element={<PageTransition><FinalReportPage /></PageTransition>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AnimatePresence>
  );
}

export default function App() {
  return (
    <PipelineProvider>
      <BrowserRouter>
        <Layout>
          <AnimatedRoutes />
        </Layout>
      </BrowserRouter>
    </PipelineProvider>
  );
}
