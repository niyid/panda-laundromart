package com.panda.laundromart.data

data class RegisterReq(val name: String, val email: String, val phone: String, val password: String)
data class LoginReq(val email: String, val password: String)
data class Profile(val id: Int, val name: String, val email: String, val phone: String, val points: Int,
                   val address: String, val is_rider: Boolean = false)
data class AuthResp(val token: String, val profile: Profile)
data class ProfileResp(val profile: Profile)
data class ProfileUpdate(val name: String? = null, val phone: String? = null, val address: String? = null, val fcm_token: String? = null)

data class Service(val id: Int, val name: String, val category: String, val unit: String, val price: Double,
                   val description: String, val turnaround_hours: Int, val fulfilment: String = "facility")
data class ServicesResp(val delivery_fee: Double, val onsite_fee: Double = 0.0, val services: List<Service>)
data class Branch(val id: Int, val name: String, val address: String, val phone: String)
data class BranchesResp(val branches: List<Branch>)

data class OrderLine(val service: String, val unit: String, val qty: Double, val price_unit: Double, val subtotal: Double)
data class Rider(val name: String, val phone: String, val latitude: Double?, val longitude: Double?, val updated: String?, val role: String = "rider")
data class Customer(val name: String, val phone: String)
data class Order(val id: Int, val name: String, val state: String, val state_label: String, val delivery_mode: String,
                 val pickup_address: String, val pickup_datetime: String?, val notes: String, val delivery_fee: Double,
                 val amount_total: Double, val payment_method: String, val payment_state: String,
                 val created: String, val lines: List<OrderLine>,
                 val branch: String = "", val rider: Rider? = null, val customer: Customer? = null)
data class OrdersResp(val orders: List<Order>)
data class OrderResp(val order: Order)

data class CartItem(val service_id: Int, val qty: Double)
data class CreateOrderReq(val items: List<CartItem>, val delivery_mode: String, val pickup_address: String,
                          val pickup_datetime: String?, val payment_method: String, val notes: String,
                          val branch_id: Int? = null)
data class PayResp(val authorization_url: String, val reference: String)
data class LocationReq(val latitude: Double, val longitude: Double)
data class AdvanceReq(val cash_collected: Boolean = false)
data class Ok(val ok: Boolean = true)
