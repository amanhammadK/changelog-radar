import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { z } from "zod";
import { run } from "./agent.js";

export const server = new Server(
  { name: "market-research-agent", version: "1.0.0" },
  { capabilities: { tools: {} } }
);

server.setRequestHandler("list_tools", async () => ({
  tools: [
    {
      name: "research_market",
      description: "Research a market or segment and produce a structured brief",
      inputSchema: {
        type: "object",
        properties: {
          segment: { type: "string", description: "Market or segment" },
          region: { type: "string", description: "Geography" },
          question: { type: "string", description: "Specific question" },
        },
        required: ["segment"],
      },
    },
  ],
}));

server.setRequestHandler("call_tool", async (request) => {
  const { name, arguments: args } = request.params;
  if (name === "research_market") {
    const result = await run(args);
    return { content: [{ type: "text", text: JSON.stringify(result, null, 2) }] };
  }
  throw new Error("Unknown tool");
});
