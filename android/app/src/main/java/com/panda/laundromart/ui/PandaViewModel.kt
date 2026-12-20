package com.panda.laundromart.ui

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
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
    var orders by mutableStateOf<List<Order>>(emptyList()); private set
    val cart = mutableStateListOf<CartItem>()

    init { if (loggedIn) refreshAll() }

    private fun run(block: suspend () -> Unit) = viewModelScope.launch {
        loading = true; error = null
        try { block() } catch (e: Throwable) {
            error = e.readable()
            if (e is retrofit2.HttpException && e.code() == 401 && loggedIn) logout()
        } finally { loading = false }
    }

    private fun onAuth(r: AuthResp) {
        store.token = r.token; profile = r.profile; loggedIn = true; refreshAll()
    }

    fun login(email: String, pw: String) = run { onAuth(api.login(LoginReq(email.trim(), pw))) }
    fun register(name: String, email: String, phone: String, pw: String) =
        run { onAuth(api.register(RegisterReq(name.trim(), email.trim(), phone.trim(), pw))) }

    fun logout() { store.token = null; loggedIn = false; profile = null; orders = emptyList(); cart.clear() }

    fun refreshAll() = run {
        val s = api.services(); services = s.services; deliveryFee = s.delivery_fee
        profile = api.profile().profile
        orders = api.orders().orders
    }

    fun refreshOrders() = run { orders = api.orders().orders; profile = api.profile().profile }

    fun setQty(service: Service, qty: Double) {
        cart.removeAll { it.service_id == service.id }
        if (qty > 0) cart.add(CartItem(service.id, qty))
    }
    fun qtyOf(service: Service) = cart.firstOrNull { it.service_id == service.id }?.qty ?: 0.0
    fun itemsTotal() = cart.sumOf { c -> (services.firstOrNull { it.id == c.service_id }?.price ?: 0.0) * c.qty }

    fun placeOrder(mode: String, address: String, pickup: String?, payment: String, notes: String, onDone: () -> Unit) = run {
        val res = api.createOrder(CreateOrderReq(cart.toList(), mode, address, pickup, payment, notes))
        cart.clear(); orders = listOf(res.order) + orders
        message = "Order ${res.order.name} placed!"; onDone()
    }

    fun cancelOrder(id: Int) = run {
        val res = api.cancel(id); orders = orders.map { if (it.id == id) res.order else it }
    }

    fun saveProfile(name: String, phone: String, address: String) = run {
        profile = api.updateProfile(ProfileUpdate(name, phone, address)).profile; message = "Profile saved"
    }
}
