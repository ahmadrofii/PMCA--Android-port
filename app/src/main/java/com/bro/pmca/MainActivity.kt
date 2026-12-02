package com.bro.pmca

import android.app.Activity
import android.content.Intent
import android.graphics.Typeface
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.io.File
import kotlin.concurrent.thread

class MainActivity : Activity() {
    private lateinit var log: TextView
    private lateinit var scroll: ScrollView
    private var busy = false

    /** Receives text from Python (bridge.py calls sink.write(str)). */
    inner class Sink {
        fun write(s: String) = append(s)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (!Python.isStarted()) Python.start(AndroidPlatform(this))

        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(24, 24, 24, 24) }
        val btnInfo = Button(this).apply { text = "Info kamera"; setOnClickListener { run("info") } }
        val btnInstall = Button(this).apply { text = "Install APK ke kamera"; setOnClickListener { pickApk() } }
        val btnClear = Button(this).apply { text = "Bersihkan log"; setOnClickListener { log.text = "" } }
        log = TextView(this).apply { typeface = Typeface.MONOSPACE; textSize = 12f; setTextIsSelectable(true) }
        scroll = ScrollView(this).apply { addView(log) }

        root.addView(btnInfo); root.addView(btnInstall); root.addView(btnClear)
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(root)
        append("Sambungkan kamera Sony lewat kabel OTG (mode MTP atau Mass Storage), lalu tekan Info kamera.\n")
    }

    private fun append(s: String) = runOnUiThread {
        log.append(s)
        scroll.post { scroll.fullScroll(View.FOCUS_DOWN) }
    }

    private fun run(fn: String, vararg args: Any) {
        if (busy) { append("Masih ada proses berjalan.\n"); return }
        busy = true
        thread {
            try {
                Python.getInstance().getModule("bridge").callAttr(fn, Sink(), *args)
            } catch (e: Exception) {
                append("Error: ${e.message}\n")
            } finally {
                busy = false
            }
        }
    }

    private fun pickApk() {
        val i = Intent(Intent.ACTION_OPEN_DOCUMENT).apply { addCategory(Intent.CATEGORY_OPENABLE); type = "*/*" }
        startActivityForResult(i, 1)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val uri: Uri = data?.data ?: return
        if (requestCode != 1 || resultCode != RESULT_OK) return
        val out = File(cacheDir, "install.apk")
        contentResolver.openInputStream(uri)?.use { input -> out.outputStream().use { input.copyTo(it) } }
        append("APK dipilih: ${out.length()} byte\n")
        run("install", out.absolutePath)
    }
}
