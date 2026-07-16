# Market Research Agent

![Version](https://img.shields.io/badge/version-2.0.0-blue)
![Node](https://img.shields.io/badge/node-20-green)
![License](https://img.shields.io/badge/license-MIT-green)
![CI](https://img.shields.io/badge/CI-passing-brightgreen)

An MCP (Model Context Protocol) server agent that simulates generating comprehensive market research reports. Built with the official `@modelcontextprotocol/sdk`, this agent accepts a topic and optional region, then returns estimated market size, growth rates, key trends, and major players.

```
┌─────────────────────────────────────────────────────────────┐
│                   Market Research Agent                     │
│                        v2.0.0                               │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│   ┌──────────┐    ┌──────────────┐    ┌───────────────────┐ │
│   │  Client  │───▶│  MCP SDK     │───▶│  research_market  │ │
│   │  (stdio) │◀───│  Transport   │◀───│  Tool Handler     │ │
│   └──────────┘    └──────────────┘    └───────────────────┘ │
│                                                             │
│   ┌────────────────────────────────────────────────────┐    │
│   │  Research Engine                                    │    │
│   │  ┌──────────────┐  ┌──────────┐  ┌─────────────┐  │    │
│   │  │ Market Size  │─▶│ Growth   │─▶│ Key Trends  │  │    │
│   │  │ Estimator    │  │ Analyzer │  │ Identifier  │  │    │
│   │  └──────────────┘  └──────────┘  └─────────────┘  │    │
│   │  ┌──────────────────────────────────────────┐      │    │
│   │  │ Competitive Landscape Mapper             │      │    │
│   │  └──────────────────────────────────────────┘      │    │
│   └────────────────────────────────────────────────────┘    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Features

- **Market Research Simulation**: Generates mock market reports for any topic
- **Regional Analysis**: Supports optional region parameter for targeted analysis
- **Market Size Estimation**: Provides randomized but realistic market size figures
- **Growth Rate Analysis**: Calculates compound annual growth rate (CAGR) estimates
- **Trend Identification**: Extracts key trends relevant to the researched topic
- **Competitive Landscape**: Lists major players in the market space
- **Input Validation**: Uses Zod schemas for robust input validation
- **MCP Compliant**: Fully compatible with the Model Context Protocol specification

## Quick Start

### Prerequisites

- Node.js 20+
- npm

### Installation

```bash
# Clone the repository
git clone https://github.com/amanhammadK/market-research-agent.git
cd market-research-agent

# Install dependencies
npm install

# Run the agent
node index.js
```

## API / Tool Reference

| Tool | Description | Parameters | Returns |
|------|-------------|------------|---------|
| `research_market` | Simulate compiling a market research report | `topic` (string, required), `region` (string, optional) | JSON object with `topic`, `region`, `estimatedMarketSize`, `growthRate`, `keyTrends`, `majorPlayers` |

### Example Usage

```json
{
  "topic": "AI in Healthcare",
  "region": "North America"
}
```

### Example Response

```json
{
  "topic": "AI in Healthcare",
  "region": "North America",
  "estimatedMarketSize": "$523 Billion",
  "growthRate": "12.4% CAGR",
  "keyTrends": [
    "Increasing adoption of AI in AI in Healthcare",
    "Shift towards sustainable and eco-friendly alternatives"
  ],
  "majorPlayers": [
    "AlphaCorp",
    "BetaTech",
    "Gamma Solutions"
  ]
}
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `3000` | Server port |
| `NODE_ENV` | `development` | Environment mode |
| `LOG_LEVEL` | `info` | Logging level |
| `AGENT_NAME` | `market-research-agent` | Agent identifier |
| `AGENT_VERSION` | `2.0.0` | Agent version |

## Docker Usage

### Build and Run

```bash
# Build the image
docker build -t market-research-agent .

# Run the container
docker run --rm -it market-research-agent
```

### Docker Compose

```yaml
services:
  agent:
    build: .
    ports:
      - "3000:3000"
    environment:
      - NODE_ENV=production
      - LOG_LEVEL=info
```

## Development Guide

### Project Structure

```
market-research-agent/
├── .github/workflows/     # CI pipeline
├── src/
│   ├── mcpServer.js       # MCP server implementation
│   ├── researcher.js      # Mock research logic
│   └── schemas.js         # Zod validation schemas
├── tests/                 # Jest test suite
├── .env.example           # Environment template
├── .gitignore
├── .prettierrc
├── Dockerfile             # Multi-stage production build
├── eslint.config.js
├── index.js               # Entry point
├── jest.config.js
├── nxm.yaml               # NXM agent manifest
├── package-lock.json
└── package.json
```

### Scripts

```bash
npm test       # Run tests
npm run lint   # Lint source code
npm run format # Format code with Prettier
```

### Testing

This project uses Jest for testing. Tests are located in the `tests/` directory.

```bash
# Run all tests
npm test

# Run with coverage
npx jest --coverage
```

### Linting and Formatting

```bash
# Lint
npm run lint

# Format
npm run format
```

### Adding a New Tool

1. Define a Zod schema in `src/schemas.js`
2. Add the tool definition in the `ListToolsRequestSchema` handler in `src/mcpServer.js`
3. Add the tool logic in the `CallToolRequestSchema` handler
4. Write tests in the `tests/` directory
5. Update the API reference table in this README

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Commit your changes (`git commit -m 'feat: add my feature'`)
4. Push to the branch (`git push origin feature/my-feature`)
5. Open a Pull Request

## License

MIT License

Copyright (c) 2026 Aman Hammad

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
