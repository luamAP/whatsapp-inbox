import { describe, expect, it, vi } from "vitest";
import { AgentService } from "../services/http/AgentService.js";
import { TeamService } from "../services/http/TeamService.js";

describe("AgentService and TeamService", () => {
  it("dispatches AgentService CRUD and activation endpoints", async () => {
    const mockClient = {
      get: vi.fn(async () => ({ results: [] })),
      post: vi.fn(async () => ({ id: 1 })),
      patch: vi.fn(async () => ({ id: 1 })),
      delete: vi.fn(async () => ({})),
    };

    const agentService = new AgentService(mockClient);

    await agentService.list({ role: "AGENT" });
    await agentService.get(5);
    await agentService.create({ email: "a@b.com", username: "a", password: "123" });
    await agentService.update(5, { display_name: "Updated" });
    await agentService.remove(5);
    await agentService.activate(5);
    await agentService.deactivate(5);

    expect(mockClient.get).toHaveBeenCalledWith("/v1/agents/", { role: "AGENT" });
    expect(mockClient.get).toHaveBeenCalledWith("/v1/agents/5/");
    expect(mockClient.post).toHaveBeenCalledWith("/v1/agents/", {
      email: "a@b.com",
      username: "a",
      password: "123",
    });
    expect(mockClient.patch).toHaveBeenCalledWith("/v1/agents/5/", { display_name: "Updated" });
    expect(mockClient.delete).toHaveBeenCalledWith("/v1/agents/5/");
    expect(mockClient.post).toHaveBeenCalledWith("/v1/agents/5/activate/");
    expect(mockClient.post).toHaveBeenCalledWith("/v1/agents/5/deactivate/");
  });

  it("dispatches TeamService CRUD and member endpoints", async () => {
    const mockClient = {
      get: vi.fn(async () => ({ results: [] })),
      post: vi.fn(async () => ({ id: 2 })),
      patch: vi.fn(async () => ({ id: 2 })),
      delete: vi.fn(async () => ({})),
    };

    const teamService = new TeamService(mockClient);

    await teamService.list();
    await teamService.get(2);
    await teamService.create({ name: "Suporte" });
    await teamService.update(2, { description: "N1" });
    await teamService.remove(2);
    await teamService.addMember(2, 9);
    await teamService.removeMember(2, 9);

    expect(mockClient.get).toHaveBeenCalledWith("/v1/teams/", {});
    expect(mockClient.get).toHaveBeenCalledWith("/v1/teams/2/");
    expect(mockClient.post).toHaveBeenCalledWith("/v1/teams/", { name: "Suporte" });
    expect(mockClient.patch).toHaveBeenCalledWith("/v1/teams/2/", { description: "N1" });
    expect(mockClient.delete).toHaveBeenCalledWith("/v1/teams/2/");
    expect(mockClient.post).toHaveBeenCalledWith("/v1/teams/2/members/", { user_id: 9 });
    expect(mockClient.delete).toHaveBeenCalledWith("/v1/teams/2/members/9/");
  });
});
