import dotenv from 'dotenv';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
dotenv.config({ path: path.resolve(__dirname, '../../../.env') });

if (!process.env.GOOGLE_GENERATIVE_AI_API_KEY && process.env.GEMINI_API_KEY) {
  process.env.GOOGLE_GENERATIVE_AI_API_KEY = process.env.GEMINI_API_KEY;
}

import { Mastra } from '@mastra/core/mastra';
import {
  feedbackReviewerAgent,
  gameplayAnalystAgent,
  jackAssistantAgent,
  learningCoachAgent,
  pbmCoachAgent,
} from './agents/coach-agent.js';
import { postGameWorkflow } from './workflows/post-game-workflow.js';

export const mastra = new Mastra({
  agents: {
    gameplayAnalystAgent,
    pbmCoachAgent,
    learningCoachAgent,
    feedbackReviewerAgent,
    jackAssistantAgent,
  },
  workflows: { postGameWorkflow },
});