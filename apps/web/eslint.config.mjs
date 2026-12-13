import next from 'eslint-config-next/core-web-vitals';
import nextTypescript from 'eslint-config-next/typescript';

const noDangerousHtml = {
  selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']",
  message: 'React must escape all text (docs/SECURITY.md §6).',
};
const noInlineStyle = {
  selector: "JSXAttribute[name.name='style']",
  message: 'Use Tailwind classes backed by Sage tokens.',
};
const noAdHocFormatting = {
  selector:
    'CallExpression[callee.property.name=/^(toFixed|toLocaleString|toLocaleDateString|toLocaleTimeString)$/]',
  message: 'Format money and dates with src/lib/format.ts.',
};
const noRawFetch = {
  selector: "CallExpression[callee.name='fetch']",
  message: 'Call the API through the generated client in @/api.',
};

const generatedInternals = {
  group: ['**/api/generated/*', '**/api/generated'],
  message: 'Import from @/api.',
};
const featureInternals = {
  group: ['@/features/*/*'],
  message: "Import another feature only through its index: '@/features/<feature>'.",
};

const config = [
  { ignores: ['.next/**', 'next-env.d.ts', 'src/api/generated/**'] },
  ...next,
  ...nextTypescript,
  {
    rules: {
      'no-console': 'error',
      'no-restricted-syntax': [
        'error',
        noDangerousHtml,
        noInlineStyle,
        noAdHocFormatting,
        noRawFetch,
      ],
      'no-restricted-imports': ['error', { patterns: [generatedInternals, featureInternals] }],
      '@typescript-eslint/no-unused-vars': [
        'error',
        { argsIgnorePattern: '^_', varsIgnorePattern: '^_' },
      ],
      '@typescript-eslint/no-explicit-any': 'error',
      '@typescript-eslint/no-non-null-assertion': 'error',
      '@typescript-eslint/consistent-type-imports': 'error',
    },
  },
  {
    files: ['src/lib/api/**'],
    rules: {
      'no-restricted-syntax': ['error', noDangerousHtml, noInlineStyle, noAdHocFormatting],
    },
  },
  {
    files: ['src/lib/format.ts'],
    rules: { 'no-restricted-syntax': ['error', noDangerousHtml, noInlineStyle, noRawFetch] },
  },
  {
    files: ['src/api/index.ts'],
    rules: { 'no-restricted-imports': 'off' },
  },
  {
    files: ['**/*.test.{ts,tsx}'],
    rules: { '@typescript-eslint/no-non-null-assertion': 'off' },
  },
];

export default config;
