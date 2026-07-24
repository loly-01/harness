/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: {
          primary: '#0A0A0B',
          surface: 'rgba(255,255,255,0.04)',
          elevated: 'rgba(255,255,255,0.06)',
        },
        border: {
          subtle: 'rgba(255,255,255,0.08)',
          hover: 'rgba(255,255,255,0.16)',
        },
        accent: {
          primary: '#6366F1',
          secondary: '#A855F7',
          tertiary: '#06B6D4',
        },
        status: {
          ok: '#10B981',
          warn: '#F59E0B',
          err: '#EF4444',
          info: '#3B82F6',
        },
        fg: {
          primary: 'rgba(255,255,255,0.92)',
          secondary: 'rgba(255,255,255,0.64)',
          tertiary: 'rgba(255,255,255,0.40)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"JetBrains Mono"', '"SF Mono"', 'monospace'],
      },
      animation: {
        'breathe': 'breathe 2.4s ease-in-out infinite',
        'cursor': 'cursor 1s steps(1) infinite',
        'shimmer': 'shimmer 2s linear infinite',
        'fade-in': 'fade-in 300ms cubic-bezier(0.16, 1, 0.3, 1)',
        'slide-up': 'slide-up 400ms cubic-bezier(0.16, 1, 0.3, 1)',
        'tool-in': 'tool-in 350ms cubic-bezier(0.16, 1, 0.3, 1)',
      },
      keyframes: {
        breathe: {
          '0%, 100%': { opacity: '0.5', transform: 'scale(1)' },
          '50%': { opacity: '1', transform: 'scale(1.08)' },
        },
        cursor: {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0' },
        },
        shimmer: {
          '0%': { backgroundPosition: '-200% 0' },
          '100%': { backgroundPosition: '200% 0' },
        },
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        'slide-up': {
          '0%': { opacity: '0', transform: 'translateY(8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'tool-in': {
          '0%': { opacity: '0', transform: 'translateY(4px) scale(0.98)' },
          '100%': { opacity: '1', transform: 'translateY(0) scale(1)' },
        },
      },
      backdropBlur: {
        xs: '2px',
      },
      boxShadow: {
        glow: '0 0 24px -4px rgba(99, 102, 241, 0.5)',
        'glow-soft': '0 0 16px -8px rgba(99, 102, 241, 0.4)',
      },
    },
  },
  plugins: [],
};