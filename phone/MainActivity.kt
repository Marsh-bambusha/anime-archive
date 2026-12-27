package io.github.marshbambusha.anime_archive

import android.app.Activity
import android.os.Bundle
import android.os.Process
import android.content.Intent
import android.net.LocalServerSocket
import android.net.LocalSocket
import com.google.android.gms.auth.api.identity.AuthorizationRequest
import com.google.android.gms.auth.api.identity.Identity
import com.google.android.gms.common.api.Scope
import io.flutter.embedding.android.FlutterActivity
import kotlin.concurrent.thread

// Only the embedded Python process can request a token. No exported service.
class MainActivity: FlutterActivity() {
    private var listener: LocalServerSocket? = null
    private var current: LocalSocket? = null
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val socket = LocalServerSocket("anime.archive."+Process.myPid())
        listener = socket
        thread(isDaemon=true) {
            while (true) {
                val peer = try { socket.accept() } catch (_:Exception) { break }
                try {
                    if (peer.peerCredentials.uid != Process.myUid()) {peer.close();continue}
                    peer.soTimeout = 3000
                    val interactive = peer.inputStream.read() == 49
                    runOnUiThread { authorize(peer,interactive) }
                } catch (_:Exception) {peer.close()}
            }
        }
    }
    private fun finishRequest(token:String?) {
        val peer=current ?: return
        current=null
        runCatching { peer.use { it.outputStream.write(((token ?: "")+"\n").toByteArray()) } }
    }
    private fun authorize(peer:LocalSocket,interactive:Boolean) {
        if (current!=null) {peer.close();return}
        current=peer
        val scopes=listOf(Scope("openid"),Scope("https://www.googleapis.com/auth/drive.appdata"))
        val req=AuthorizationRequest.builder().setRequestedScopes(scopes).build()
        Identity.getAuthorizationClient(this).authorize(req).addOnSuccessListener { result ->
            if(!result.hasResolution()) finishRequest(result.accessToken)
            else if(!interactive) finishRequest(null)
            else try {
                startIntentSenderForResult(result.pendingIntent!!.intentSender,8421,null,0,0,0)
            } catch (_:Exception) { finishRequest(null) }
        }.addOnFailureListener { finishRequest(null) }
    }
    override fun onActivityResult(requestCode:Int,resultCode:Int,data:Intent?) {
        super.onActivityResult(requestCode,resultCode,data)
        if(requestCode==8421) finishRequest(if(resultCode==Activity.RESULT_OK && data!=null)
            runCatching {Identity.getAuthorizationClient(this).getAuthorizationResultFromIntent(data).accessToken}.getOrNull()
            else null)
    }
    override fun onDestroy() {
        listener?.close()
        finishRequest(null)
        super.onDestroy()
    }
}
