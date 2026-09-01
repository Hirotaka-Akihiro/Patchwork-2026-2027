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
  bg: '#0F172A',         // Slate 900
  bgCard: 'rgba(30, 41, 59, 0.85)', // Slate 800 glass
  bgCardAlt: 'rgba(15, 23, 42, 0.6)',
  border: 'rgba(148, 163, 184, 0.2)',
  borderActive: 'rgba(56, 189, 248, 0.5)',
  
  textMain: '#F8FAFC',   // Slate 50
  textMuted: '#94A3B8',  // Slate 400
  textFaint: '#64748B',  // Slate 500

  // Brand accents
  blue: '#38BDF8',       // Sky 400
  blueDeep: '#0284C7',   // Sky 600
  teal: '#2DD4BF',       // Teal 400
  orange: '#FB923C',     // Orange 400
  gold: '#FBBF24',       // Amber 400
  purple: '#C084FC',     // Purple 400
  rose: '#FB7185',       // Rose 400
  emerald: '#34D399',    // Emerald 400

  gradientHeader: 'linear-gradient(135deg, #38BDF8 0%, #818CF8 50%, #C084FC 100%)',
  gradientCard: 'linear-gradient(180deg, rgba(30, 41, 59, 0.9) 0%, rgba(15, 23, 42, 0.95) 100%)',
  shadowGlow: '0 8px 32px 0 rgba(0, 0, 0, 0.37)',
};
