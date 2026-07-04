# Market Research Agent MCP Server

A professional-grade Model Context Protocol (MCP) server that generates mock market research reports for given industries.

## Features

- **Automated Research**: Creates basic market research findings including target audience and competitor analysis.
- **Validation**: Strict schema validation using `zod`.
- **Testing**: Includes `jest` tests.
- **Code Quality**: Enforced via `eslint` and `prettier`.

## Tools

### `generate_research`
Generate a market research report for a given industry.

**Arguments:**
- `industry` (string): The industry to research.
- `competitors` (array of strings, optional): A list of competitor names to include in the research.
- `targetAudience` (string, optional): The target audience for the product/service.

## Usage with Claude Desktop

Add this to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "market-research": {
      "command": "node",
      "args": [
        "E:/Projects/nxm-project75-state/market-research-agent/index.js"
      ]
    }
  }
}
```

## Development

```bash
# Install dependencies
npm install

# Run tests
npm test

# Run linter
npm run lint

# Format code
npm run format
```
