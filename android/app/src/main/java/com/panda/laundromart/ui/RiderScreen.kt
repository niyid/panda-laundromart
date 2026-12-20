package com.panda.laundromart.ui

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationManager
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import com.panda.laundromart.data.Order
import kotlinx.coroutines.delay

/** Shown only for accounts linked to a rider in Odoo. Location is shared while this screen is open. */
@Composable
fun RiderScreen(vm: PandaViewModel) {
    val ctx = LocalContext.current
    var sharing by remember { mutableStateOf(false) }
    val askPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { sharing = it }

    LaunchedEffect(Unit) { while (true) { vm.loadRiderOrders(silent = true); delay(20_000) } }
    LaunchedEffect(sharing) {
        while (sharing) { lastLocation(ctx)?.let { vm.sendLocation(it.latitude, it.longitude) }; delay(10_000) }
    }

    Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("Share my live location", fontWeight = FontWeight.SemiBold)
                Text("Customers see you on the map while you're on your way. Keep this screen open.", style = MaterialTheme.typography.bodySmall)
            }
            Switch(sharing, { on ->
                if (!on) sharing = false
                else if (ContextCompat.checkSelfPermission(ctx, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) sharing = true
                else askPermission.launch(Manifest.permission.ACCESS_FINE_LOCATION)
            })
        }
        HorizontalDivider()
        if (vm.riderOrders.isEmpty()) Centered("No jobs assigned right now.")
        else LazyColumn(verticalArrangement = Arrangement.spacedBy(12.dp)) {
            items(vm.riderOrders, key = { it.id }) { RiderOrderCard(it) { cash -> vm.advance(it.id, cash) } }
        }
    }
}

@Composable
private fun RiderOrderCard(o: Order, onAdvance: (Boolean) -> Unit) {
    val ctx = LocalContext.current
    var cash by remember(o.id) { mutableStateOf(false) }
    val action = when (o.state) {
        "confirmed" -> if (o.delivery_mode == "onsite") "Start job" else "Picked up from customer"
        "in_progress" -> "Job completed"
        "ready" -> "Out for delivery"
        "out_for_delivery" -> "Delivered"
        else -> null
    }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row { Text(o.name, Modifier.weight(1f), fontWeight = FontWeight.Bold); Text(o.state_label) }
            Text(o.customer?.name ?: "", fontWeight = FontWeight.SemiBold)
            Text(o.pickup_address)
            Row {
                o.customer?.phone?.takeIf { it.isNotBlank() }?.let { p ->
                    TextButton({ runCatching { ctx.startActivity(Intent(Intent.ACTION_DIAL, Uri.parse("tel:$p"))) } }) { Text("Call") }
                }
                TextButton({
                    runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("geo:0,0?q=" + Uri.encode(o.pickup_address)))) }
                }) { Text("Navigate") }
            }
            if ((o.state == "out_for_delivery" || o.state == "in_progress") && o.payment_method == "cash" && o.payment_state == "unpaid") {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(cash, { cash = it }); Text("Cash collected (${money(o.amount_total)})")
                }
            }
            if (action != null) Button({ onAdvance(cash) }, Modifier.fillMaxWidth()) { Text(action) }
            else Text("In the wash. Waiting for the shop.", style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Suppress("MissingPermission")
private fun lastLocation(ctx: Context): Location? {
    val lm = ctx.getSystemService(Context.LOCATION_SERVICE) as LocationManager
    return listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
        .mapNotNull { runCatching { lm.getLastKnownLocation(it) }.getOrNull() }.maxByOrNull { it.time }
}
