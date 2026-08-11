import re
from collections import Counter


class MarketResearchAgent:
    INDUSTRY_KEYWORDS = {
        "technology": ["software", "saas", "cloud", "ai", "ml", "data", "cybersecurity", "devops", "api", "platform", "tech", "digital", "automation"],
        "healthcare": ["health", "medical", "pharma", "biotech", "clinical", "patient", "diagnostic", "therapeutic", "drug", "hospital"],
        "finance": ["fintech", "banking", "investment", "payment", "insurance", "lending", "credit", "wealth", "trading", "blockchain"],
        "ecommerce": ["ecommerce", "e-commerce", "retail", "marketplace", "storefront", "shopify", "fulfillment", "logistics", "supply chain"],
        "energy": ["renewable", "solar", "wind", "battery", "grid", "oil", "gas", "nuclear", "clean energy", "sustainability"],
        "education": ["edtech", "learning", "training", "course", "university", "school", "e-learning", "lms", "tutoring"],
        "manufacturing": ["manufacturing", "factory", "industrial", "robotics", "iota", "supply chain", "inventory", "production"],
    }

    TREND_SIGNALS = [
        (r'\b(?:growing|growth|increasing|expanding|surge|boom|skyrocket)\b', 2),
        (r'\b(?:declining|decreasing|shrinking|contraction|downturn|slump)\b', -1),
        (r'\b(?:emerging|breakthrough|innovative|disruptive|novel|cutting.edge)\b', 2),
        (r'\b(?:saturated|mature|stagnant|competitive|intense)\b', -1),
        (r'\b(?:ai|artificial intelligence|machine learning|deep learning)\b', 1),
        (r'\b(?:sustainability|green|eco.friendly|carbon neutral)\b', 1),
    ]

    OPPORTUNITY_SIGNALS = [
        (r'\b(?:underserved|untapped|niche|gap|unmet need|opportunity)\b', 2),
        (r'\b(?:demand|need|required|wanted|sought after)\b', 1),
        (r'\b(?:undervalued|affordable|low cost|budget)\b', 1),
    ]

    def research(self, query: str) -> dict:
        query_lower = query.lower()
        words = re.findall(r'\b[a-z]{3,}\b', query_lower)

        industry = self._detect_industry(query_lower)
        keywords = self._extract_keywords(words)
        trend_score = self._compute_trend_score(query_lower)
        opportunities = self._detect_opportunities(query_lower)
        metrics = self._compute_market_metrics(query_lower, trend_score, opportunities)
        report = self._generate_report(industry, keywords, trend_score, opportunities, metrics)

        return {
            "query": query,
            "industry": industry,
            "keywords": keywords,
            "trend_score": round(trend_score, 1),
            "opportunities": opportunities,
            "market_metrics": metrics,
            "report": report,
        }

    def _detect_industry(self, text: str) -> str:
        scores = {}
        for industry, kws in self.INDUSTRY_KEYWORDS.items():
            count = sum(1 for kw in kws if kw in text)
            if count > 0:
                scores[industry] = count
        if scores:
            return max(scores, key=scores.get)
        return "general"

    def _extract_keywords(self, words: list) -> list:
        stop_words = {"the", "and", "for", "with", "that", "this", "are", "was", "have", "has",
                       "will", "can", "should", "must", "shall", "may", "been", "being", "from",
                       "about", "into", "through", "during", "before", "after", "above", "below",
                       "between", "under", "over", "what", "which", "who", "whom", "where", "when"}
        filtered = [w for w in words if w not in stop_words and len(w) >= 3]
        freq = Counter(filtered)
        return [w for w, _ in freq.most_common(10)]

    def _compute_trend_score(self, text: str) -> float:
        score = 0.0
        for pattern, weight in self.TREND_SIGNALS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            score += len(matches) * weight
        return max(-10, min(10, score))

    def _detect_opportunities(self, text: str) -> list:
        found = []
        for pattern, _ in self.OPPORTUNITY_SIGNALS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for m in matches:
                word = m if isinstance(m, str) else m[0] if m else ""
                if word and word not in found:
                    found.append(word)
        return found[:5]

    def _compute_market_metrics(self, text: str, trend_score: float, opportunities: list) -> dict:
        word_count = len(re.findall(r'\b\w+\b', text))
        specificity = min(1.0, word_count / 50)

        trend_label = "Growing" if trend_score > 2 else "Stable" if trend_score >= -1 else "Declining"

        opportunity_density = min(1.0, len(opportunities) / 3)

        complexity = min(1.0, len(set(re.findall(r'\b[a-z]{8,}\b', text))) / 10)

        return {
            "market_size_estimate": self._estimate_size(text),
            "growth_trajectory": trend_label,
            "opportunity_density": round(opportunity_density, 2),
            "market_complexity": round(complexity, 2),
            "data_specificity": round(specificity, 2),
        }

    def _estimate_size(self, text: str) -> str:
        size_match = re.search(r'\$(\d+(?:\.\d+)?)\s*(billion|million|B|M|bn|mn)', text, re.IGNORECASE)
        if size_match:
            return f"${size_match.group(1)}{size_match.group(2)}"

        if any(w in text for w in ["enterprise", "global", "worldwide"]):
            return "Large (Enterprise/Global)"
        if any(w in text for w in ["startup", "niche", "local", "regional"]):
            return "Small-Medium (Niche/Regional)"
        return "Medium (Estimated)"

    def _generate_report(self, industry: str, keywords: list, trend_score: float,
                         opportunities: list, metrics: dict) -> str:
        trend_desc = "positive upward" if trend_score > 2 else "stable" if trend_score >= -1 else "declining"

        parts = [
            f"Market Analysis for {industry.title()} Industry.",
            f"Key terms identified: {', '.join(keywords[:5]) if keywords else 'general market'}.",
            f"Overall trend: {trend_desc} (score: {trend_score:.1f}).",
        ]

        if opportunities:
            parts.append(f"Identified opportunities: {', '.join(opportunities)}.")
        else:
            parts.append("No specific opportunities detected in query.")

        parts.append(f"Estimated market size: {metrics['market_size_estimate']}.")
        parts.append(f"Growth trajectory: {metrics['growth_trajectory']}.")
        return " ".join(parts)


if __name__ == "__main__":
    agent = MarketResearchAgent()
    print(agent.research("AI agents market opportunity in growing healthcare industry"))
