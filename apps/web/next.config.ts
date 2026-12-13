import type { NextConfig } from 'next';

const config: NextConfig = {
  output: 'standalone',
  poweredByHeader: false,
  typedRoutes: true,
  // This repo has its own agent docs.
  agentRules: false,
};

export default config;
