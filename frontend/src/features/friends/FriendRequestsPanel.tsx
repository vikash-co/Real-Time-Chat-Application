import { useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { friendsService } from '../../services/friends.service'
import { chatService } from '../../services/chat.service'
import { useFriendsStore } from '../../stores/friends.store'
import { useChatStore } from '../../stores/chat.store'

interface Props {
  onClose: () => void
}

export function FriendRequestsPanel({ onClose }: Props) {
  const qc = useQueryClient()
  const { incoming, outgoing, setIncoming, setOutgoing, removeRequest } =
    useFriendsStore()

  const { data: incomingData } = useQuery({
    queryKey: ['friend-requests', 'incoming'],
    queryFn: () => friendsService.listIncoming(),
  })
  const { data: outgoingData } = useQuery({
    queryKey: ['friend-requests', 'outgoing'],
    queryFn: () => friendsService.listOutgoing(),
  })

  useEffect(() => { if (incomingData) setIncoming(incomingData) }, [incomingData])
  useEffect(() => { if (outgoingData) setOutgoing(outgoingData) }, [outgoingData])

  const setChats = useChatStore((s) => s.setChats)

  const accept = useMutation({
    mutationFn: async (req: { id: string; from_user_id: string }) => {
      const result = await friendsService.acceptRequest(req.id)
      // Auto-create the DM so both sides see it in their sidebar immediately
      await chatService.getOrCreateDirect(req.from_user_id)
      return result
    },
    onSuccess: async (_, req) => {
      removeRequest(req.id)
      // Refresh friends list
      const friends = await friendsService.listFriends()
      useFriendsStore.getState().setFriends(friends)
      // Refresh chat list so new DM appears in sidebar
      const chats = await chatService.listChats()
      setChats(chats.items)
      qc.invalidateQueries({ queryKey: ['friends'] })
      qc.invalidateQueries({ queryKey: ['chats'] })
    },
  })

  const reject = useMutation({
    mutationFn: (id: string) => friendsService.rejectRequest(id),
    onSuccess: (_, id) => removeRequest(id),
  })

  const cancel = useMutation({
    mutationFn: (id: string) => friendsService.cancelRequest(id),
    onSuccess: (_, id) => removeRequest(id),
  })

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <div className="bg-gray-800 rounded-2xl p-6 w-full max-w-md shadow-xl max-h-[80vh] flex flex-col">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-100">Friend Requests</h2>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-200 text-xl leading-none">
            ×
          </button>
        </div>

        <div className="overflow-y-auto flex-1 space-y-4">
          {incoming.length > 0 && (
            <section>
              <h3 className="text-xs text-gray-500 uppercase tracking-wider mb-2">Incoming</h3>
              <ul className="space-y-2">
                {incoming.map((req) => (
                  <li key={req.id} className="flex items-center justify-between bg-gray-700 rounded-xl px-4 py-3">
                    <div>
                      <p className="text-sm text-gray-100">{req.from_display_name}</p>
                      <p className="text-xs text-gray-400">@{req.from_username}</p>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => accept.mutate({ id: req.id, from_user_id: req.from_user_id })}
                        disabled={accept.isPending}
                        className="px-3 py-1 text-xs rounded-lg bg-green-600 hover:bg-green-500 text-white"
                      >
                        Accept
                      </button>
                      <button
                        onClick={() => reject.mutate(req.id)}
                        disabled={reject.isPending}
                        className="px-3 py-1 text-xs rounded-lg bg-gray-600 hover:bg-gray-500 text-gray-200"
                      >
                        Reject
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {outgoing.length > 0 && (
            <section>
              <h3 className="text-xs text-gray-500 uppercase tracking-wider mb-2">Sent</h3>
              <ul className="space-y-2">
                {outgoing.map((req) => (
                  <li key={req.id} className="flex items-center justify-between bg-gray-700 rounded-xl px-4 py-3">
                    <div>
                      <p className="text-sm text-gray-100">{req.to_display_name}</p>
                      <p className="text-xs text-gray-400">@{req.to_username}</p>
                    </div>
                    <button
                      onClick={() => cancel.mutate(req.id)}
                      disabled={cancel.isPending}
                      className="px-3 py-1 text-xs rounded-lg bg-gray-600 hover:bg-gray-500 text-gray-200"
                    >
                      Cancel
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          )}

          {incoming.length === 0 && outgoing.length === 0 && (
            <p className="text-sm text-gray-500 text-center py-8">No pending requests</p>
          )}
        </div>
      </div>
    </div>
  )
}
