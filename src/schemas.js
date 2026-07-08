import { z } from "zod";

export const researchMarketSchema = z.object({
    topic: z.string().describe("The market topic or keyword to research"),
    region: z.string().default("Global").describe("The geographical region to focus on")
});
