import { create } from 'zustand'
import type { FriendRequest, UserProfile } from '../types/api'

interface FriendsState {
  friends: UserProfile[]
  incoming: FriendRequest[]
  outgoing: FriendRequest[]
  setFriends: (friends: UserProfile[]) => void
  setIncoming: (reqs: FriendRequest[]) => void
  setOutgoing: (reqs: FriendRequest[]) => void
  addIncoming: (req: FriendRequest) => void
  removeRequest: (id: string) => void
  addFriend: (user: UserProfile) => void
}

export const useFriendsStore = create<FriendsState>((set) => ({
  friends: [],
  incoming: [],
  outgoing: [],
  setFriends: (friends) => set({ friends }),
  setIncoming: (reqs) => set({ incoming: reqs }),
  setOutgoing: (reqs) => set({ outgoing: reqs }),
  addIncoming: (req) => set((s) => ({ incoming: [req, ...s.incoming] })),
  removeRequest: (id) =>
    set((s) => ({
      incoming: s.incoming.filter((r) => r.id !== id),
      outgoing: s.outgoing.filter((r) => r.id !== id),
    })),
  addFriend: (user) =>
    set((s) => ({
      friends: s.friends.some((f) => f.id === user.id) ? s.friends : [user, ...s.friends],
    })),
}))
