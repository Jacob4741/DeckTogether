import { createTool } from '@mastra/core/tools';
import { z } from 'zod';
import pg from 'pg';

const { Pool } = pg;

export interface PlayerSessionRow {
  room: string;
  seat: number;
  player_name: string;
  game: string;
  won: boolean;
  points: number;
  tricks: number;
  metrics: {
    plays: number;
    partner_already_winning: number;
    overtakes_partner: number;
    challenges: number;
    successful_challenges: number;
    truthful_plays: number;
    bluffs: number;
  };
  recorded_at: number;
}

export interface LearningGoalRow {
  id: number;
  player_name: string;
  game: string;
  goal: string;
  pbm_principle: string;
  room: string;
  created_at: number;
}

let sharedPool: pg.Pool | null = null;
let tablesReady = false;

export function getPool(): pg.Pool | null {
  const dbUrl = process.env.DATABASE_URL;
  if (!dbUrl) return null;
  if (!sharedPool) {
    sharedPool = new Pool({
      connectionString: dbUrl,
      connectionTimeoutMillis: 4000,
    });
  }
  return sharedPool;
}

export async function ensureCoachingTables(): Promise<pg.Pool | null> {
  const pool = getPool();
  if (!pool) return null;
  if (tablesReady) return pool;

  await pool.query(`
    CREATE TABLE IF NOT EXISTS player_sessions (
      room TEXT NOT NULL,
      seat INTEGER NOT NULL,
      player_name TEXT NOT NULL,
      game TEXT NOT NULL,
      won BOOLEAN NOT NULL,
      points INTEGER NOT NULL,
      tricks INTEGER NOT NULL,
      metrics JSONB NOT NULL,
      recorded_at DOUBLE PRECISION NOT NULL,
      PRIMARY KEY (room, seat)
    )
  `);

  await pool.query(`
    CREATE TABLE IF NOT EXISTS player_learning_goals (
      id SERIAL PRIMARY KEY,
      player_name TEXT NOT NULL,
      game TEXT NOT NULL,
      goal TEXT NOT NULL,
      pbm_principle TEXT NOT NULL,
      room TEXT NOT NULL,
      created_at DOUBLE PRECISION NOT NULL
    )
  `);

  tablesReady = true;
  return pool;
}

export async function fetchPlayerHistory(
  playerName: string,
  gameKind?: string,
  excludeRoom?: string,
  limit = 5
): Promise<PlayerSessionRow[]> {
  try {
    const pool = await ensureCoachingTables();
    if (!pool) return [];

    const conditions = ['LOWER(player_name) = LOWER($1)'];
    const params: unknown[] = [playerName.trim() || 'Player'];

    if (gameKind) {
      params.push(gameKind);
      conditions.push(`game = $${params.length}`);
    }
    if (excludeRoom) {
      params.push(excludeRoom);
      conditions.push(`room <> $${params.length}`);
    }
    params.push(limit);

    const res = await pool.query(
      `SELECT room, seat, player_name, game, won, points, tricks, metrics, recorded_at
       FROM player_sessions
       WHERE ${conditions.join(' AND ')}
       ORDER BY recorded_at DESC
       LIMIT $${params.length}`,
      params
    );

    return res.rows.map((row) => ({
      ...row,
      metrics: typeof row.metrics === 'string' ? JSON.parse(row.metrics) : row.metrics,
    }));
  } catch (err) {
    console.warn('Tiger Data player_sessions read failed:', err);
    return [];
  }
}

export async function fetchLearningGoals(
  playerName: string,
  gameKind?: string,
  limit = 5
): Promise<LearningGoalRow[]> {
  try {
    const pool = await ensureCoachingTables();
    if (!pool) return [];

    const conditions = ['LOWER(player_name) = LOWER($1)'];
    const params: unknown[] = [playerName.trim() || 'Player'];

    if (gameKind) {
      params.push(gameKind);
      conditions.push(`game = $${params.length}`);
    }
    params.push(limit);

    const res = await pool.query(
      `SELECT id, player_name, game, goal, pbm_principle, room, created_at
       FROM player_learning_goals
       WHERE ${conditions.join(' AND ')}
       ORDER BY created_at DESC
       LIMIT $${params.length}`,
      params
    );

    return res.rows as LearningGoalRow[];
  } catch (err) {
    console.warn('Tiger Data player_learning_goals read failed:', err);
    return [];
  }
}

export async function saveSessionAndGoal(data: {
  room: string;
  seat: number;
  playerName: string;
  game: string;
  won: boolean;
  points: number;
  tricks: number;
  metrics: PlayerSessionRow['metrics'];
  goal: string;
  pbmPrinciple: string;
}): Promise<boolean> {
  try {
    const pool = await ensureCoachingTables();
    if (!pool) return false;
    const now = Date.now() / 1000;

    await pool.query(
      `INSERT INTO player_sessions (room, seat, player_name, game, won, points, tricks, metrics, recorded_at)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8::jsonb, $9)
       ON CONFLICT (room, seat) DO NOTHING`,
      [
        data.room,
        data.seat,
        data.playerName.trim() || 'Player',
        data.game,
        data.won,
        data.points,
        data.tricks,
        JSON.stringify(data.metrics),
        now,
      ]
    );

    if (data.goal.trim()) {
      await pool.query(
        `INSERT INTO player_learning_goals (player_name, game, goal, pbm_principle, room, created_at)
         VALUES ($1, $2, $3, $4, $5, $6)`,
        [
          data.playerName.trim() || 'Player',
          data.game,
          data.goal.trim().slice(0, 500),
          data.pbmPrinciple.trim().slice(0, 120) || 'Continuous Improvement',
          data.room,
          now,
        ]
      );
    }

    return true;
  } catch (err) {
    console.warn('Tiger Data session/goal save failed:', err);
    return false;
  }
}

const GAME_RULES: Record<string, { overview: string; coreRules: string[]; starterTips: string[] }> = {
  spades: {
    overview: 'A 4-player partnership trick-taking game where Spades are always trump.',
    coreRules: [
      'Partners sit across from each other and bid how many tricks they expect to win.',
      'You must follow the led suit if able; otherwise you may play a Spade (trump) or discard.',
      'Spades cannot be led until broken (played off-suit) unless you only hold Spades.',
      'Making your team bid scores 10 points per bid trick plus 1 point per overtrick (bag); missing costs points.',
    ],
    starterTips: [
      'Avoid overtaking your partner when they are already winning the trick—save high cards for later.',
      'Bid conservatively with weak off-suit Aces and count high Spades carefully.',
    ],
  },
  euchre: {
    overview: 'A fast 5-trick partnership game played with a 24-card deck (9 through Ace).',
    coreRules: [
      'The Jack of the trump suit is the highest card (Right Bower); the Jack of the same-color suit is second highest (Left Bower).',
      'Players pass or order up/call trump; the calling team must win at least 3 of 5 tricks or get euchred.',
      'Follow suit when able; trump beats non-trump.',
    ],
    starterTips: [
      'Call trump when you hold at least two strong trumps and an off-suit Ace.',
      'Lead trump early when your team called it to pull out opponents’ bowers.',
    ],
  },
  hearts: {
    overview: 'A 4-player trick-avoidance game where the lowest score wins.',
    coreRules: [
      'Each Heart taken in a trick counts as 1 penalty point; the Queen of Spades counts as 13.',
      'Follow suit if able; Hearts cannot be led until broken.',
      'Taking all 26 penalty points (Shooting the Moon) flips the penalty to opponents.',
    ],
    starterTips: [
      'Track whether the Queen of Spades and Ace/King of Spades have been played.',
      'Void a short suit early so you can safely dump Hearts or the Queen of Spades.',
    ],
  },
  cheat: {
    overview: 'Also called BS—a fast game of probability, reading patterns, and calculated challenges.',
    coreRules: [
      'Players take turns placing cards face down while declaring the required sequential rank.',
      'Any player may challenge ("Call BS") if they think the declared cards do not match.',
      'If the claim was a bluff, the player who played picks up the pile; if truthful, the challenger picks up the pile.',
    ],
    starterTips: [
      'Track cards you hold in your own hand to spot mathematically impossible claims.',
      'In BS, bluffing is a core game mechanic—evaluate claims using evidence rather than guesses.',
    ],
  },
};

const PBM_PRINCIPLES = [
  {
    name: 'Vision & Alignment',
    summary: 'Setting a shared direction so teammates coordinate around a common objective.',
    cardGameApplication: 'Bidding accurately in Spades or calling trump in Euchre so your partner knows whether to play aggressively or protect tricks.',
  },
  {
    name: 'Comparative Advantage',
    summary: 'Allocating effort and resources to whoever is best positioned to create value.',
    cardGameApplication: 'Letting your partner’s winning card hold a trick so you conserve trumps and Aces for moments only you can win.',
  },
  {
    name: 'Knowledge Processes',
    summary: 'Actively gathering evidence, updating mental models, and testing assumptions against reality.',
    cardGameApplication: 'Tracking played cards, noticing opponent discards, and using probability before challenging a claim in BS or ducking a trick in Hearts.',
  },
  {
    name: 'Decision Rights & Accountability',
    summary: 'Making clear, ownership-backed decisions with disciplined risk assessment.',
    cardGameApplication: 'Deciding when to lead trump, take over a trick, or challenge a bluff based on expected reward versus downside.',
  },
  {
    name: 'Humility & Continuous Improvement',
    summary: 'Treating every outcome as feedback for the next experiment rather than personal judgment.',
    cardGameApplication: 'Reviewing one key turn after a round and picking a single concrete tactic to test in the next game.',
  },
];

export const getPlayerHistoryTool = createTool({
  id: 'get-player-history',
  description:
    'Retrieve a player’s historical game statistics from Tiger Data (wins, tricks, points, partner overtakes, BS challenges) to analyze progress over time.',
  inputSchema: z.object({
    playerName: z.string().describe('The player name to search for'),
    gameKind: z
      .enum(['spades', 'hearts', 'euchre', 'cheat'])
      .optional()
      .describe('Optional filter for a specific card game'),
    limit: z.number().int().min(1).max(10).optional().describe('Number of recent games to fetch'),
  }),
  execute: async ({ playerName, gameKind, limit }) => {
    const sessions = await fetchPlayerHistory(playerName, gameKind, undefined, limit ?? 5);
    if (sessions.length === 0) {
      return {
        found: false,
        message: `No prior completed games found in Tiger Data for ${playerName}${gameKind ? ` in ${gameKind}` : ''}.`,
        sessions: [],
      };
    }

    const wins = sessions.filter((s) => s.won).length;
    const totalOvertakes = sessions.reduce((acc, s) => acc + (s.metrics?.overtakes_partner ?? 0), 0);
    const totalPartnerWinning = sessions.reduce(
      (acc, s) => acc + (s.metrics?.partner_already_winning ?? 0),
      0
    );

    return {
      found: true,
      gamesAnalyzed: sessions.length,
      wins,
      winRate: Math.round((wins / sessions.length) * 100),
      totalOvertakes,
      totalPartnerWinning,
      sessions: sessions.map((s) => ({
        room: s.room,
        game: s.game,
        won: s.won,
        tricks: s.tricks,
        points: s.points,
        metrics: s.metrics,
      })),
    };
  },
});

export const getLearningGoalsTool = createTool({
  id: 'get-learning-goals',
  description:
    'Retrieve a player’s saved personalized learning goals and PBM focus areas from previous games stored in Tiger Data.',
  inputSchema: z.object({
    playerName: z.string().describe('The player name whose goals to retrieve'),
    gameKind: z.enum(['spades', 'hearts', 'euchre', 'cheat']).optional(),
  }),
  execute: async ({ playerName, gameKind }) => {
    const goals = await fetchLearningGoals(playerName, gameKind, 5);
    return {
      found: goals.length > 0,
      goals: goals.map((g) => ({
        game: g.game,
        goal: g.goal,
        pbmPrinciple: g.pbm_principle,
        room: g.room,
      })),
    };
  },
});

export const getGameRulesTool = createTool({
  id: 'get-game-rules',
  description:
    'Look up official rules, objectives, and beginner coaching tips for Spades, Euchre, Hearts, or BS/Cheat.',
  inputSchema: z.object({
    gameKind: z.enum(['spades', 'hearts', 'euchre', 'cheat']),
  }),
  execute: async ({ gameKind }) => {
    return { gameKind, ...GAME_RULES[gameKind] };
  },
});

export const getPbmPrinciplesTool = createTool({
  id: 'get-pbm-principles',
  description:
    'Retrieve Koch Principle-Based Management (PBM) concepts and how each principle applies to card-game strategy and teamwork.',
  inputSchema: z.object({
    topic: z
      .string()
      .optional()
      .describe('Optional principle name or keyword such as comparative advantage, vision, knowledge, or humility'),
  }),
  execute: async ({ topic }) => {
    if (!topic) return { principles: PBM_PRINCIPLES };
    const q = topic.toLowerCase();
    const matches = PBM_PRINCIPLES.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.summary.toLowerCase().includes(q) ||
        p.cardGameApplication.toLowerCase().includes(q)
    );
    return { principles: matches.length > 0 ? matches : PBM_PRINCIPLES };
  },
});