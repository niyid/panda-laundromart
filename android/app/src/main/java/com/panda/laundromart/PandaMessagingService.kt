package com.panda.laundromart

import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage

/** Shows pushes that arrive while the app is open. Background pushes use the system tray directly. */
class PandaMessagingService : FirebaseMessagingService() {
    override fun onMessageReceived(message: RemoteMessage) {
        val title = message.notification?.title ?: message.data["title"] ?: "Panda Laundromart"
        val body = message.notification?.body ?: message.data["body"] ?: return
        Notifier.show(this, title, body)
    }
    // A rotated token is re-uploaded the next time the app opens (PandaViewModel.registerPush).
}
