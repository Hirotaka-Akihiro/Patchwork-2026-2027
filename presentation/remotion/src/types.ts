export interface SlideProps {
  slideNumber: number;
  totalSlides: number;
  title: string;
  subtitle: string;
  speaker: string;
  speakerId: string;
  durationInFrames: number;
}

export const THEME = {
  // Executive Light Canvas
  bg: '#F8FAFC',            // Slate 50
  bgCard: '#FFFFFF',        // Pure White
  bgCardAlt: '#F1F5F9',     // Slate 100
  border: '#E2E8F0',        // Slate 200
  borderActive: '#3B82F6',  // Blue 500
  borderSubtle: '#F1F5F9',  // Slate 100

  // High-Contrast Executive Typography
  textMain: '#0F172A',      // Slate 900
  textMuted: '#475569',     // Slate 600
  textFaint: '#94A3B8',     // Slate 400

  // Curated Architectural Accents
  blue: '#2563EB',          // Blue 600
  blueDeep: '#1E40AF',      // Blue 800
  blueLight: '#EFF6FF',     // Blue 50
  teal: '#0D9488',          // Teal 600
  tealLight: '#F0FDFA',     // Teal 50
  orange: '#EA580C',        // Orange 600
  orangeLight: '#FFF7ED',   // Orange 50
  gold: '#D97706',          // Amber 600
  goldLight: '#FFFBEB',     // Amber 50
  purple: '#7C3AED',        // Purple 600
  purpleLight: '#FAF5FF',   // Purple 50
  rose: '#E11D48',          // Rose 600
  roseLight: '#FFF1F2',     // Rose 50
  emerald: '#059669',       // Emerald 600
  emeraldLight: '#ECFDF5',  // Emerald 50

  // Keynote Shadows & Gradients
  shadowCard: '0 4px 20px -2px rgba(15, 23, 42, 0.06), 0 2px 6px -1px rgba(15, 23, 42, 0.04)',
  shadowSubtle: '0 1px 3px 0 rgba(15, 23, 42, 0.05)',
  shadowElevated: '0 12px 32px -4px rgba(15, 23, 42, 0.1), 0 4px 12px -2px rgba(15, 23, 42, 0.05)',
  gradientHeader: 'linear-gradient(135deg, #0F172A 0%, #334155 100%)',
  gradientCard: 'linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%)',
};
