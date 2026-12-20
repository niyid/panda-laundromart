package com.panda.laundromart.ui

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.google.firebase.messaging.FirebaseMessaging
import com.panda.laundromart.data.*
import kotlinx.coroutines.launch

class PandaViewModel(app: Application) : AndroidViewModel(app) {
    private val store = TokenStore(app)
    private val api = ApiFactory.create(store)

    var loggedIn by mutableStateOf(store.token != null); private set
    var loading by mutableStateOf(false); private set
    var error by mutableStateOf<String?>(null)
    var message by mutableStateOf<String?>(null)
    var profile by mutableStateOf<Profile?>(null); private set
    var services by mutableStateOf<List<Service>>(emptyList()); private set
    var deliveryFee by mutableStateOf(0.0); private set
    var onsiteFee by mutableStateOf(0.0); private set
    var orders by mutableStateOf<List<Order>>(emptyList()); private set
    var branches by mutableStateOf<List<Branch>>(emptyList()); private set
    var branchId by mutableStateOf<Int?>(null)
    var riderOrders by mutableStateOf<List<Order>>(emptyList()); private set
    val cart = mutableStateListOf<CartItem>()
    private var pendingPayId: Int? = null

    init { if (loggedIn) refreshAll() }

    /** [silent] = background polling: no spinner, no error toasts. */
    private fun run(silent: Boolean = false, block: suspend () -> Unit) = viewModelScope.launch {
        if (!silent) { loading = true; error = null }
        try { block() } catch (e: Throwable) {
            if (e is retrofit2.HttpException && e.code() == 401 && loggedIn) logout()
            else if (!silent) error = e.readable()
        } finally { if (!silent) loading = false }
    }

    private fun onAuth(r: AuthResp) {
        store.token = r.token; profile = r.profile; loggedIn = true; refreshAll()
    }

    fun login(email: String, pw: String) = run { onAuth(api.login(LoginReq(email.trim(), pw))) }
    fun register(name: String, email: String, phone: String, pw: String) =
        run { onAuth(api.register(RegisterReq(name.trim(), email.trim(), phone.trim(), pw))) }

    fun logout() {
        store.token = null; loggedIn = false; profile = null; orders = emptyList(); riderOrders = emptyList(); cart.clear()
    }

    fun refreshAll() = run {
        val s = api.services(); services = s.services; deliveryFee = s.delivery_fee; onsiteFee = s.onsite_fee
        branches = api.branches().branches
        if (branchId == null) branchId = branches.firstOrNull()?.id
        profile = api.profile().profile
        orders = api.orders().orders
        registerPush()
    }

    fun refreshOrders(silent: Boolean = false) = run(silent) { orders = api.orders().orders; profile = api.profile().profile }

    /** Uploads the FCM token; silently does nothing if Firebase isn't configured (no google-services.json). */
    private fun registerPush() {
        runCatching {
            FirebaseMessaging.getInstance().token.addOnSuccessListener { t ->
                viewModelScope.launch { runCatching { api.updateProfile(ProfileUpdate(fcm_token = t)) } }
            }
        }
    }

    private fun fulfilmentOf(c: CartItem) = services.firstOrNull { it.id == c.service_id }?.fulfilment
    fun cartIsOnsite() = cart.isNotEmpty() && cart.all { fulfilmentOf(it) == "onsite" }

    fun setQty(service: Service, qty: Double) {
        if (qty > 0 && cart.isNotEmpty() && cart.none { it.service_id == service.id } && fulfilmentOf(cart.first()) != service.fulfilment) {
            message = "Laundry and on-site cleaning are booked separately. Clear your current selection first."
            return
        }
        cart.removeAll { it.service_id == service.id }
        if (qty > 0) cart.add(CartItem(service.id, qty))
    }
    fun qtyOf(service: Service) = cart.firstOrNull { it.service_id == service.id }?.qty ?: 0.0
    fun itemsTotal() = cart.sumOf { c -> (services.firstOrNull { it.id == c.service_id }?.price ?: 0.0) * c.qty }

    fun placeOrder(mode: String, address: String, pickup: String?, payment: String, notes: String, branch: Int?,
                   openUrl: (String) -> Unit, onDone: () -> Unit) = run {
        val res = api.createOrder(CreateOrderReq(cart.toList(), mode, address, pickup, payment, notes, branch))
        cart.clear(); orders = listOf(res.order) + orders
        message = "Order ${res.order.name} placed!"; onDone()
        if (payment == "card") startPayment(res.order.id, openUrl, afterOrder = true)
    }

    fun payOrder(id: Int, openUrl: (String) -> Unit) = run { startPayment(id, openUrl, afterOrder = false) }

    private suspend fun startPayment(id: Int, openUrl: (String) -> Unit, afterOrder: Boolean) {
        try {
            val p = api.pay(id); pendingPayId = id; openUrl(p.authorization_url)
        } catch (e: Throwable) {
            error = (if (afterOrder) "Order placed, but payment couldn't start: " else "") + e.readable() +
                if (afterOrder) " You can pay from My Orders." else ""
        }
    }

    /** Called when the app returns to the foreground after the Paystack page. */
    fun verifyPending() {
        val id = pendingPayId ?: return
        run(silent = true) {
            val o = api.verifyPay(id).order
            orders = orders.map { if (it.id == id) o else it }
            if (o.payment_state == "paid") { pendingPayId = null; message = "Payment confirmed. Thank you!" }
        }
    }

    fun cancelOrder(id: Int) = run {
        val res = api.cancel(id); orders = orders.map { if (it.id == id) res.order else it }
    }

    fun saveProfile(name: String, phone: String, address: String) = run {
        profile = api.updateProfile(ProfileUpdate(name, phone, address)).profile; message = "Profile saved"
    }

    // ---- rider mode ----
    fun loadRiderOrders(silent: Boolean = false) = run(silent) { riderOrders = api.riderOrders().orders }
    fun sendLocation(lat: Double, lng: Double) = run(silent = true) { api.riderLocation(LocationReq(lat, lng)) }
    fun advance(id: Int, cash: Boolean) = run {
        val o = api.riderAdvance(id, AdvanceReq(cash)).order
        riderOrders = riderOrders.map { if (it.id == id) o else it }.filter { it.state != "done" }
    }
}
