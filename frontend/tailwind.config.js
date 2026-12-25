/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        /* Primary DataAtlas editorial palette */
        canvas: '#F7F3ED',
        surface: {
          DEFAULT: '#FFFFFF',
          soft: '#FBF9F6',
          muted: '#EFEAE2',
        },
        ink: {
          DEFAULT: '#292824',
          secondary: '#636058',
          muted: '#77746C',
          light: '#928E85',
        },
        accent: {
          DEFAULT: '#5F6855',
          hover: '#4E5645',
          soft: '#747E69',
          tint: '#E9EDE5',
          border: '#C7CEBF',
        },
        line: {
          DEFAULT: '#DDD5C9',
          light: '#EAE4DA',
          strong: '#C8BFAF',
        },

        /* Harmonized compatibility aliases for existing pages */
        ivory: '#F7F3ED',
        navy: {
          DEFAULT: '#292824',
          light: '#44423C',
          dark: '#1B1A17',
        },
        teal: {
          DEFAULT: '#5F6855',
          dark: '#4E5645',
          light: '#747E69',
          soft: '#E9EDE5',
        },
        stone: {
          DEFAULT: '#DDD5C9',
          light: '#EFEAE2',
          dark: '#C8BFAF',
        },
        sage: {
          DEFAULT: '#E9EDE5',
          light: '#F2F5EE',
          dark: '#C2CBB8',
        },
      },
      fontFamily: {
        serif: ['"Cormorant Garamond"', 'Georgia', 'serif'],
        sans: ['"DM Sans"', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      boxShadow: {
        soft: '0 10px 30px -15px rgba(41, 40, 36, 0.12)',
        popover: '0 16px 40px -12px rgba(41, 40, 36, 0.16)',
      },
    },
  },
  plugins: [],
};
