package com.panda.laundromart.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.panda.laundromart.data.Order
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import kotlinx.coroutines.delay
import com.panda.laundromart.data.Service
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

// ---------- Services / cart ----------
@Composable
fun ServicesScreen(vm: PandaViewModel, onContinue: () -> Unit) {
    if (vm.services.isEmpty()) { Centered("No services available yet. Check your connection and reopen the app."); return }
    Column(Modifier.fillMaxSize()) {
        var type by remember { mutableStateOf("facility") }
        Row(Modifier.padding(horizontal = 16.dp, vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(type == "facility", { type = "facility" }, label = { Text("Laundry & item care") })
            FilterChip(type == "onsite", { type = "onsite" }, label = { Text("Cleaning at your place") })
        }
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            items(vm.services.filter { it.fulfilment == type }, key = { it.id }) { ServiceCard(it, vm.qtyOf(it)) { q -> vm.setQty(it, q) } }
        }
        if (vm.cart.isNotEmpty()) {
            Surface(shadowElevation = 8.dp) {
                Row(Modifier.fillMaxWidth().padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("${vm.cart.size} service(s)", style = MaterialTheme.typography.labelMedium)
                        Text(money(vm.itemsTotal()), fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleLarge)
                    }
                    TextButton({ vm.cart.clear() }) { Text("Clear") }
                    Button(onContinue) { Text("Checkout") }
                }
            }
        }
    }
}

@Composable
private fun ServiceCard(s: Service, qty: Double, onQty: (Double) -> Unit) {
    val step = if (s.unit == "kg" || s.unit == "hour") 0.5 else 1.0
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp)) {
            Row {
                Text(s.name, Modifier.weight(1f), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                Text("${money(s.price)}/${unitLabel(s.unit)}", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold)
            }
            if (s.description.isNotBlank()) Text(s.description, style = MaterialTheme.typography.bodySmall)
            Text(if (s.fulfilment == "onsite") "We can usually attend within ~${s.turnaround_hours}h" else "Ready in ~${s.turnaround_hours}h", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.outline)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End, verticalAlignment = Alignment.CenterVertically) {
                IconButton({ onQty((qty - step).coerceAtLeast(0.0)) }, enabled = qty > 0) { Icon(Icons.Default.Remove, "less") }
                Text(if (qty % 1.0 == 0.0) qty.toInt().toString() else qty.toString(), Modifier.widthIn(min = 36.dp))
                IconButton({ onQty(qty + step) }) { Icon(Icons.Default.Add, "more") }
            }
        }
    }
}

// ---------- Checkout ----------
@Composable
fun CheckoutScreen(vm: PandaViewModel, onBack: () -> Unit, onPlaced: () -> Unit, openUrl: (String) -> Unit) {
    var mode by remember { mutableStateOf("pickup_delivery") }
    var address by remember { mutableStateOf(vm.profile?.address ?: "") }
    var payment by remember { mutableStateOf("cash") }
    var slot by remember { mutableStateOf(0) }
    var notes by remember { mutableStateOf("") }
    val slots = listOf("ASAP (in ~2 hours)", "Today 6 PM", "Tomorrow 9 AM", "Tomorrow 3 PM")
    val onsite = vm.cartIsOnsite()
    val effMode = if (onsite) "onsite" else mode
    val fee = if (onsite) vm.onsiteFee else if (mode == "pickup_delivery") vm.deliveryFee else 0.0
    val branch = vm.branchId ?: vm.branches.firstOrNull()?.id

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        TextButton(onBack) { Icon(Icons.Default.ArrowBack, null); Spacer(Modifier.width(4.dp)); Text("Back to services") }
        if (vm.branches.size > 1) {
            Text("Branch", style = MaterialTheme.typography.titleMedium)
            vm.branches.forEach { b -> Choice(b.name, branch == b.id) { vm.branchId = b.id } }
        }
        if (!onsite) {
            Text("How should we handle it?", style = MaterialTheme.typography.titleMedium)
            Choice("Pickup & delivery (+${money(vm.deliveryFee)})", mode == "pickup_delivery") { mode = "pickup_delivery" }
            Choice("I'll drop off & collect", mode == "drop_off") { mode = "drop_off" }
        }
        if (onsite || mode == "pickup_delivery") {
            OutlinedTextField(address, { address = it }, label = { Text(if (onsite) "Address where we should clean" else "Pickup & delivery address") }, modifier = Modifier.fillMaxWidth())
            Text(if (onsite) "Preferred visit time" else "Pickup time", style = MaterialTheme.typography.titleSmall)
            slots.forEachIndexed { i, label -> Choice(label, slot == i) { slot = i } }
        }
        Text("Payment", style = MaterialTheme.typography.titleMedium)
        listOf("cash" to "Cash on delivery", "card" to "Pay now online (Paystack)", "transfer" to "Bank transfer").forEach { (k, l) ->
            Choice(l, payment == k) { payment = k }
        }
        OutlinedTextField(notes, { notes = it }, label = { Text("Notes (stains, fragile items…)") }, modifier = Modifier.fillMaxWidth())
        HorizontalDivider()
        Row { Text("Items", Modifier.weight(1f)); Text(money(vm.itemsTotal())) }
        Row { Text(if (onsite) "Call-out fee" else "Delivery", Modifier.weight(1f)); Text(money(fee)) }
        Row { Text("Total", Modifier.weight(1f), fontWeight = FontWeight.Bold); Text(money(vm.itemsTotal() + fee), fontWeight = FontWeight.Bold) }
        Button(
            onClick = {
                vm.placeOrder(effMode, address, if (onsite || mode == "pickup_delivery") pickupTime(slot) else null,
                    payment, notes, branch, openUrl, onPlaced)
            },
            enabled = !vm.loading && vm.cart.isNotEmpty(), modifier = Modifier.fillMaxWidth().height(52.dp),
        ) { Text(if (payment == "card") "Place order & pay" else "Place order") }
    }
}

@Composable
private fun Choice(label: String, selected: Boolean, onClick: () -> Unit) {
    Row(Modifier.fillMaxWidth().selectable(selected, onClick = onClick), verticalAlignment = Alignment.CenterVertically) {
        RadioButton(selected, null); Spacer(Modifier.width(8.dp)); Text(label)
    }
}

/** Server expects UTC "yyyy-MM-dd HH:mm:ss". */
private fun pickupTime(slot: Int): String {
    val zone = java.time.ZoneId.systemDefault()
    val now = LocalDateTime.now()
    val local = when (slot) {
        0 -> now.plusHours(2)
        1 -> LocalDate.now().atTime(18, 0).let { if (it.isBefore(now)) it.plusDays(1) else it }
        2 -> LocalDate.now().plusDays(1).atTime(9, 0)
        else -> LocalDate.now().plusDays(1).atTime(15, 0)
    }
    return local.atZone(zone).withZoneSameInstant(ZoneOffset.UTC).format(DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss"))
}

// ---------- Orders & tracking ----------
private val STEPS = listOf("draft", "confirmed", "picked_up", "washing", "ready", "out_for_delivery", "done")
private val ONSITE_STEPS = listOf("draft", "confirmed", "in_progress", "done")

@Composable
fun OrdersScreen(vm: PandaViewModel, openUrl: (String) -> Unit) {
    // Poll quietly so rider position and status stay fresh while this tab is visible.
    LaunchedEffect(Unit) { while (true) { vm.refreshOrders(silent = true); delay(15_000) } }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { vm.verifyPending() }
    if (vm.orders.isEmpty()) { Centered("No orders yet. Start a new order and the Panda will take it from here! 🐼"); return }
    LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        items(vm.orders, key = { it.id }) {
            OrderCard(it, onCancel = { vm.cancelOrder(it.id) }, onPay = { vm.payOrder(it.id, openUrl) })
        }
    }
}

private fun Context.launch(intent: Intent) { runCatching { startActivity(intent) } }

@Composable
private fun OrderCard(o: Order, onCancel: () -> Unit, onPay: () -> Unit) {
    val ctx = LocalContext.current
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(o.name, Modifier.weight(1f), fontWeight = FontWeight.Bold)
                AssistChip({}, label = { Text(o.state_label) })
            }
            if (o.branch.isNotBlank()) Text(o.branch, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.outline)
            if (o.state != "cancelled") {
                val steps = when (o.delivery_mode) { "onsite" -> ONSITE_STEPS; "drop_off" -> STEPS - "out_for_delivery"; else -> STEPS }
                val idx = steps.indexOf(o.state).coerceAtLeast(0)
                LinearProgressIndicator(progress = { (idx + 1f) / steps.size }, modifier = Modifier.fillMaxWidth())
            }
            o.lines.forEach { Text("${it.service} × ${if (it.qty % 1.0 == 0.0) it.qty.toInt() else it.qty} ${unitLabel(it.unit)}", style = MaterialTheme.typography.bodySmall) }
            o.rider?.let { r ->
                Surface(color = MaterialTheme.colorScheme.primaryContainer, shape = MaterialTheme.shapes.small) {
                    Column(Modifier.fillMaxWidth().padding(10.dp)) {
                        Text("Your ${if (r.role == "cleaner") "cleaner" else "rider"}: ${r.name}", fontWeight = FontWeight.SemiBold)
                        Row {
                            if (r.phone.isNotBlank()) TextButton({ ctx.launch(Intent(Intent.ACTION_DIAL, Uri.parse("tel:${r.phone}"))) }) { Text("Call") }
                            if (r.latitude != null && r.longitude != null) TextButton({
                                ctx.launch(Intent(Intent.ACTION_VIEW, Uri.parse("geo:${r.latitude},${r.longitude}?q=${r.latitude},${r.longitude}(Rider)")))
                            }) { Text("Track on map") }
                        }
                    }
                }
            }
            Row {
                Text("Total ${money(o.amount_total)}", Modifier.weight(1f), fontWeight = FontWeight.SemiBold)
                Text(if (o.payment_state == "paid") "Paid ✓" else "Unpaid", color = MaterialTheme.colorScheme.outline)
            }
            Row {
                if (o.payment_state == "unpaid" && o.payment_method == "card" && o.state != "cancelled")
                    Button(onPay) { Text("Pay now") }
                if (o.state == "draft" || o.state == "confirmed") TextButton(onCancel) { Text("Cancel order") }
            }
        }
    }
}

// ---------- Profile ----------
@Composable
fun ProfileScreen(vm: PandaViewModel) {
    val p = vm.profile
    var name by remember(p) { mutableStateOf(p?.name ?: "") }
    var phone by remember(p) { mutableStateOf(p?.phone ?: "") }
    var address by remember(p) { mutableStateOf(p?.address ?: "") }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer), modifier = Modifier.fillMaxWidth()) {
            Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Default.Star, null, tint = PandaYellow); Spacer(Modifier.width(8.dp))
                Text("${p?.points ?: 0} Panda points", fontWeight = FontWeight.Bold)
            }
        }
        Text(p?.email ?: "", style = MaterialTheme.typography.bodySmall)
        OutlinedTextField(name, { name = it }, label = { Text("Name") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(phone, { phone = it }, label = { Text("Phone") }, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(address, { address = it }, label = { Text("Default address") }, modifier = Modifier.fillMaxWidth())
        Button({ vm.saveProfile(name, phone, address) }, Modifier.fillMaxWidth()) { Text("Save") }
        OutlinedButton({ vm.logout() }, Modifier.fillMaxWidth()) { Text("Log out") }
    }
}
