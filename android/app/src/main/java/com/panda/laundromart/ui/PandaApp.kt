package com.panda.laundromart.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.panda.laundromart.R
import android.content.Intent
import android.net.Uri
import androidx.compose.ui.platform.LocalContext

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PandaApp(vm: PandaViewModel) {
    val snackbar = remember { SnackbarHostState() }
    LaunchedEffect(vm.error) { vm.error?.let { snackbar.showSnackbar(it); vm.error = null } }
    LaunchedEffect(vm.message) { vm.message?.let { snackbar.showSnackbar(it); vm.message = null } }

    Scaffold(snackbarHost = { SnackbarHost(snackbar) }) { pad ->
        Box(Modifier.padding(pad).fillMaxSize()) {
            if (vm.loggedIn) MainShell(vm) else AuthScreen(vm)
            if (vm.loading) LinearProgressIndicator(Modifier.fillMaxWidth().align(Alignment.TopCenter))
        }
    }
}

@Composable
fun AuthScreen(vm: PandaViewModel) {
    var register by remember { mutableStateOf(false) }
    var name by remember { mutableStateOf("") }
    var email by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    var pw by remember { mutableStateOf("") }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
    ) {
        Image(painterResource(R.drawable.panda_logo), "Panda Laundromart", Modifier.size(200.dp))
        Spacer(Modifier.height(8.dp))
        Text(if (register) "Create your account" else "Welcome back", style = MaterialTheme.typography.headlineSmall)
        Spacer(Modifier.height(16.dp))
        if (register) {
            OutlinedTextField(name, { name = it }, label = { Text("Full name") }, singleLine = true, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(phone, { phone = it }, label = { Text("Phone") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        }
        OutlinedTextField(email, { email = it }, label = { Text("Email") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(pw, { pw = it }, label = { Text("Password") }, singleLine = true,
            visualTransformation = PasswordVisualTransformation(), modifier = Modifier.fillMaxWidth())
        Spacer(Modifier.height(16.dp))
        Button(
            onClick = { if (register) vm.register(name, email, phone, pw) else vm.login(email, pw) },
            enabled = !vm.loading, modifier = Modifier.fillMaxWidth().height(50.dp),
        ) { Text(if (register) "Sign up" else "Log in") }
        TextButton({ register = !register }) {
            Text(if (register) "Already have an account? Log in" else "New to Panda? Create an account")
        }
    }
}

private enum class Tab(val label: String, val icon: androidx.compose.ui.graphics.vector.ImageVector) {
    New("New Order", Icons.Default.LocalLaundryService),
    Orders("My Orders", Icons.Default.Receipt),
    Rider("My Jobs", Icons.Default.LocalShipping),
    Profile("Profile", Icons.Default.Person),
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun MainShell(vm: PandaViewModel) {
    var tab by remember { mutableStateOf(Tab.New) }
    var checkout by remember { mutableStateOf(false) }
    val ctx = LocalContext.current
    val openUrl: (String) -> Unit = { url -> runCatching { ctx.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) } }
    Scaffold(
        topBar = {
            CenterAlignedTopAppBar(
                title = {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Image(painterResource(R.drawable.panda_logo), null, Modifier.size(34.dp))
                        Spacer(Modifier.width(8.dp)); Text("Panda Laundromart")
                    }
                },
                colors = TopAppBarDefaults.centerAlignedTopAppBarColors(containerColor = MaterialTheme.colorScheme.primaryContainer),
            )
        },
        bottomBar = {
            NavigationBar {
                Tab.values().filter { it != Tab.Rider || vm.profile?.is_rider == true }.forEach {
                    NavigationBarItem(tab == it, { tab = it; checkout = false },
                        icon = { Icon(it.icon, it.label) }, label = { Text(it.label) })
                }
            }
        },
    ) { pad ->
        Box(Modifier.padding(pad).fillMaxSize()) {
            when {
                tab == Tab.New && checkout -> CheckoutScreen(vm, onBack = { checkout = false }, onPlaced = { checkout = false; tab = Tab.Orders }, openUrl = openUrl)
                tab == Tab.New -> ServicesScreen(vm, onContinue = { checkout = true })
                tab == Tab.Orders -> OrdersScreen(vm, openUrl)
                tab == Tab.Rider -> RiderScreen(vm)
                else -> ProfileScreen(vm)
            }
        }
    }
}

fun money(v: Double) = "₦" + java.text.NumberFormat.getNumberInstance().format(v)
fun unitLabel(u: String) = when (u) { "sqm" -> "m²"; else -> u }
@Composable fun Centered(text: String) = Box(Modifier.fillMaxSize().padding(32.dp), Alignment.Center) {
    Text(text, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.outline)
}
