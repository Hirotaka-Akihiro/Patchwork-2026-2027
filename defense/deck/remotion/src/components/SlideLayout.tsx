import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { THEME } from '../types';

interface SlideLayoutProps {
  slideNumber: number;
  totalSlides?: number;
  title: string;
  category: string;
  speaker: string;
  speakerId: string;
  children: React.ReactNode;
}

export const SlideLayout: React.FC<SlideLayoutProps> = ({
  slideNumber,
  totalSlides = 10,
  title,
  category,
  speaker,
  speakerId,
  children,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const entrance = spring({
    frame,
    fps,
    config: { damping: 200, mass: 0.8 },
  });

  const headerY = interpolate(entrance, [0, 1], [-30, 0]);
  const contentOpacity = interpolate(frame, [0, 15], [0, 1], {
    extrapolateRight: 'clamp',
  });

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: THEME.bg,
        color: THEME.textMain,
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, 'Inter', Roboto, sans-serif",
        display: 'flex',
        flexDirection: 'column',
        padding: '36px 48px',
        boxSizing: 'border-box',
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* Background Subtle Tech Architectural Grid */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundImage:
            'linear-gradient(to right, rgba(148, 163, 184, 0.12) 1px, transparent 1px), linear-gradient(to bottom, rgba(148, 163, 184, 0.12) 1px, transparent 1px)',
          backgroundSize: '48px 48px',
          pointerEvents: 'none',
        }}
      />

      {/* Top Header Bar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          borderBottom: `1px solid ${THEME.border}`,
          paddingBottom: '16px',
          transform: `translateY(${headerY}px)`,
          opacity: entrance,
          zIndex: 10,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <span
            style={{
              fontSize: '12px',
              letterSpacing: '1.2px',
              fontWeight: 700,
              textTransform: 'uppercase',
              background: THEME.blueLight,
              color: THEME.blue,
              padding: '5px 14px',
              borderRadius: '999px',
              border: `1px solid rgba(37, 99, 235, 0.25)`,
            }}
          >
            {category}
          </span>
          <span style={{ fontSize: '14px', color: THEME.textMuted, fontWeight: 600 }}>
            Patchwork · FYP Proposal Defense
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '20px' }}>
          {/* Speaker Badge */}
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              background: THEME.bgCard,
              padding: '5px 14px',
              borderRadius: '999px',
              border: `1px solid ${THEME.border}`,
              boxShadow: THEME.shadowSubtle,
            }}
          >
            <div
              style={{
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                background: THEME.emerald,
                boxShadow: `0 0 6px ${THEME.emerald}`,
              }}
            />
            <span style={{ fontSize: '13px', color: THEME.textMain, fontWeight: 700 }}>
              {speaker}
            </span>
            <span style={{ fontSize: '12px', color: THEME.textMuted, fontWeight: 500 }}>({speakerId})</span>
          </div>

          {/* Slide Indicator */}
          <div
            style={{
              fontSize: '13px',
              fontWeight: 700,
              color: THEME.textMuted,
              background: THEME.bgCard,
              padding: '5px 14px',
              borderRadius: '999px',
              border: `1px solid ${THEME.border}`,
              boxShadow: THEME.shadowSubtle,
            }}
          >
            <span style={{ color: THEME.blue, fontWeight: 800 }}>{String(slideNumber).padStart(2, '0')}</span> /{' '}
            {String(totalSlides).padStart(2, '0')}
          </div>
        </div>
      </div>

      {/* Slide Title */}
      <div
        style={{
          marginTop: '16px',
          marginBottom: '20px',
          opacity: contentOpacity,
          zIndex: 10,
        }}
      >
        <h1
          style={{
            margin: 0,
            fontSize: '32px',
            fontWeight: 800,
            letterSpacing: '-0.6px',
            color: THEME.textMain,
          }}
        >
          {title}
        </h1>
      </div>

      {/* Main Slide Content Canvas */}
      <div
        style={{
          flex: 1,
          opacity: contentOpacity,
          position: 'relative',
          display: 'flex',
          flexDirection: 'column',
          zIndex: 10,
        }}
      >
        {children}
      </div>

      {/* Bottom Progress Bar */}
      <div
        style={{
          position: 'absolute',
          bottom: 0,
          left: 0,
          right: 0,
          height: '4px',
          background: 'rgba(226, 232, 240, 0.6)',
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${(slideNumber / totalSlides) * 100}%`,
            background: 'linear-gradient(90deg, #2563EB 0%, #3B82F6 100%)',
          }}
        />
      </div>
    </div>
  );
};
