/**
 * Wires WebSocket events to the chat store and friends store.
 * Call once at app root after authentication.
 */
import { useEffect } from 'react'
import { wsClient } from '../websocket/ws-client'
import { useChatStore } from '../stores/chat.store'
import { useAuthStore } from '../stores/auth.store'
import { useFriendsStore } from '../stores/friends.store'
import { playMessageSound } from './useNotificationSound'
import { friendsService } from '../services/friends.service'
import { chatService } from '../services/chat.service'
import type {
  WsFriendRequestAccepted,
  WsMessageCreated,
  WsMessageDeleted,
  WsMessageEdited,
  WsMessagePinned,
  WsMessageReaction,
  WsMessageRead,
  WsTypingEvent,
} from '../types/ws'
import type { Message } from '../types/api'

export function useWsEvents() {
  const addMessage = useChatStore((s) => s.addMessage)
  const setTyping = useChatStore((s) => s.setTyping)
  const markMessageDeleted = useChatStore((s) => s.markMessageDeleted)
  const removeMessageForMe = useChatStore((s) => s.removeMessageForMe)
  const clearChatMessages = useChatStore((s) => s.clearChatMessages)
  const editMessage = useChatStore((s) => s.editMessage)
  const setMessageReactions = useChatStore((s) => s.setMessageReactions)
  const setOnline = useChatStore((s) => s.setOnline)
  const setLastMessage = useChatStore((s) => s.setLastMessage)
  const incrementUnread = useChatStore((s) => s.incrementUnread)
  const markReadUpTo = useChatStore((s) => s.markReadUpTo)
  const setPinnedMessage = useChatStore((s) => s.setPinnedMessage)

  useEffect(() => {
    const offMsg = wsClient.on('message.created', (data) => {
      const d = data as WsMessageCreated
      const myId = useAuthStore.getState().user?.id
      const msg: Message = {
        id: d.id,
        chat_id: d.chat_id,
        sender_id: d.sender_id,
        type: d.type as Message['type'],
        body: d.body,
        reply_to_id: d.reply_to_id ?? null,
        edited_at: null,
        deleted_at: null,
        created_at: d.created_at,
        client_id: d.client_id,
        attachments: d.attachments ?? [],
        receipt_status: null,
        deleted_for_me: false,
        reactions: [],
      }
      addMessage(msg)
      setLastMessage(d.chat_id, msg)
      // Only increment unread badge + play sound for messages from others
      if (d.sender_id !== myId) {
        incrementUnread(d.chat_id)
        playMessageSound()
      }
    })

    const offTyping = wsClient.on('typing', (data) => {
      const d = data as WsTypingEvent
      setTyping(d.chat_id, d.user_id, d.state === 'start')
    })

    const offDeleted = wsClient.on('message.deleted', (data) => {
      const d = data as WsMessageDeleted
      if (d.for_everyone) {
        markMessageDeleted(d.chat_id, d.message_id)
      } else {
        removeMessageForMe(d.chat_id, d.message_id)
      }
    })

    const offCleared = wsClient.on('chat.cleared', (data) => {
      const d = data as { chat_id: string }
      clearChatMessages(d.chat_id)
    })

    const offEdited = wsClient.on('message.edited', (data) => {
      const d = data as WsMessageEdited
      editMessage(d.chat_id, d.id, d.body, d.edited_at)
    })

    const offRead = wsClient.on('message.read', (data) => {
      const d = data as WsMessageRead
      markReadUpTo(d.chat_id, d.up_to_message_id, d.user_id)
    })

    const offReaction = wsClient.on('message.reaction', (data) => {
      const d = data as WsMessageReaction
      setMessageReactions(d.chat_id, d.message_id, d.reactions)
    })

    const offPresence = wsClient.on('presence', (data) => {
      const d = data as { user_id: string; status: 'online' | 'offline' }
      setOnline(d.user_id, d.status === 'online')
    })

    const offPinned = wsClient.on('message.pinned', (data) => {
      const d = data as WsMessagePinned
      setPinnedMessage(d.chat_id, d.message_id)
    })

    const offUnpinned = wsClient.on('message.unpinned', (data) => {
      const d = data as WsMessagePinned
      setPinnedMessage(d.chat_id, null)
    })

    const offFriendReq = wsClient.on('friend_request.received', async (_data) => {
      const reqs = await friendsService.listIncoming()
      useFriendsStore.getState().setIncoming(reqs)
    })

    const offFriendAccepted = wsClient.on('friend_request.accepted', async (data) => {
      const d = data as WsFriendRequestAccepted
      const friends = await friendsService.listFriends()
      useFriendsStore.getState().setFriends(friends)
      friends.forEach((f) =>
        useChatStore.getState().cacheProfile({ id: f.id, username: f.username, display_name: f.display_name, avatar_key: f.avatar_key })
      )
      try {
        await chatService.getOrCreateDirect(d.to_user_id)
        const chats = await chatService.listChats()
        useChatStore.getState().setChats(chats.items)
      } catch {
        // non-fatal
      }
    })

    return () => {
      offMsg()
      offTyping()
      offDeleted()
      offCleared()
      offEdited()
      offRead()
      offReaction()
      offPresence()
      offFriendReq()
      offFriendAccepted()
      offPinned()
      offUnpinned()
    }
  }, [addMessage, setTyping, markMessageDeleted, removeMessageForMe, clearChatMessages, editMessage, setMessageReactions, setOnline, setLastMessage, incrementUnread, markReadUpTo, setPinnedMessage])
}
