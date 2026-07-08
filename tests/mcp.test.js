import { MarketResearchServer } from "../src/mcpServer.js";

describe("MarketResearchServer", () => {
    let serverInstance;

    beforeEach(() => {
        serverInstance = new MarketResearchServer();
    });

    it("should initialize server", () => {
        expect(serverInstance.getServer()).toBeDefined();
    });
});
