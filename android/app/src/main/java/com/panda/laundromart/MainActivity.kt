package com.panda.laundromart

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.viewModels
import com.panda.laundromart.ui.PandaApp
import com.panda.laundromart.ui.PandaTheme
import com.panda.laundromart.ui.PandaViewModel

class MainActivity : ComponentActivity() {
    private val vm: PandaViewModel by viewModels()
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { PandaTheme { PandaApp(vm) } }
    }
}
