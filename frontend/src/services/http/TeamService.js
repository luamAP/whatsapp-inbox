import { httpClient } from "./httpClient";

export class TeamService {
  constructor(client = httpClient) {
    this.client = client;
  }

  list(params = {}) {
    return this.client.get("/v1/teams/", params);
  }

  get(id) {
    return this.client.get(`/v1/teams/${id}/`);
  }

  create(payload) {
    return this.client.post("/v1/teams/", payload);
  }

  update(id, payload) {
    return this.client.patch(`/v1/teams/${id}/`, payload);
  }

  remove(id) {
    return this.client.delete(`/v1/teams/${id}/`);
  }

  addMember(teamId, userId) {
    return this.client.post(`/v1/teams/${teamId}/members/`, { user_id: userId });
  }

  removeMember(teamId, userId) {
    return this.client.delete(`/v1/teams/${teamId}/members/${userId}/`);
  }

  static list(params = {}) {
    return teamService.list(params);
  }

  static get(id) {
    return teamService.get(id);
  }

  static create(payload) {
    return teamService.create(payload);
  }

  static update(id, payload) {
    return teamService.update(id, payload);
  }

  static remove(id) {
    return teamService.remove(id);
  }

  static addMember(teamId, userId) {
    return teamService.addMember(teamId, userId);
  }

  static removeMember(teamId, userId) {
    return teamService.removeMember(teamId, userId);
  }
}

export const teamService = new TeamService();

export default teamService;
