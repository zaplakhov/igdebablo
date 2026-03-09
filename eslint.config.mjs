// eslint.config.mjs
import nextPlugin from '@next/eslint-plugin-next';
import tseslint from 'typescript-eslint';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

/** @type {import('eslint').Linter.Config[]} */
export default [
  // Игнорируемые файлы (глобально)
  {
    ignores: [
      '.next/',
      'node_modules/',
      'dist/',
      'build/',
      'out/',
      'public/',
      'backend/.venv/',
      '.cache/',
      '.turbo/',
      '.vercel/',
      '.worktrees/',
      '**/.worktrees/**',
      'coverage/',
      'next-env.d.ts',
      '*.min.js',
    ],
  },
  // Основная конфигурация для Next.js
  {
    plugins: {
      '@next/next': nextPlugin,
    },
    rules: {
      // Next.js Core Web Vitals rules
      ...nextPlugin.configs['core-web-vitals'].rules,
      // Кастомные правила
      'no-console': 'off',
      '@typescript-eslint/no-explicit-any': 'off',
    },
    // Настройки для Next.js
    settings: {
      next: {
        rootDir: '.',
      },
      react: {
        version: 'detect',
      },
    },
  },
  // TypeScript конфигурация
  ...tseslint.configs.recommended,
  // TypeScript файлы
  {
    files: ['**/*.{ts,tsx}'],
    languageOptions: {
      parser: tseslint.parser,
      parserOptions: {
        ecmaVersion: 'latest',
        sourceType: 'module',
        ecmaFeatures: {
          jsx: true,
        },
        project: './tsconfig.json',
        tsconfigRootDir: __dirname,
      },
    },
    rules: {
      '@typescript-eslint/no-explicit-any': 'off',
    },
  },
  // JavaScript файлы
  {
    files: ['**/*.{js,jsx,mjs,cjs}'],
    languageOptions: {
      parserOptions: {
        ecmaVersion: 'latest',
        sourceType: 'module',
        ecmaFeatures: {
          jsx: true,
        },
      },
    },
  },
];
