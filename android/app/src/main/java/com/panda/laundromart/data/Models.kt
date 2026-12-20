package com.panda.laundromart.data

data class RegisterReq(val name: String, val email: String, val phone: String, val password: String)
data class LoginReq(val email: String, val password: String)
data class Profile(val id: Int, val name: String, val email: String, val phone: String, val points: Int, val address: String)
data class AuthResp(val token: String, val profile: Profile)
data class ProfileResp(val profile: Profile)
data class ProfileUpdate(val name: String? = null, val phone: String? = null, val address: String? = null, val fcm_token: String? = null)

data class Service(val id: Int, val name: String, val category: String, val unit: String, val price: Double,
                   val description: String, val turnaround_hours: Int)
data class ServicesResp(val delivery_fee: Double, val services: List<Service>)

data class OrderLine(val service: String, val unit: String, val qty: Double, val price_unit: Double, val subtotal: Double)
data class Order(val id: Int, val name: String, val state: String, val state_label: String, val delivery_mode: String,
                 val pickup_address: String, val pickup_datetime: String?, val notes: String, val delivery_fee: Double,
                 val amount_total: Double, val payment_method: String, val payment_state: String,
                 val created: String, val lines: List<OrderLine>)
data class OrdersResp(val orders: List<Order>)
data class OrderResp(val order: Order)

data class CartItem(val service_id: Int, val qty: Double)
data class CreateOrderReq(val items: List<CartItem>, val delivery_mode: String, val pickup_address: String,
                          val pickup_datetime: String?, val payment_method: String, val notes: String)
