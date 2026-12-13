package app.aushadhi

import androidx.compose.runtime.SideEffect
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat
import androidx.core.content.edit
import android.os.Bundle
import android.app.LocaleManager
import android.os.LocaleList
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.runtime.CompositionLocalProvider
import app.aushadhi.ui.LocalLanguage
import app.aushadhi.ui.tr
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import app.aushadhi.engine.EngineState
import app.aushadhi.ui.AboutScreen
import app.aushadhi.ui.AuIcon
import app.aushadhi.ui.AuType
import app.aushadhi.ui.AushadhiTheme
import app.aushadhi.ui.BrandHeader
import app.aushadhi.ui.BrowseScreen
import app.aushadhi.ui.Divider
import app.aushadhi.ui.LocalAu
import app.aushadhi.ui.MyLabelScreen
import app.aushadhi.ui.ReaderScreen
import app.aushadhi.ui.ScanScreen
import app.aushadhi.ui.SectionsScreen
import app.aushadhi.ui.SetupScreen
import app.aushadhi.ui.SurfaceToolbar
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Migrate the existing explicit preference once. Never override an Android language choice.
        val prefs = getSharedPreferences("ui", MODE_PRIVATE)
        if (prefs.contains("lang")) {
            val old = prefs.getString("lang", null)
            val manager = getSystemService(LocaleManager::class.java)
            if (manager.applicationLocales.isEmpty && old in setOf("en", "kn", "hi")) {
                manager.applicationLocales = LocaleList.forLanguageTags(old)
            }
            prefs.edit { remove("lang") }
        }
        // Inner screens adjust icon contrast when the destination changes.
        enableEdgeToEdge(statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT))
        setContent {
            val dark = when (vm.themeMode) { ThemeMode.System -> isSystemInDarkTheme(); ThemeMode.Light -> false; ThemeMode.Dark -> true }
            val locales = LocalConfiguration.current.locales
            val lang = (0 until locales.size()).map { locales[it].language }
                .firstOrNull { it in setOf("en", "kn", "hi") } ?: "en"
            SideEffect { vm.setLocale(lang) }
            CompositionLocalProvider(LocalLanguage provides lang) {
                AushadhiTheme(dark) { App(vm, dark, window) }
            }
        }
    }
}

@Composable
private fun App(vm: AppViewModel, dark: Boolean, window: android.view.Window) {
    val au = LocalAu.current
    val engineState by vm.engine.state.collectAsState()
    val view = LocalView.current
    val lightSurface = !dark && when (vm.screen) {
        is Screen.Reader, is Screen.Sections, Screen.About, Screen.EngineCheck -> true
        else -> false
    }
    SideEffect {
        WindowCompat.getInsetsController(window, view).apply {
            isAppearanceLightStatusBars = lightSurface
            isAppearanceLightNavigationBars = !dark && vm.screen != Screen.Setup &&
                !(vm.screen == Screen.Home && vm.tab == HomeTab.Scan)
        }
    }
    val browseList = rememberLazyListState()
    val modelPicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri -> if (uri != null) vm.onModelPicked(uri) }

    BackHandler(enabled = vm.stack.size > 1 || vm.tab != HomeTab.Browse) {
        if (vm.screen != Screen.Setup || vm.setup.step == null) {
            if (!vm.back()) vm.tab = HomeTab.Browse
        }
    }

    val header: @Composable (@Composable () -> Unit) -> Unit = { content ->
        BrandHeader(vm.themeMode, vm::chooseTheme, onAbout = { vm.push(Screen.About) }, onModel = { vm.push(Screen.Setup) },
            onEngineCheck = if (BuildConfig.DEBUG) ({ vm.push(Screen.EngineCheck) }) else null, content = content)
    }

    Box(Modifier.fillMaxSize().background(au.surface)) {
        when (val s = vm.screen) {
            Screen.Home -> Column(Modifier.fillMaxSize()) {
                Box(Modifier.weight(1f)) {
                    when (vm.tab) {
                        HomeTab.Browse -> BrowseScreen(vm.medicines, vm.query, { vm.query = it }, LocalLanguage.current, engineState, browseList,
                            onOpen = vm::openMedicine, onScan = { vm.tab = HomeTab.Scan }, header = header)
                        HomeTab.MyLabel -> MyLabelScreen(vm) { header {} }
                        HomeTab.Scan -> ScanScreen(
                            hasDraft = vm.draft.occupied, onText = vm::setDraftFromScan,
                            onPaste = { vm.clearDraft(); vm.tab = HomeTab.MyLabel },
                            onClose = { vm.tab = if (vm.draft.occupied) HomeTab.MyLabel else HomeTab.Browse })
                    }
                }
                if (vm.tab != HomeTab.Scan) BottomBar(vm.tab) { vm.tab = it }
            }
            is Screen.Sections -> vm.medicine(s.medicineId)?.let { m ->
                SectionsScreen(m, onBack = { vm.back() }) { key -> vm.push(Screen.Reader(vm.sourceFor(m, key))) }
            }
            is Screen.Reader -> ReaderScreen(vm, s.source, s.part,
                onPart = vm::switchPart,
                onBack = { vm.back() }, onChooseModel = { vm.push(Screen.Setup) })
            Screen.About -> AboutScreen(vm.modelLabel) { vm.back() }
            Screen.Setup -> SetupScreen(vm.setup, vm.modelAccessLost, engineState, vm.modelLabel,
                onPick = { modelPicker.launch(arrayOf("application/octet-stream", "*/*")) },
                onClose = if (vm.setup.step == null) ({ vm.back() }) else null)
            Screen.EngineCheck -> EngineCheckScreen(vm) { vm.back() }
        }
    }
}

@Composable
private fun BottomBar(tab: HomeTab, onTab: (HomeTab) -> Unit) {
    val au = LocalAu.current
    Column(Modifier.fillMaxWidth().background(au.surface).windowInsetsPadding(WindowInsets.navigationBars)) {
        Divider()
        Row(Modifier.fillMaxWidth().heightIn(min = 64.dp)) {
            listOf(Triple(HomeTab.Browse, tr(R.string.browse), R.drawable.au_browse), Triple(HomeTab.Scan, tr(R.string.scan), R.drawable.au_scan),
                Triple(HomeTab.MyLabel, tr(R.string.own), R.drawable.au_my_label)).forEach { (t, label, icon) ->
                val on = t == tab
                Column(Modifier.weight(1f).heightIn(min = 64.dp).clickable(role = Role.Tab) { onTab(t) }.semantics { selected = on },
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.width(74.dp).height(3.dp).background(if (on) au.action else au.surface, RoundedCornerShape(2.dp)))
                    Spacer(Modifier.height(8.dp))
                    AuIcon(icon, null, if (on) au.action else au.secondary, 24.dp)
                    Spacer(Modifier.height(4.dp))
                    Text(label, style = if (on) AuType.nav.copy(fontWeight = androidx.compose.ui.text.font.FontWeight(700)) else AuType.nav,
                        color = if (on) au.action else au.secondary)
                    Spacer(Modifier.height(6.dp))
                }
            }
        }
    }
}

/** Debug: prefix-state cache check (3 rows, cache off vs on). */
@Composable
private fun EngineCheckScreen(vm: AppViewModel, onBack: () -> Unit) {
    val au = LocalAu.current
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val scope = rememberCoroutineScope()
    var log by remember { mutableStateOf("") }
    val st by vm.engine.state.collectAsState()
    Column(Modifier.fillMaxSize().background(au.surface)) {
        SurfaceToolbar(tr(R.string.engine_check), onBack)
        Column(Modifier.padding(20.dp).verticalScroll(rememberScrollState())) {
            Text(st.javaClass.simpleName, style = AuType.footer, color = au.text)
            Button(onClick = { scope.launch { withContext(Dispatchers.Default) { EngineCheck.run(ctx, vm.engine) { log += it + "\n" } } } },
                enabled = st is EngineState.Ready) { Text(tr(R.string.run_check)) }
            Text(log, style = AuType.footer, color = au.text)
        }
    }
}
