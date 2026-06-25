import client from './api-client'
import type { FriendRequest, UserProfile } from '../types/api'

export const friendsService = {
  async searchUser(username: string): Promise<UserProfile> {
    const { data } = await client.get<UserProfile>('/users/search', { params: { username } })
    return data
  },
  async sendRequest(to_username: string): Promise<FriendRequest> {
    const { data } = await client.post<FriendRequest>('/friends/requests', { to_username })
    return data
  },
  async listIncoming(): Promise<FriendRequest[]> {
    const { data } = await client.get<FriendRequest[]>('/friends/requests/incoming')
    return data
  },
  async listOutgoing(): Promise<FriendRequest[]> {
    const { data } = await client.get<FriendRequest[]>('/friends/requests/outgoing')
    return data
  },
  async acceptRequest(requestId: string): Promise<FriendRequest> {
    const { data } = await client.post<FriendRequest>(`/friends/requests/${requestId}/accept`)
    return data
  },
  async rejectRequest(requestId: string): Promise<void> {
    await client.post(`/friends/requests/${requestId}/reject`)
  },
  async cancelRequest(requestId: string): Promise<void> {
    await client.delete(`/friends/requests/${requestId}`)
  },
  async listFriends(): Promise<UserProfile[]> {
    const { data } = await client.get<UserProfile[]>('/friends')
    return data
  },
  async blockUser(userId: string): Promise<void> {
    await client.post(`/friends/${userId}/block`)
  },
  async unblockUser(userId: string): Promise<void> {
    await client.delete(`/friends/${userId}/block`)
  },
}
