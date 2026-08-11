# market-research-agent

AI agent for market analysis and competitive intelligence

## Quick Start

```bash
npm install
cp .env.example .env
# Edit .env with your credentials
npm run dev
```

## Environment Variables

| Variable | Required |
|----------|----------|
| `OPENAI_API_KEY` | Required |

Copy `.env.example` to `.env` and fill in values.


## Tools

- **analyze_market** — Generate market analysis for an industry
- **compare_competitors** — Compare competitors across dimensions

## Docker

```bash
docker build -t market-research-agent .
docker run -p 8080:8080 --env-file .env market-research-agent
```

## Health Check

```bash
curl http://localhost:8080/health
```

## API

Connect via MCP protocol:
- **SSE endpoint:** `http://localhost:8080/sse`
- **Message endpoint:** `http://localhost:8080/message`

## License

MIT
