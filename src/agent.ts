import { chat, extractJSON, isConfigured } from "./llm.js";
export interface MarketBrief {
  size: string;
  trends: string[];
  competitors: string[];
  opportunities: string[];
  risks: string[];
}

export async function research(segment: string, region?: string, question?: string): Promise<MarketBrief> {
  const system = "You are a market research analyst. Provide a structured brief.";
  const user = `Segment: ${segment}\nRegion: ${region || "global"}\nQuestion: ${question || "overview"}`;
  return extractJSON<MarketBrief>(system, user);
}

export async function run(args: any): Promise<any> {
  const brief = await research(args.segment, args.region, args.question);
  return { configured: isConfigured(), ...brief };
}
