/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        ink:    { 950:'#0B1220', 900:'#111827', 800:'#1F2937', 700:'#374151', 600:'#4B5563' },
        paper:  { 0:'#FFFFFF', 50:'#F8FAFC', 100:'#F1F5F9', 200:'#E2E8F0' },
        brand:  { 50:'#EEF0FF', 100:'#DDE0FF', 400:'#7C7AFF', 500:'#5E5BFF', 600:'#4E4BE6', 700:'#3F3CCC' },
        ai:     { from:'#7C3AED', via:'#5E5BFF', to:'#06B6D4' },
        status: { pass:'#16A34A', fail:'#DC2626', pending:'#F59E0B', advisory:'#0EA5E9' },
        severity:{ critical:'#DC2626', major:'#F97316', minor:'#EAB308', advisory:'#3B82F6' },
        standard:{ ibc:'#475569', ada:'#0D9488', nfpa:'#DC2626', ashrae:'#15803D' },
      },
      fontFamily: {
        display: ['"Inter Display"','Inter','ui-sans-serif','system-ui','sans-serif'],
        sans:    ['Inter','ui-sans-serif','system-ui','sans-serif'],
        mono:    ['"JetBrains Mono"','ui-monospace','SFMono-Regular','monospace'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(15,23,42,.04), 0 1px 3px rgba(15,23,42,.08)',
        pop:  '0 12px 32px -8px rgba(15,23,42,.2)',
        glow: '0 0 0 4px rgba(94,91,255,.18)',
        ai:   '0 8px 28px -8px rgba(94,91,255,.45)',
      },
      backgroundImage: {
        'ai-gradient': 'linear-gradient(135deg,#7C3AED 0%,#5E5BFF 50%,#06B6D4 100%)',
        'ink-gradient':'linear-gradient(180deg,#0B1220 0%,#111827 100%)',
      },
      keyframes: {
        shimmer: { '0%':{backgroundPosition:'-1000px 0'}, '100%':{backgroundPosition:'1000px 0'} },
        pulseGlow: { '0%,100%':{boxShadow:'0 0 0 0 rgba(94,91,255,.6)'}, '50%':{boxShadow:'0 0 0 8px rgba(94,91,255,0)'} },
        floatY: { '0%,100%':{transform:'translateY(0)'}, '50%':{transform:'translateY(-4px)'} },
      },
      animation: {
        shimmer: 'shimmer 2s linear infinite',
        'pulse-glow': 'pulseGlow 2s ease-in-out infinite',
        floatY: 'floatY 6s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
