package com.panda.laundromart.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val PandaBlue = Color(0xFF0B6BDE)
val PandaNavy = Color(0xFF0B3D91)
val PandaYellow = Color(0xFFFFC107)
val PandaGreen = Color(0xFF7CC21B)

@Composable
fun PandaTheme(content: @Composable () -> Unit) = MaterialTheme(
    colorScheme = lightColorScheme(
        primary = PandaBlue, onPrimary = Color.White, secondary = PandaNavy,
        tertiary = PandaYellow, background = Color(0xFFF4F8FF), surface = Color.White,
        primaryContainer = Color(0xFFD9E8FF),
    ),
    content = content,
)
