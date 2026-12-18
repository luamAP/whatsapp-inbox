import { httpClient } from "./httpClient";

export class AgentService {
  constructor(client = httpClient) {
    this.client = client;
  }

  list(params = {}) {
    return this.client.get("/v1/agents/", params);
  }

  get(id) {
    return this.client.get(`/v1/agents/${id}/`);
  }

  create(payload) {
    return this.client.post("/v1/agents/", payload);
  }

  update(id, payload) {
    return this.client.patch(`/v1/agents/${id}/`, payload);
  }

  remove(id) {
    return this.client.delete(`/v1/agents/${id}/`);
  }

  activate(id) {
    return this.client.post(`/v1/agents/${id}/activate/`);
  }

  deactivate(id) {
    return this.client.post(`/v1/agents/${id}/deactivate/`);
  }

  static list(params = {}) {
    return agentService.list(params);
  }

  static get(id) {
    return agentService.get(id);
  }

  static create(payload) {
    return agentService.create(payload);
  }

  static update(id, payload) {
    return agentService.update(id, payload);
  }

  static remove(id) {
    return agentService.remove(id);
  }

  static activate(id) {
    return agentService.activate(id);
  }

  static deactivate(id) {
    return agentService.deactivate(id);
  }
}

export const agentService = new AgentService();

export default agentService;
