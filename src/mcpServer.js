import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { researchSchema } from "./schemas.js";
import { generateResearchReport } from "./researcher.js";

/**
 * Sets up and returns the MCP Server instance
 * @returns {McpServer}
 */
export function setupServer() {
    const server = new McpServer({
        name: "market-research-agent",
        version: "1.0.0"
    });

    server.tool(
        "generate_research",
        "Generate a market research report for a given industry",
        researchSchema.shape,
        async (args) => {
            try {
                const result = generateResearchReport(args);
                return {
                    content: [
                        {
                            type: "text",
                            text: JSON.stringify(result, null, 2)
                        }
                    ]
                };
            } catch (err) {
                return {
                    content: [
                        {
                            type: "text",
                            text: `Research failed: ${err.message}`
                        }
                    ],
                    isError: true
                };
            }
        }
    );

    return server;
}
