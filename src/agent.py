import re
import math
from collections import Counter


class MarketResearchAgent:

    INDUSTRY_TAXONOMY = {
        "healthcare": ["healthcare", "health", "medical", "pharma", "biotech", "clinical", "hospital", "diagnostic", "telehealth", "digital health", "medtech", "wellness"],
        "fintech": ["fintech", "finance", "banking", "investment", "payment", "insurance", "lending", "credit", "wealth", "trading", "blockchain", "defi", "neobank"],
        "ecommerce": ["ecommerce", "e-commerce", "retail", "marketplace", "storefront", "shopify", "fulfillment", "logistics", "d2c", "direct to consumer"],
        "saas": ["saas", "software", "cloud", "platform", "api", "developer tools", "b2b", "enterprise software", "subscription", "x-as-a-service"],
        "ai_ml": ["ai", "artificial intelligence", "machine learning", "deep learning", "nlp", "computer vision", "generative ai", "llm", "foundation model"],
        "education": ["edtech", "education", "learning", "training", "course", "university", "school", "e-learning", "lms", "tutoring"],
        "energy": ["energy", "renewable", "solar", "wind", "battery", "grid", "oil", "gas", "nuclear", "clean energy", "sustainability"],
        "manufacturing": ["manufacturing", "factory", "industrial", "robotics", "iot", "supply chain", "inventory", "production", "automation"],
        "media": ["media", "entertainment", "streaming", "gaming", "content", "social media", "news", "publishing", "advertising", "marketing"],
        "real_estate": ["real estate", "proptech", "property", "housing", "construction", "smart building", "facility management"],
        "transportation": ["mobility", "transportation", "logistics", "autonomous", "ev", "electric vehicle", "fleet", "ride-sharing", "delivery"],
        "agriculture": ["agtech", "agriculture", "farming", "food", "precision agriculture", "vertical farming", "supply chain"],
        "cybersecurity": ["cybersecurity", "security", "infosec", "threat detection", "encryption", "zero trust", "compliance"],
        "aerospace": ["aerospace", "defense", "satellite", "space", "drone", "aviation"],
        "telecommunications": ["telecom", "5g", "connectivity", "network", "broadband", "wireless"],
    }

    GROWTH_SIGNALS = [
        (r'\b(?:growing|growth|expanding|expansion|emerging|surge|surging|boom|booming|soaring|skyrocket|accelerat)\b', 2),
        (r'\b(?:increasing|rising|upward|uptrend|outperform|exceed|exceeded|record\s+high)\b', 1.5),
        (r'\b(?:doubled|tripling|exponential|hyper[\s-]*growth|rapid\s+adoption)\b', 2.5),
    ]

    DECLINE_SIGNALS = [
        (r'\b(?:shrinking|declining|decline|saturated|mature|stagnant|slowing|downturn|downturn|recession)\b', -2),
        (r'\b(?:decreasing|falling|downward|downtrend|underperform|contracting|contraction)\b', -1.5),
        (r'\b(?:obsolete|legacy|disrupted|consolidat|consolidation|layoff|layoffs|closure)\b', -2),
    ]

    TECHNOLOGY_SIGNALS = [
        (r'\b(?:ai|artificial\s+intelligence|machine\s+learning|deep\s+learning|generative\s+ai|llm)\b', "AI/ML"),
        (r'\b(?:blockchain|web3|defi|decentralized|smart\s+contract|token)\b', "Blockchain/Web3"),
        (r'\b(?:cloud|aws|azure|gcp|serverless|saas|paas|iaas)\b', "Cloud"),
        (r'\b(?:iot|internet\s+of\s+things|edge\s+computing|sensor)\b', "IoT/Edge"),
        (r'\b(?:ar|vr|mixed\s+reality|metaverse|spatial\s+computing)\b', "AR/VR"),
        (r'\b(?:quantum|qubit|quantum\s+computing)\b', "Quantum"),
        (r'\b(?:5g|6g|wireless|connectivity|network)\b', "5G/Connectivity"),
        (r'\b(?:autonomous|self[\s-]*driving|driverless|robotaxi)\b', "Autonomy"),
        (r'\b(?:biotech|gene\s+therapy|crispr|mrna|precision\s+medicine)\b', "Biotech"),
        (r'\b(?:clean\s+tech|green|sustainable|carbon|esg|renewable)\b', "CleanTech"),
    ]

    MARKET_SIZE_PATTERNS = [
        (r'\$(\d+(?:\.\d+)?)\s*(trillion|billion|million|bn|mn|t|b|m)\b', None),
        (r'(\d+(?:\.\d+)?)\s*(trillion|billion|million|bn|mn|t|b|m)\s*(?:market|industry|sector|revenue)', None),
        (r'(?:valued|estimated|worth|size)\s+(?:at|of)?\s*\$?\s*(\d+(?:\.\d+)?)\s*(trillion|billion|million|bn|mn|t|b|m)', None),
    ]

    COMPETITOR_KEYWORDS = ["competitor", "competing", "rival", "alternative", "vs", "versus", "compared to", "market leader", "dominant player", "key player"]

    OPPORTUNITY_KEYWORDS = ["opportunity", "gap", "underserved", "unmet need", "blue ocean", "white space", "niche", "untapped", "emerging need", "demand"]
    THREAT_KEYWORDS = ["threat", "risk", "challenge", "barrier", "regulation", "competition", "disruption", "obsolescence", "commoditization"]

    def search(self, query: str) -> dict:
        query_lower = query.lower()
        words = re.findall(r'\b[a-z][a-z0-9]{2,}\b', query_lower)

        industry = self._detect_industry(query_lower)
        keywords = self._extract_keywords(words)
        trend_score = self._compute_trend_score(query_lower)
        opportunities = self._detect_opportunities(query_lower)
        technologies = self._detect_technologies(query_lower)
        metrics = self._compute_market_metrics(query_lower, trend_score, opportunities, industry)
        report = self._generate_report(industry, keywords, trend_score, opportunities, technologies, metrics)

        return {
            "query": query,
            "industry": industry,
            "keywords": keywords,
            "trend_score": round(trend_score, 1),
            "opportunities": opportunities,
            "technologies": technologies,
            "market_metrics": metrics,
            "report": report,
        }

    def _detect_industry(self, text: str) -> str:
        scores = {}
        for industry, keywords in self.INDUSTRY_TAXONOMY.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[industry] = score
        if scores:
            return max(scores, key=scores.get)
        return "general"

    def _extract_keywords(self, words: list) -> list:
        stop = {
            "the", "a", "an", "and", "or", "for", "with", "that", "this", "are",
            "was", "were", "have", "has", "had", "been", "will", "would", "can",
            "could", "should", "must", "shall", "may", "might", "do", "does",
            "did", "to", "of", "in", "on", "at", "by", "from", "as", "into",
            "through", "during", "before", "after", "about", "between", "under",
            "over", "than", "then", "so", "no", "not", "only", "own", "such",
            "each", "every", "both", "few", "more", "most", "some", "any",
            "all", "also", "just", "too", "very", "how", "what", "which",
            "who", "whom", "where", "when", "why", "it", "its", "they",
            "them", "their", "we", "our", "you", "your", "he", "she", "his",
            "her", "my", "me", "i",
        }
        filtered = [w for w in words if w not in stop and len(w) >= 3]
        freq = Counter(filtered)
        return [w for w, _ in freq.most_common(10)]

    def _compute_trend_score(self, text: str) -> float:
        score = 0.0
        for pattern, weight in self.GROWTH_SIGNALS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            score += len(matches) * weight
        for pattern, weight in self.DECLINE_SIGNALS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            score += len(matches) * weight
        return max(-10, min(10, score))

    def _detect_technologies(self, text: str) -> list:
        found = []
        for pattern, tech in self.TECHNOLOGY_SIGNALS:
            if re.search(pattern, text, re.IGNORECASE):
                if tech not in found:
                    found.append(tech)
        return found

    def _detect_opportunities(self, text: str) -> list:
        found = []
        for kw in self.OPPORTUNITY_KEYWORDS:
            if kw in text:
                found.append(kw.title())
        return found[:5]

    def _detect_threats(self, text: str) -> list:
        found = []
        for kw in self.THREAT_KEYWORDS:
            if kw in text:
                found.append(kw.title())
        return found[:5]

    def _detect_competitors(self, text: str) -> list:
        found = []
        for kw in self.COMPETITOR_KEYWORDS:
            if kw in text:
                found.append(kw)
        return found[:5]

    def _estimate_market_size(self, text: str) -> str:
        for pattern, _ in self.MARKET_SIZE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                groups = match.groups()
                return f"${groups[0]} {groups[1]}"
        return "Not specified in query"

    def _compute_market_metrics(self, text: str, trend_score: float, opportunities: list, industry: str) -> dict:
        word_count = len(re.findall(r'\b\w+\b', text))
        specificity = min(1.0, word_count / 50)

        if trend_score > 3:
            growth_label = "High Growth"
        elif trend_score > 1:
            growth_label = "Moderate Growth"
        elif trend_score > -1:
            growth_label = "Stable"
        elif trend_score > -3:
            growth_label = "Declining"
        else:
            growth_label = "Rapid Decline"

        competitors = self._detect_competitors(text)
        if len(competitors) >= 3:
            competition = "High"
        elif len(competitors) >= 1:
            competition = "Moderate"
        else:
            competition = "Low (no competitors mentioned)"

        threats = self._detect_threats(text)

        return {
            "market_size": self._estimate_market_size(text),
            "growth_trajectory": growth_label,
            "competition_level": competition,
            "opportunity_density": round(min(1.0, len(opportunities) / 3), 2),
            "threat_count": len(threats),
            "specificity": round(specificity, 2),
        }

    def _generate_report(self, industry, keywords, trend_score, opportunities, technologies, metrics) -> str:
        parts = []

        parts.append(f"Market Analysis: {industry.replace('_', ' ').title()} Industry.")

        if keywords:
            parts.append(f"Key terms identified: {', '.join(keywords[:5])}.")

        if trend_score > 2:
            trend_desc = "strong positive momentum"
        elif trend_score > 0:
            trend_desc = "moderate growth signals"
        elif trend_score > -2:
            trend_desc = "stable with mixed signals"
        else:
            trend_desc = "declining or contracting"
        parts.append(f"Overall trend: {trend_desc} (score: {trend_score:.1f}).")

        if technologies:
            parts.append(f"Technology themes: {', '.join(technologies)}.")

        if opportunities:
            parts.append(f"Opportunities: {', '.join(opportunities)}.")

        threats = self._detect_threats(" ".join(keywords))
        if threats:
            parts.append(f"Threats: {', '.join(threats)}.")

        parts.append(f"Market size: {metrics['market_size']}.")
        parts.append(f"Competition: {metrics['competition_level']}.")

        return " ".join(parts)


if __name__ == "__main__":
    agent = MarketResearchAgent()
    print(agent.search("AI agents market opportunity in growing healthcare industry with emerging demand"))
