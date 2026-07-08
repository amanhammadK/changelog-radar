import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { CallToolRequestSchema, ListToolsRequestSchema } from "@modelcontextprotocol/sdk/types.js";
import { researchMarketSchema } from "./schemas.js";

export class MarketResearchServer {
    constructor() {
        this.server = new Server(
            {
                name: "market-research-agent",
                version: "1.0.0"
            },
            {
                capabilities: {
                    tools: {}
                }
            }
        );

        this.setupHandlers();
    }

    setupHandlers() {
        this.server.setRequestHandler(ListToolsRequestSchema, async () => {
            return {
                tools: [
                    {
                        name: "research_market",
                        description: "Simulate scraping and compiling a market research report.",
                        inputSchema: {
                            type: "object",
                            properties: {
                                topic: { type: "string" },
                                region: { type: "string" }
                            },
                            required: ["topic"]
                        }
                    }
                ]
            };
        });

        this.server.setRequestHandler(CallToolRequestSchema, async (request) => {
            try {
                if (request.params.name === "research_market") {
                    const args = researchMarketSchema.parse(request.params.arguments);

                    const mockData = {
                        topic: args.topic,
                        region: args.region,
                        estimatedMarketSize: `$${Math.floor(Math.random() * 900) + 100} Billion`,
                        growthRate: `${(Math.random() * 15).toFixed(1)}% CAGR`,
                        keyTrends: [
                            `Increasing adoption of AI in ${args.topic}`,
                            "Shift towards sustainable and eco-friendly alternatives"
                        ],
                        majorPlayers: ["AlphaCorp", "BetaTech", "Gamma Solutions"]
                    };

                    return {
                        content: [{ type: "text", text: JSON.stringify(mockData, null, 2) }]
                    };
                }

                throw new Error(`Unknown tool: ${request.params.name}`);
            } catch (error) {
                if (error.name === "ZodError") {
                    throw new Error(`Validation Error: ${error.message}`, { cause: error });
                }
                throw error;
            }
        });
    }

    getServer() {
        return this.server;
    }
}
