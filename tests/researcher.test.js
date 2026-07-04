import { generateResearchReport } from "../src/researcher.js";

describe("Researcher Logic", () => {
    it("should generate report with competitors", () => {
        const result = generateResearchReport({
            industry: "AI Agents",
            competitors: ["Competitor A", "Competitor B"],
            targetAudience: "Developers"
        });
        expect(result.industry).toBe("AI Agents");
        expect(result.findings[1]).toContain("Competitor A");
    });
});
