package com.example.indianrestaurant

import android.annotation.SuppressLint
import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.Bundle
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import com.example.indianrestaurant.ui.theme.IndianRestaurantTheme

class MainActivity : ComponentActivity() {
  private var webViewRef: WebView? = null

  override fun onCreate(savedInstanceState: Bundle?) {
    super.onCreate(savedInstanceState)
    enableEdgeToEdge()

    onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
      override fun handleOnBackPressed() {
        val wv = webViewRef
        if (wv != null && wv.canGoBack()) {
          wv.goBack()
        } else {
          isEnabled = false
          onBackPressedDispatcher.onBackPressed()
        }
      }
    })

    setContent {
      IndianRestaurantTheme {
        RestaurantWebApp(onWebViewReady = { webViewRef = it })
      }
    }
  }
}

fun isNetworkAvailable(context: Context): Boolean {
  val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
  val network = cm.activeNetwork ?: return false
  val caps = cm.getNetworkCapabilities(network) ?: return false
  return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
fun RestaurantWebApp(onWebViewReady: (WebView) -> Unit) {
  val context = LocalContext.current
  val prefs = remember { context.getSharedPreferences("restaurant_prefs", Context.MODE_PRIVATE) }
  var serverUrl by remember {
    mutableStateOf(prefs.getString("server_url", "http://192.168.191.38:5000") ?: "http://192.168.191.38:5000")
  }
  var showSettingsDialog by remember { mutableStateOf(false) }
  var hasConnectionError by remember { mutableStateOf(false) }
  var triedCacheFallback by remember { mutableStateOf(false) }
  var urlInput by remember { mutableStateOf(serverUrl) }
  var reloadTrigger by remember { mutableIntStateOf(0) }

  Scaffold(
    modifier = Modifier.fillMaxSize(),
    topBar = {
      Row(
        modifier = Modifier
          .fillMaxWidth()
          .background(Color(0xFF292524))
          .statusBarsPadding()
          .padding(horizontal = 12.dp, vertical = 6.dp),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically
      ) {
        Text(
          text = "Indian Restaurant POS",
          color = Color.White,
          fontSize = 14.sp,
          fontWeight = FontWeight.SemiBold
        )
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
          TextButton(
            onClick = {
              triedCacheFallback = false
              hasConnectionError = false
              reloadTrigger++
            },
            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp)
          ) {
            Text("Refresh", color = Color(0xFFD6D3CD), fontSize = 12.sp)
          }
          TextButton(
            onClick = {
              urlInput = serverUrl
              showSettingsDialog = true
            },
            contentPadding = PaddingValues(horizontal = 8.dp, vertical = 2.dp)
          ) {
            Text("Server IP", color = Color(0xFF5EEAD4), fontSize = 12.sp, fontWeight = FontWeight.Bold)
          }
        }
      }
    }
  ) { innerPadding ->
    Box(
      modifier = Modifier
        .fillMaxSize()
        .padding(innerPadding)
    ) {
      AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { ctx ->
          WebView(ctx).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.databaseEnabled = true
            settings.allowFileAccess = true
            settings.mixedContentMode = WebSettings.MIXED_CONTENT_ALWAYS_ALLOW
            settings.cacheMode = if (isNetworkAvailable(ctx)) {
              WebSettings.LOAD_DEFAULT
            } else {
              WebSettings.LOAD_CACHE_ELSE_NETWORK
            }

            webViewClient = object : WebViewClient() {
              override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
              ) {
                if (request?.isForMainFrame == true) {
                  if (!triedCacheFallback && view != null) {
                    triedCacheFallback = true
                    view.settings.cacheMode = WebSettings.LOAD_CACHE_ELSE_NETWORK
                    view.loadUrl(serverUrl)
                  } else {
                    hasConnectionError = true
                  }
                }
              }

              override fun onPageFinished(view: WebView?, url: String?) {
                super.onPageFinished(view, url)
              }
            }

            onWebViewReady(this)
            loadUrl(serverUrl)
          }
        },
        update = { wv ->
          val target = if (reloadTrigger >= 0) serverUrl else serverUrl
          if (wv.url != target && !hasConnectionError) {
            wv.loadUrl(target)
          } else if (reloadTrigger > 0 && !hasConnectionError) {
            wv.reload()
          }
        }
      )

      if (hasConnectionError) {
        Surface(
          modifier = Modifier.fillMaxSize(),
          color = Color(0xFFF6F5F1)
        ) {
          Column(
            modifier = Modifier
              .fillMaxSize()
              .padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
          ) {
            Text(
              text = "Cannot Connect to Laptop Server",
              fontSize = 20.sp,
              fontWeight = FontWeight.Bold,
              color = Color(0xFF1C1917)
            )
            Spacer(modifier = Modifier.height(8.dp))
            Text(
              text = "Tried connecting to:\n$serverUrl\n\nMake sure the laptop server (start_app.bat) is running and your phone is on the same Wi-Fi.",
              fontSize = 14.sp,
              color = Color(0xFF57534E)
            )
            Spacer(modifier = Modifier.height(20.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
              Button(
                onClick = {
                  hasConnectionError = false
                  reloadTrigger++
                },
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0F766E))
              ) {
                Text("Retry")
              }
              OutlinedButton(onClick = {
                urlInput = serverUrl
                showSettingsDialog = true
              }) {
                Text("Change Server IP")
              }
            }
          }
        }
      }
    }
  }

  if (showSettingsDialog) {
    AlertDialog(
      onDismissRequest = { showSettingsDialog = false },
      title = { Text("Server Address") },
      text = {
        Column {
          Text(
            text = "Enter the URL shown in the laptop's Settings tab (e.g. http://192.168.1.15:5000 or Tailscale URL):",
            fontSize = 13.sp,
            color = Color(0xFF57534E)
          )
          Spacer(modifier = Modifier.height(10.dp))
          OutlinedTextField(
            value = urlInput,
            onValueChange = { urlInput = it },
            singleLine = true,
            label = { Text("Server URL") }
          )
        }
      },
      confirmButton = {
        Button(
          onClick = {
            var cleaned = urlInput.trim().trimEnd('/')
            if (!cleaned.startsWith("http://") && !cleaned.startsWith("https://")) {
              cleaned = "http://$cleaned"
            }
            serverUrl = cleaned
            prefs.edit().putString("server_url", cleaned).apply()
            triedCacheFallback = false
            hasConnectionError = false
            showSettingsDialog = false
            reloadTrigger++
          },
          colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF0F766E))
        ) {
          Text("Save & Connect")
        }
      },
      dismissButton = {
        TextButton(onClick = { showSettingsDialog = false }) {
          Text("Cancel")
        }
      }
    )
  }
}
