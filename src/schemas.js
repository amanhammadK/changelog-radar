import { z } from "zod";

export const researchSchema = z.object({
    industry: z.string().min(1).describe("The industry to research"),
    competitors: z
        .array(z.string())
        .optional()
        .describe("A list of competitor names to include in the research"),
    targetAudience: z.string().optional().describe("The target audience for the product/service")
});
