import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { LIGHT_THEME } from '../lightTheme';

export const Widget06_ArchitectureLoop: React.FC = () => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  const progress = (frame % durationInFrames) / durationInFrames;

  // Active packet positions along conduit [0, 1]
  const p1 = (progress * 1.5) % 1;
  const p2 = ((progress + 0.33) * 1.5) % 1;
  const p3 = ((progress + 0.66) * 1.5) % 1;

  // Feedback packet
  const feedbackP = (progress * 2) % 1;

  return (
    <div
      style={{
        width: '100%',
        height: '100%',
        background: LIGHT_THEME.canvasBg,
        fontFamily: "'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, sans-serif",
        padding: '20px 28px',
        boxSizing: 'border-box',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        position: 'relative',
      }}
    >
      {/* Top Header / Legend */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '8px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span
            style={{
              fontSize: '11px',
              fontWeight: 800,
              color: LIGHT_THEME.blue,
              background: LIGHT_THEME.blueLight,
              border: `1px solid ${LIGHT_THEME.blueBorder}`,
              padding: '2px 10px',
              borderRadius: '999px',
              letterSpacing: '0.8px',
              textTransform: 'uppercase',
            }}
          >
            TIER 1: FORWARD SYNTHESIS PIPELINE
          </span>
          <span style={{ fontSize: '11px', color: LIGHT_THEME.textMuted }}>AST Parsing · PageRank · Local Qwen 27B · LibCST Gate</span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span
            style={{
              fontSize: '11px',
              fontWeight: 800,
              color: LIGHT_THEME.amber,
              background: LIGHT_THEME.amberLight,
              border: `1px solid ${LIGHT_THEME.amberBorder}`,
              padding: '2px 10px',
              borderRadius: '999px',
              letterSpacing: '0.8px',
              textTransform: 'uppercase',
            }}
          >
            TIER 2: FEEDBACK &amp; REPAIR
          </span>
          <span style={{ fontSize: '11px', color: LIGHT_THEME.textMuted }}>Docker Sandbox · Traceback Mapping</span>
        </div>
      </div>

      {/* SVG Iconic Flow Conduit Architecture */}
      <div style={{ flex: 1, position: 'relative', width: '100%', minHeight: '260px' }}>
        <svg width="100%" height="100%" viewBox="0 0 940 250" style={{ overflow: 'visible' }}>
          <defs>
            <linearGradient id="gradForward" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#3B82F6" />
              <stop offset="50%" stopColor="#8B5CF6" />
              <stop offset="100%" stopColor="#F97316" />
            </linearGradient>
            <linearGradient id="gradFeedback" x1="100%" y1="0%" x2="0%" y2="0%">
              <stop offset="0%" stopColor="#10B981" />
              <stop offset="50%" stopColor="#F59E0B" />
              <stop offset="100%" stopColor="#6366F1" />
            </linearGradient>
            <filter id="glowBlue" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="3" result="blur" />
              <feComposite in="SourceGraphic" in2="blur" operator="over" />
            </filter>
          </defs>

          {/* Forward Conduit Paths */}
          {/* Path 1: Input to M1-M2 */}
          <path d="M 120 60 L 220 60" stroke="#E2E8F0" strokeWidth="4" strokeLinecap="round" />
          <path d="M 120 60 L 220 60" stroke="#3B82F6" strokeWidth="2" strokeLinecap="round" />

          {/* Path 2: M1-M2 to Policy */}
          <path d="M 370 60 L 460 60" stroke="#E2E8F0" strokeWidth="4" strokeLinecap="round" />
          <path d="M 370 60 L 460 60" stroke="#6366F1" strokeWidth="2" strokeLinecap="round" />

          {/* Path 3: Policy to M3 */}
          <path d="M 610 60 L 700 60" stroke="#E2E8F0" strokeWidth="4" strokeLinecap="round" />
          <path d="M 610 60 L 700 60" stroke="#F97316" strokeWidth="2" strokeLinecap="round" />

          {/* Path 4: Downward to Docker Sandbox */}
          <path d="M 775 105 C 775 140, 775 160, 775 180" stroke="#E2E8F0" strokeWidth="4" strokeLinecap="round" />
          <path d="M 775 105 C 775 140, 775 160, 775 180" stroke="#10B981" strokeWidth="2" strokeLinecap="round" />

          {/* Path 5: Sandbox to M4 Mechanic */}
          <path d="M 690 195 L 590 195" stroke="#E2E8F0" strokeWidth="4" strokeLinecap="round" />
          <path d="M 690 195 L 590 195" stroke="#F59E0B" strokeWidth="2" strokeLinecap="round" />

          {/* Path 6: Feedback Loop from M4 up to Policy */}
          <path
            d="M 440 195 C 380 195, 420 100, 535 100"
            fill="none"
            stroke="#FDE68A"
            strokeWidth="5"
            strokeLinecap="round"
          />
          <path
            d="M 440 195 C 380 195, 420 100, 535 100"
            fill="none"
            stroke="#D97706"
            strokeWidth="2.5"
            strokeDasharray="6 6"
            strokeLinecap="round"
          />

          {/* Traveling Light Pulses Forward */}
          <circle cx={120 + p1 * 100} cy="60" r="4.5" fill="#3B82F6" filter="url(#glowBlue)" />
          <circle cx={370 + p2 * 90} cy="60" r="4.5" fill="#8B5CF6" filter="url(#glowBlue)" />
          <circle cx={610 + p3 * 90} cy="60" r="4.5" fill="#F97316" filter="url(#glowBlue)" />

          {/* Traveling Feedback Packet */}
          <circle cx={690 - feedbackP * 100} cy="195" r="5" fill="#D97706" filter="url(#glowBlue)" />

          {/* --- NODES (PILLS & CURVED GLYPHS - NO RECTANGULAR BOXES) --- */}

          {/* Node 0: Issue & AST Input */}
          <g transform="translate(10, 25)">
            <rect x="0" y="0" width="110" height="70" rx="14" fill="#FFFFFF" stroke="#CBD5E1" strokeWidth="1.5" />
            <text x="55" y="28" fill="#64748B" fontSize="10" fontWeight="800" textAnchor="middle">INPUT</text>
            <text x="55" y="46" fill="#0F172A" fontSize="12" fontWeight="800" textAnchor="middle">SWE-bench</text>
            <text x="55" y="60" fill="#94A3B8" fontSize="10" textAnchor="middle">Issue + Code</text>
          </g>

          {/* Node 1: M1-M2 The Map-Maker */}
          <g transform="translate(220, 20)">
            <rect x="0" y="0" width="150" height="80" rx="16" fill="#EFF6FF" stroke="#BFDBFE" strokeWidth="2" />
            <text x="75" y="24" fill="#2563EB" fontSize="10" fontWeight="900" textAnchor="middle">M1–M2: MAP-MAKER</text>
            <text x="75" y="44" fill="#0F172A" fontSize="13" fontWeight="800" textAnchor="middle">Tree-sitter AST</text>
            <text x="75" y="60" fill="#1E40AF" fontSize="11" fontWeight="700" textAnchor="middle">Personalized PageRank</text>
            <text x="75" y="73" fill="#60A5FA" fontSize="9" textAnchor="middle">Top-15 Subgraph (&lt;3.5k)</text>
          </g>

          {/* Node 2: Agent Policy (Backbone) */}
          <g transform="translate(460, 16)">
            <rect x="0" y="0" width="150" height="88" rx="18" fill="#F5F3FF" stroke="#DDD6FE" strokeWidth="2.5" />
            <text x="75" y="24" fill="#7C3AED" fontSize="10" fontWeight="900" textAnchor="middle">AGENT POLICY</text>
            <text x="75" y="46" fill="#0F172A" fontSize="14" fontWeight="900" textAnchor="middle">Qwen3.8-27B</text>
            <text x="75" y="64" fill="#6D28D9" fontSize="11" fontWeight="700" textAnchor="middle">245K Universal Ctx</text>
            <text x="75" y="78" fill="#8B5CF6" fontSize="9" textAnchor="middle">W4A16 AutoRound · $0</text>
          </g>

          {/* Node 3: M3 The Scalpel */}
          <g transform="translate(700, 20)">
            <rect x="0" y="0" width="150" height="80" rx="16" fill="#FFF7ED" stroke="#FED7AA" strokeWidth="2" />
            <text x="75" y="24" fill="#EA580C" fontSize="10" fontWeight="900" textAnchor="middle">M3: THE SCALPEL</text>
            <text x="75" y="44" fill="#0F172A" fontSize="13" fontWeight="800" textAnchor="middle">LibCST Surgery</text>
            <text x="75" y="60" fill="#C2410C" fontSize="11" fontWeight="700" textAnchor="middle">Mandatory Compile Gate</text>
            <text x="75" y="73" fill="#FB923C" fontSize="9" textAnchor="middle">Lossless Syntax Check</text>
          </g>

          {/* Node 4: Docker Sandbox */}
          <g transform="translate(690, 155)">
            <rect x="0" y="0" width="170" height="78" rx="16" fill="#ECFDF5" stroke="#A7F3D0" strokeWidth="2" />
            <text x="85" y="24" fill="#059669" fontSize="10" fontWeight="900" textAnchor="middle">DOCKER SANDBOX</text>
            <text x="85" y="44" fill="#0F172A" fontSize="13" fontWeight="800" textAnchor="middle">Pytest Hidden Suite</text>
            <text x="85" y="60" fill="#047857" fontSize="11" fontWeight="700" textAnchor="middle">4GB Cgroups · --net none</text>
            <text x="85" y="72" fill="#34D399" fontSize="9" textAnchor="middle">OverlayFS CoW (&lt;800ms)</text>
          </g>

          {/* Node 5: M4 The Mechanic */}
          <g transform="translate(440, 155)">
            <rect x="0" y="0" width="150" height="78" rx="16" fill="#FFFBEB" stroke="#FDE68A" strokeWidth="2" />
            <text x="75" y="24" fill="#D97706" fontSize="10" fontWeight="900" textAnchor="middle">M4: THE MECHANIC</text>
            <text x="75" y="44" fill="#0F172A" fontSize="13" fontWeight="800" textAnchor="middle">Traceback Mapper</text>
            <text x="75" y="60" fill="#B45309" fontSize="11" fontWeight="700" textAnchor="middle">Stack Frame → AST Node</text>
            <text x="75" y="72" fill="#FBBF24" fontSize="9" textAnchor="middle">Localized Repair Scope</text>
          </g>

          {/* M5 Factorial Harness Badge */}
          <g transform="translate(10, 155)">
            <rect x="0" y="0" width="160" height="78" rx="16" fill="#F8FAFC" stroke="#E2E8F0" strokeWidth="1.5" />
            <text x="80" y="24" fill="#475569" fontSize="10" fontWeight="900" textAnchor="middle">M5: HARNESS</text>
            <text x="80" y="44" fill="#0F172A" fontSize="12" fontWeight="800" textAnchor="middle">2³ Factorial Engine</text>
            <text x="80" y="60" fill="#334155" fontSize="10" fontWeight="700" textAnchor="middle">8 Permutations</text>
            <text x="80" y="72" fill="#94A3B8" fontSize="9" textAnchor="middle">320 Stratified Runs</text>
          </g>
        </svg>
      </div>

      {/* Bottom Contribution Tag */}
      <div
        style={{
          background: '#F8FAFC',
          border: '1px solid #E2E8F0',
          borderRadius: '10px',
          padding: '8px 16px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ fontSize: '11px', color: LIGHT_THEME.textHeading, fontWeight: 700 }}>
          <strong>Core Architectural Contribution:</strong> Reimplementation of all 3 techniques as independently toggleable conduits under one fixed local model.
        </div>
        <div style={{ fontSize: '11px', color: LIGHT_THEME.blue, fontWeight: 800 }}>
          SWE-bench Pro · 100% Deterministic
        </div>
      </div>
    </div>
  );
};
