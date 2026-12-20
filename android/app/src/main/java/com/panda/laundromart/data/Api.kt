package com.panda.laundromart.data

import android.content.Context
import com.google.gson.Gson
import com.panda.laundromart.BuildConfig
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.*

interface PandaApi {
    @POST("auth/register") suspend fun register(@Body b: RegisterReq): AuthResp
    @POST("auth/login") suspend fun login(@Body b: LoginReq): AuthResp
    @GET("services") suspend fun services(): ServicesResp
    @GET("profile") suspend fun profile(): ProfileResp
    @POST("profile") suspend fun updateProfile(@Body b: ProfileUpdate): ProfileResp
    @GET("orders") suspend fun orders(): OrdersResp
    @POST("orders/create") suspend fun createOrder(@Body b: CreateOrderReq): OrderResp
    @POST("orders/{id}/cancel") suspend fun cancel(@Path("id") id: Int): OrderResp
    @GET("branches") suspend fun branches(): BranchesResp
    @POST("orders/{id}/pay") suspend fun pay(@Path("id") id: Int): PayResp
    @POST("orders/{id}/pay/verify") suspend fun verifyPay(@Path("id") id: Int): OrderResp
    @GET("rider/orders") suspend fun riderOrders(): OrdersResp
    @POST("rider/location") suspend fun riderLocation(@Body b: LocationReq): Ok
    @POST("rider/orders/{id}/advance") suspend fun riderAdvance(@Path("id") id: Int, @Body b: AdvanceReq): OrderResp
}

class TokenStore(context: Context) {
    private val prefs = context.getSharedPreferences("panda", Context.MODE_PRIVATE)
    var token: String?
        get() = prefs.getString("token", null)
        set(v) = prefs.edit().putString("token", v).apply()
}

object ApiFactory {
    fun create(store: TokenStore): PandaApi {
        val auth = Interceptor { chain ->
            val req = chain.request().newBuilder().apply {
                store.token?.let { addHeader("Authorization", "Bearer $it") }
            }.build()
            chain.proceed(req)
        }
        val log = HttpLoggingInterceptor().apply {
            level = if (BuildConfig.DEBUG) HttpLoggingInterceptor.Level.BASIC else HttpLoggingInterceptor.Level.NONE
        }
        val client = OkHttpClient.Builder().addInterceptor(auth).addInterceptor(log).build()
        return Retrofit.Builder().baseUrl(BuildConfig.API_BASE_URL).client(client)
            .addConverterFactory(GsonConverterFactory.create()).build().create(PandaApi::class.java)
    }
}

/** Turn any failure into a readable message (uses the server's {"error": ...} when present). */
fun Throwable.readable(): String = when (this) {
    is HttpException -> runCatching {
        Gson().fromJson(response()?.errorBody()?.string(), Map::class.java)["error"] as? String
    }.getOrNull() ?: "Server error (${code()})"
    is java.io.IOException -> "Can't reach Panda. Check your connection."
    else -> message ?: "Something went wrong"
}
