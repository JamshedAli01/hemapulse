import { apiClient } from './apiClient';

export const adminService = {
  summary: () => apiClient.get('/api/admin/summary').then((r) => r.data),
  users: (params?: Record<string, string | number | boolean>) =>
    apiClient.get('/api/admin/users', { params }).then((r) => r.data),
  updateUser: (id: number, data: Record<string, unknown>) =>
    apiClient.patch(`/api/admin/users/${id}`, data).then((r) => r.data),
  deleteUser: (id: number) =>
    apiClient.delete(`/api/admin/users/${id}`).then((r) => r.data),
  donors: (params?: Record<string, string>) =>
    apiClient.get('/api/admin/donors', { params }).then((r) => r.data),
  updateDonor: (id: number, data: Record<string, unknown>) =>
    apiClient.patch(`/api/admin/donors/${id}`, data).then((r) => r.data),
  requests: (params?: Record<string, string>) =>
    apiClient.get('/api/admin/requests', { params }).then((r) => r.data),
  verifyRequest: (id: number, notes?: string) =>
    apiClient.post(`/api/admin/requests/${id}/verify`, null, { params: { notes } }).then((r) => r.data),
  cancelRequest: (id: number) =>
    apiClient.post(`/api/admin/requests/${id}/cancel`).then((r) => r.data),
  hospitals: (search?: string) =>
    apiClient.get('/api/admin/hospitals', { params: { search } }).then((r) => r.data),
  matches: () => apiClient.get('/api/admin/matches').then((r) => r.data),
  cancelMatch: (id: number) =>
    apiClient.delete(`/api/admin/matches/${id}`).then((r) => r.data),
  runMatching: (requestId: number) =>
    apiClient.post(`/api/admin/requests/${requestId}/run-matching`).then((r) => r.data),
  donations: () => apiClient.get('/api/admin/donations').then((r) => r.data),
  updateDonation: (id: number, data: Record<string, unknown>) =>
    apiClient.patch(`/api/admin/donations/${id}`, data).then((r) => r.data),
  notifications: (statusFilter?: string) =>
    apiClient.get('/api/admin/notifications', { params: { status_filter: statusFilter } }).then((r) => r.data),
  retryNotification: (id: number) =>
    apiClient.post(`/api/admin/notifications/${id}/retry`).then((r) => r.data),
  aiAnalyses: () => apiClient.get('/api/admin/ai-analyses').then((r) => r.data),
  reports: () => apiClient.get('/api/admin/reports').then((r) => r.data),
  audit: () => apiClient.get('/api/admin/audit').then((r) => r.data),
  exportUsersCsv: () => apiClient.get('/api/admin/reports/export', { responseType: 'blob' }).then((r) => r.data),
};
