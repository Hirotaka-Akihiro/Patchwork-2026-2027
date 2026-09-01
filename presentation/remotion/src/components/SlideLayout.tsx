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
  const { fps, width, height } = useVideoConfig();

  const entrance = spring({
    frame,
    fps,
    config: { damping: 200, mass: 0.8 },
  });

  const headerY = interpolate(entrance, [0, 1], [-40, 0]);
  const contentOpacity = interpolate(frame, [0, 15], [0, 1], {
    extrapolateRight: 'clamp',
  });

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: 'radial-gradient(ellipse at 50% 0%, #1E293B 0%, #0F172A 70%, #020617 100%)',
        color: THEME.textMain,
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif",
        display: 'flex',
        flexDirection: 'column',
        padding: '36px 48px',
        boxSizing: 'border-box',
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* Background Subtle Tech Grid */}
      <div
        style={{
          position: 'absolute',
          top: 0,
          left: 0,
          right: 0,
          bottom: 0,
          backgroundImage:
            'linear-gradient(to right, rgba(255, 255, 255, 0.03) 1px, transparent 1px), linear-gradient(to bottom, rgba(255, 255, 255, 0.03) 1px, transparent 1px)',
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
              letterSpacing: '1.5px',
              fontWeight: 700,
              textTransform: 'uppercase',
              background: 'rgba(56, 189, 248, 0.15)',
              color: THEME.blue,
              padding: '4px 12px',
              borderRadius: '999px',
              border: `1px solid rgba(56, 189, 248, 0.3)`,
            }}
          >
            {category}
          </span>
          <span style={{ fontSize: '14px', color: THEME.textMuted, fontWeight: 500 }}>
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
              background: 'rgba(148, 163, 184, 0.1)',
              padding: '4px 12px',
              borderRadius: '8px',
              border: `1px solid ${THEME.border}`,
            }}
          >
            <div
              style={{
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                background: THEME.emerald,
                boxShadow: `0 0 8px ${THEME.emerald}`,
              }}
            />
            <span style={{ fontSize: '13px', color: THEME.textMain, fontWeight: 600 }}>
              {speaker}
            </span>
            <span style={{ fontSize: '11px', color: THEME.textFaint }}>({speakerId})</span>
          </div>

          {/* Slide Indicator */}
          <div
            style={{
              fontSize: '14px',
              fontWeight: 700,
              color: THEME.textMuted,
              background: 'rgba(15, 23, 42, 0.8)',
              padding: '4px 12px',
              borderRadius: '8px',
              border: `1px solid ${THEME.border}`,
            }}
          >
            <span style={{ color: THEME.blue }}>{String(slideNumber).padStart(2, '0')}</span> /{' '}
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
            letterSpacing: '-0.5px',
            color: '#FFFFFF',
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
          background: 'rgba(255, 255, 255, 0.05)',
        }}
      >
        <div
          style={{
            height: '100%',
            width: `${(slideNumber / totalSlides) * 100}%`,
            background: 'linear-gradient(90deg, #38BDF8 0%, #818CF8 100%)',
            boxShadow: '0 0 12px rgba(56, 189, 248, 0.8)',
          }}
        />
      </div>
    </div>
  );
};
